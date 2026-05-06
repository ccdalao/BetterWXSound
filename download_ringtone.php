<?php
// 包含必要的文件
require_once 'includes/db_config.php';
require_once 'includes/functions.php';

// 获取铃声ID
$ringtone_id = isset($_GET['id']) ? intval($_GET['id']) : 0;

if ($ringtone_id <= 0) {
    die('无效的铃声ID');
}

// 查询铃声信息
$stmt = $mysqli->prepare("SELECT filepath, filename FROM ringtones WHERE id = ? AND approved = 1");
$stmt->bind_param("i", $ringtone_id);
$stmt->execute();
$result = $stmt->get_result();

if ($result->num_rows === 0) {
    die('铃声不存在或未获批准');
}

$ringtone = $result->fetch_assoc();
$stmt->close();

// 更新下载计数
$update_stmt = $mysqli->prepare("UPDATE ringtones SET download_count = download_count + 1 WHERE id = ?");
$update_stmt->bind_param("i", $ringtone_id);
$update_stmt->execute();
$update_stmt->close();

// 设置适当的头部，将文件作为下载提供
$file_path = $ringtone['filepath'];

if (!file_exists($file_path)) {
    die('文件不存在');
}

// 获取文件信息
$file_size = filesize($file_path);
$file_name = $ringtone['filename'];

// 设置头部
header('Content-Description: File Transfer');
header('Content-Type: audio/wav');
header('Content-Disposition: attachment; filename="' . $file_name . '"');
header('Content-Transfer-Encoding: binary');
header('Expires: 0');
header('Cache-Control: must-revalidate, post-check=0, pre-check=0');
header('Pragma: public');
header('Content-Length: ' . $file_size);

// 清除缓冲区
ob_clean();
flush();

// 读取文件并发送到输出
readfile($file_path);
exit;
?> 