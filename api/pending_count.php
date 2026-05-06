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

// 获取待审核的铃声数量
$stmt = $mysqli->prepare("SELECT COUNT(*) as count FROM ringtones WHERE approved = 0");
$stmt->execute();
$result = $stmt->get_result();
$count = $result->fetch_assoc()['count'];
$stmt->close();

echo json_encode([
    'success' => true,
    'count' => $count
]);
?>