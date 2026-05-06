<?php
// 包含必要的文件
require_once '../includes/db_config.php';
require_once '../includes/functions.php';

// 设置响应头为JSON
header('Content-Type: application/json');

// 检查用户是否为管理员
if (!is_admin()) {
    echo json_encode([
        'success' => false, 
        'message' => '未授权的操作'
    ]);
    exit;
}

// 检查请求方法
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    echo json_encode([
        'success' => false, 
        'message' => '无效的请求方法'
    ]);
    exit;
}

// 获取并验证参数
$ringtone_id = isset($_POST['id']) ? intval($_POST['id']) : 0;
$approve = isset($_POST['approve']) ? (intval($_POST['approve']) === 1) : false;

if ($ringtone_id <= 0) {
    echo json_encode([
        'success' => false, 
        'message' => '无效的铃声ID'
    ]);
    exit;
}

// 检查铃声是否存在
$check_stmt = $mysqli->prepare("SELECT id FROM ringtones WHERE id = ?");
$check_stmt->bind_param("i", $ringtone_id);
$check_stmt->execute();
$check_result = $check_stmt->get_result();

if ($check_result->num_rows === 0) {
    echo json_encode([
        'success' => false, 
        'message' => '铃声不存在'
    ]);
    $check_stmt->close();
    exit;
}

$check_stmt->close();

// 更新铃声审核状态
$update_stmt = $mysqli->prepare("UPDATE ringtones SET approved = ? WHERE id = ?");
$approved_value = $approve ? 1 : 0;
$update_stmt->bind_param("ii", $approved_value, $ringtone_id);

if ($update_stmt->execute()) {
    echo json_encode([
        'success' => true, 
        'message' => $approve ? '铃声已批准' : '铃声已取消批准',
        'approved' => $approve
    ]);
} else {
    echo json_encode([
        'success' => false, 
        'message' => '更新失败: ' . $mysqli->error
    ]);
}

$update_stmt->close();
?> 