<?php
// 包含必要的文件
require_once 'includes/db_config.php';
require_once 'includes/functions.php';

// 初始化变量
$username = $email = $password = $confirm_password = '';
$error_message = '';

// 如果已登录，重定向到主页
if (is_logged_in()) {
    redirect('index.php');
}

// 如果表单已提交
if ($_SERVER['REQUEST_METHOD'] == 'POST') {
    // 获取表单数据
    $username = sanitize_input($_POST['username'] ?? '');
    $email = sanitize_input($_POST['email'] ?? '');
    $password = $_POST['password'] ?? '';
    $confirm_password = $_POST['confirm_password'] ?? '';
    
    // 基本验证
    if (empty($username) || empty($email) || empty($password) || empty($confirm_password)) {
        $error_message = '所有字段都是必填的。';
    } elseif ($password !== $confirm_password) {
        $error_message = '密码不匹配。';
    } elseif (strlen($password) < 6) {
        $error_message = '密码至少需要6个字符。';
    } elseif (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
        $error_message = '请输入有效的电子邮件地址。';
    } else {
        // 检查用户名或邮箱是否已存在
        $check_stmt = $mysqli->prepare("SELECT id FROM users WHERE username = ? OR email = ?");
        if (!$check_stmt) {
            $error_message = '注册服务暂时不可用，请稍后重试。';
        } else {
            $check_stmt->bind_param("ss", $username, $email);
            $check_stmt->execute();
            $check_result = $check_stmt->get_result();
            
            if ($check_result->num_rows > 0) {
                $error_message = '用户名或电子邮件已被使用。';
            } else {
                // 注册新用户
                $hashed_password = hash_password($password);
                $is_admin = 0; // 默认非管理员
                
                $insert_stmt = $mysqli->prepare("INSERT INTO users (username, email, password_hash, is_admin) VALUES (?, ?, ?, ?)");
                if ($insert_stmt) {
                    $insert_stmt->bind_param("sssi", $username, $email, $hashed_password, $is_admin);
                    
                    if ($insert_stmt->execute()) {
                        // 注册成功，自动登录用户
                        $new_user_id = $insert_stmt->insert_id;
                        
                        start_session_if_not_started();
                        $_SESSION['user_id'] = $new_user_id;
                        $_SESSION['username'] = $username;
                        $_SESSION['is_admin'] = false;
                        
                        // 重定向到成功页面
                        redirect('index.php');
                    } else {
                        $error_message = '注册失败，请检查数据库字段是否完整。';
                    }
                    
                    $insert_stmt->close();
                } else {
                    $error_message = '注册服务暂时不可用，请检查用户表结构。';
                }
            }
            
            $check_stmt->close();
        }
    }
}
?>
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>注册 - 微信提示音修改器</title>
    <link rel="stylesheet" href="assets/site.css?v=18">
    <style>
        body {
            display: flex;
            align-items: center;
            min-height: 100vh;
            padding: 2rem 0;
        }
        .logo {
            text-align: center;
            margin-bottom: 2rem;
        }
        .auth-tip {
            margin-top: 1rem;
            padding: 0.9rem 1rem;
            border-radius: 16px;
            background: #f6fbfb;
            color: #60727a;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="form-container">
            <div class="logo">
                <h2>微信提示音修改器</h2>
                <p class="text-muted">创建账户后即可上传和管理自己的铃声作品</p>
            </div>
            
            <?php if (!empty($error_message)): ?>
                <div class="alert alert-danger">
                    <?php echo $error_message; ?>
                </div>
            <?php endif; ?>
            
            <form action="register.php" method="post">
                <div class="mb-3">
                    <label for="username" class="form-label">用户名</label>
                    <input type="text" class="form-control" id="username" name="username" value="<?php echo htmlspecialchars($username); ?>" required>
                </div>
                <div class="mb-3">
                    <label for="email" class="form-label">电子邮件</label>
                    <input type="email" class="form-control" id="email" name="email" value="<?php echo htmlspecialchars($email); ?>" required>
                </div>
                <div class="mb-3">
                    <label for="password" class="form-label">密码</label>
                    <input type="password" class="form-control" id="password" name="password" required>
                    <small class="form-text text-muted">至少6个字符</small>
                </div>
                <div class="mb-3">
                    <label for="confirm_password" class="form-label">确认密码</label>
                    <input type="password" class="form-control" id="confirm_password" name="confirm_password" required>
                </div>
                <button type="submit" class="btn btn-primary w-100">注册</button>
            </form>
            <div class="auth-tip">
                建议使用常用邮箱，后续如果补充找回密码或通知功能会更方便。
            </div>
            <p class="text-center mt-3">
                已有帐号？ <a href="login.php">登录</a>
            </p>
        </div>
    </div>
    <script src="assets/site.js?v=18" defer></script>
</body>
</html> 
