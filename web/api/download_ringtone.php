<?php
require_once __DIR__ . '/../includes/db_config.php';
require_once __DIR__ . '/../includes/functions.php'; // For sanitize_input or other shared functions if needed

$ringtone_id = isset($_GET['ringtone_id']) ? intval($_GET['ringtone_id']) : 
              (isset($_GET['id']) ? intval($_GET['id']) : 0);

if (!isset($_GET['ringtone_id']) || !is_numeric($_GET['ringtone_id'])) {
    http_response_code(400);
    echo "无效的铃声ID。";
    exit;
}

// 1. 从数据库获取铃声信息
$stmt = $mysqli->prepare("SELECT filepath, filename, download_count FROM ringtones WHERE id = ? AND approved = 1");
if (!$stmt) {
    http_response_code(500);
    error_log("Prepare failed: (" . $mysqli->errno . ") " . $mysqli->error);
    echo "数据库查询准备失败。";
    exit;
}

$stmt->bind_param("i", $ringtone_id);
if (!$stmt->execute()) {
    http_response_code(500);
    error_log("Execute failed: (" . $stmt->errno . ") " . $stmt->error);
    echo "数据库查询执行失败。";
    $stmt->close();
    exit;
}

$result = $stmt->get_result();
if ($result->num_rows === 0) {
    http_response_code(404);
    echo "铃声未找到或未批准。";
    $stmt->close();
    exit;
}

$ringtone = $result->fetch_assoc();
$stmt->close();

// Assumes filepath is relative to the project root (e.g., 'uploads/ringtones/xxxx.wav')
// and this api folder is one level down from project root (e.g. project_root/api/download_ringtone.php)
$file_path_on_server = __DIR__ . '/../' . $ringtone['filepath']; 

$client_filename = $ringtone['filename'];

if (!file_exists($file_path_on_server)) {
    http_response_code(404);
    error_log("File not found on server: " . $file_path_on_server . " from DB filepath: " . $ringtone['filepath']);
    echo "服务器上找不到铃声文件。请检查路径配置。DB FilePath: " . $ringtone['filepath'];
    exit;
}

// 2. 更新下载次数 (在提供文件之前，确保即使下载中断也已计数)
$new_download_count = $ringtone['download_count'] + 1;
$update_stmt = $mysqli->prepare("UPDATE ringtones SET download_count = ? WHERE id = ?");
if (!$update_stmt) {
    http_response_code(500);
    error_log("Update Prepare failed: (" . $mysqli->errno . ") " . $mysqli->error);
    // 即使更新失败，也尝试提供文件下载，但记录错误
} else {
    $update_stmt->bind_param("ii", $new_download_count, $ringtone_id);
    if (!$update_stmt->execute()) {
        error_log("Update Execute failed: (" . $update_stmt->errno . ") " . $update_stmt->error);
        // 记录下载次数更新失败的日志
    }
    $update_stmt->close();
}

$mysqli->close();

// 3. 设置HTTP头并提供文件下载
header('Content-Description: File Transfer');
header('Content-Type: audio/wav'); // 明确指定MIME类型为WAV
header('Content-Disposition: attachment; filename="' . basename($client_filename) . '"');
header('Expires: 0');
header('Cache-Control: must-revalidate');
header('Pragma: public');
header('Content-Length: ' . filesize($file_path_on_server));
flush(); // 清除所有系统级别的输出缓冲区
readfile($file_path_on_server);
exit;
?> 