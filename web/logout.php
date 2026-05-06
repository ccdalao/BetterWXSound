<?php
// 包含必要的文件
require_once 'includes/functions.php';

// 启动会话（如果尚未启动）
start_session_if_not_started();

// 销毁所有会话数据
$_SESSION = [];

// 如果使用了基于cookie的会话，也清除cookie
if (ini_get("session.use_cookies")) {
    $params = session_get_cookie_params();
    setcookie(session_name(), '', time() - 42000,
        $params["path"], $params["domain"],
        $params["secure"], $params["httponly"]
    );
}

// 最终销毁会话
session_destroy();

// 重定向回首页
redirect('index.php');
?> 