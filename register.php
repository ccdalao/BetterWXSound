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
                $error_message = '注册失败。请重试。';
            }
            
            $insert_stmt->close();
        }
        
        $check_stmt->close();
    }
}
?>
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>注册 - 微信提示音修改器</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css">
    <style>
        body {
            background-color: #f8f9fa;
            padding-top: 50px;
        }
        .form-container {
            max-width: 500px;
            margin: 0 auto;
            background-color: #fff;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 0 10px rgba(0,0,0,0.1);
        }
        .logo {
            text-align: center;
            margin-bottom: 30px;
        }
        .btn-primary {
            background-color: #16C4AF;
            border-color: #16C4AF;
        }
        .btn-primary:hover {
            background-color: #12A897;
            border-color: #12A897;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="form-container">
            <div class="logo">
                <h2>微信提示音修改器</h2>
                <p class="text-muted">创建您的账户</p>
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
            <p class="text-center mt-3">
                已有帐号？ <a href="login.php">登录</a>
            </p>
        </div>
    </div>
</body>
</html> 