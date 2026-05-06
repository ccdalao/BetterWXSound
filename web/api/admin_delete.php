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

if ($ringtone_id <= 0) {
    echo json_encode([
        'success' => false, 
        'message' => '无效的铃声ID'
    ]);
    exit;
}

// 获取铃声文件路径
$file_stmt = $mysqli->prepare("SELECT filepath FROM ringtones WHERE id = ?");
$file_stmt->bind_param("i", $ringtone_id);
$file_stmt->execute();
$file_stmt->bind_result($filepath);
$file_found = $file_stmt->fetch();
$file_stmt->close();

if (!$file_found) {
    echo json_encode([
        'success' => false, 
        'message' => '铃声不存在'
    ]);
    exit;
}

// 开始事务
$mysqli->begin_transaction();

try {
    // 删除铃声的点赞记录
    $delete_likes_stmt = $mysqli->prepare("DELETE FROM likes WHERE ringtone_id = ?");
    $delete_likes_stmt->bind_param("i", $ringtone_id);
    $delete_likes_stmt->execute();
    $delete_likes_stmt->close();
    
    // 删除铃声记录
    $delete_ringtone_stmt = $mysqli->prepare("DELETE FROM ringtones WHERE id = ?");
    $delete_ringtone_stmt->bind_param("i", $ringtone_id);
    $delete_ringtone_stmt->execute();
    $delete_ringtone_stmt->close();
    
    // 提交事务
    $mysqli->commit();
    
    // 删除文件
    if (file_exists("../$filepath")) {
        unlink("../$filepath");
    }
    
    echo json_encode([
        'success' => true, 
        'message' => '铃声已成功删除'
    ]);
    
} catch (Exception $e) {
    // 回滚事务
    $mysqli->rollback();
    
    echo json_encode([
        'success' => false, 
        'message' => '删除失败: ' . $e->getMessage()
    ]);
}
?> 