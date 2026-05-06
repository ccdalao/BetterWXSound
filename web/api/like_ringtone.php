<?php
header('Content-Type: application/json');
require_once '../includes/db_config.php';
require_once '../includes/functions.php'; // For is_logged_in, session_start

// 添加调试日志
error_log("Like API called with: " . print_r($_POST, true) . print_r($_GET, true));

$response = ['success' => false, 'message' => '', 'liked' => false, 'new_like_count' => 0];

// 获取铃声ID
$ringtone_id = isset($_POST['ringtone_id']) ? intval($_POST['ringtone_id']) : 
              (isset($_GET['id']) ? intval($_GET['id']) : 0);

if ($ringtone_id <= 0) {
    echo json_encode([
        'success' => false, 
        'message' => '无效的铃声ID'
    ]);
    exit;
}

// 检查铃声是否存在
$check_stmt = $mysqli->prepare("SELECT id FROM ringtones WHERE id = ? AND approved = 1");
$check_stmt->bind_param("i", $ringtone_id);
$check_stmt->execute();
$check_result = $check_stmt->get_result();

if ($check_result->num_rows === 0) {
    echo json_encode([
        'success' => false, 
        'message' => '铃声不存在或未获批准'
    ]);
    $check_stmt->close();
    exit;
}
$check_stmt->close();

// 检查是否来自 Python 客户端（通过 User-Agent 或特殊参数）
$is_python_client = (isset($_SERVER['HTTP_USER_AGENT']) && strpos($_SERVER['HTTP_USER_AGENT'], 'python') !== false) ||
                   isset($_POST['client_type']) && $_POST['client_type'] === 'python';

// 当用户未登录时的处理方式
if (!is_logged_in()) {
    if ($is_python_client) {
        // 对于 Python 客户端，直接返回成功状态，让客户端自己管理点赞状态
                // 更新铃声的点赞计数
        $update_stmt = $mysqli->prepare("UPDATE ringtones SET like_count = like_count + 1 WHERE id = ?");
        $update_stmt->bind_param("i", $ringtone_id);
        $update_stmt->execute();
        $update_stmt->close();
        
        // 获取当前真实点赞数
        $like_count_stmt = $mysqli->prepare("SELECT like_count FROM ringtones WHERE id = ?");
        $like_count_stmt->bind_param("i", $ringtone_id);
        $like_count_stmt->execute();
        $like_count_result = $like_count_stmt->get_result()->fetch_assoc();
        $real_like_count = $like_count_result ? $like_count_result['like_count'] : 0;
        $like_count_stmt->close();
        
        // 返回成功状态，让客户端自己处理点赞逻辑
        echo json_encode([
            'success' => true,
            'liked' => true, // 客户端会根据自己的逻辑决定实际状态
            'message' => '点赞请求已处理（客户端模式）',
            'like_count' => $real_like_count
        ]);
        exit;
    } else {
        // 原有的 Web 客户端会话处理逻辑
        // 创建客户端点赞会话存储（如果不存在）
        if (!isset($_SESSION['client_likes'])) {
            $_SESSION['client_likes'] = [];
        }
        
        // 检查当前状态并切换
        $is_liked = isset($_SESSION['client_likes'][$ringtone_id]) && $_SESSION['client_likes'][$ringtone_id];
        
        // 反转当前like状态
        $new_like_state = !$is_liked;
        $_SESSION['client_likes'][$ringtone_id] = $new_like_state;
        
        // 获取当前真实点赞数
        $like_count_stmt = $mysqli->prepare("SELECT COUNT(*) as count FROM likes WHERE ringtone_id = ?");
        $like_count_stmt->bind_param("i", $ringtone_id);
        $like_count_stmt->execute();
        $like_count_result = $like_count_stmt->get_result()->fetch_assoc();
        $real_like_count = $like_count_result['count'];
        $like_count_stmt->close();
        
        // 响应中模拟点赞变化，返回成功消息
        echo json_encode([
            'success' => true,
            'liked' => $new_like_state,
            'message' => $new_like_state ? '点赞成功' : '取消点赞成功',
            'like_count' => $real_like_count + ($new_like_state ? 1 : 0) // 为客户端模拟的计数
        ]);
        exit;
    }
}

// 用户已登录的处理方式
$user_id = $_SESSION['user_id'];

// 检查用户是否已点赞
$like_stmt = $mysqli->prepare("SELECT id FROM likes WHERE ringtone_id = ? AND user_id = ?");
$like_stmt->bind_param("ii", $ringtone_id, $user_id);
$like_stmt->execute();
$like_result = $like_stmt->get_result();
$already_liked = $like_result->num_rows > 0;
$like_stmt->close();

// 开始事务
$mysqli->begin_transaction();

try {
    if ($already_liked) {
        // 删除点赞
        $delete_stmt = $mysqli->prepare("DELETE FROM likes WHERE ringtone_id = ? AND user_id = ?");
        $delete_stmt->bind_param("ii", $ringtone_id, $user_id);
        $delete_stmt->execute();
        $delete_stmt->close();
        
        // 更新铃声的点赞计数
        $update_stmt = $mysqli->prepare("UPDATE ringtones SET like_count = like_count - 1 WHERE id = ?");
        $update_stmt->bind_param("i", $ringtone_id);
        $update_stmt->execute();
        $update_stmt->close();
        
        // 提交
        $mysqli->commit();
        
        // 获取更新后的点赞数
        $count_stmt = $mysqli->prepare("SELECT like_count FROM ringtones WHERE id = ?");
        $count_stmt->bind_param("i", $ringtone_id);
        $count_stmt->execute();
        $count_result = $count_stmt->get_result()->fetch_assoc();
        $like_count = $count_result['like_count'];
        $count_stmt->close();
        
        echo json_encode([
            'success' => true,
            'liked' => false,
            'message' => '取消点赞成功',
            'like_count' => $like_count
        ]);
    } else {
        // 添加点赞
        $insert_stmt = $mysqli->prepare("INSERT INTO likes (ringtone_id, user_id) VALUES (?, ?)");
        $insert_stmt->bind_param("ii", $ringtone_id, $user_id);
        $insert_stmt->execute();
        $insert_stmt->close();
        
        // 更新铃声的点赞计数
        $update_stmt = $mysqli->prepare("UPDATE ringtones SET like_count = like_count + 1 WHERE id = ?");
        $update_stmt->bind_param("i", $ringtone_id);
        $update_stmt->execute();
        $update_stmt->close();
        
        // 提交
        $mysqli->commit();
        
        // 获取更新后的点赞数
        $count_stmt = $mysqli->prepare("SELECT like_count FROM ringtones WHERE id = ?");
        $count_stmt->bind_param("i", $ringtone_id);
        $count_stmt->execute();
        $count_result = $count_stmt->get_result()->fetch_assoc();
        $like_count = $count_result['like_count'];
        $count_stmt->close();
        
        echo json_encode([
            'success' => true,
            'liked' => true,
            'message' => '点赞成功',
            'like_count' => $like_count
        ]);
    }
} catch (Exception $e) {
    // 回滚事务
    $mysqli->rollback();
    
    echo json_encode([
        'success' => false,
        'message' => '操作失败: ' . $e->getMessage()
    ]);
}
?> 