<?php
// 包含必要的文件
require_once 'includes/db_config.php';
require_once 'includes/functions.php';

// 初始化变量
$username = '';
$error_message = '';

// 如果已登录，重定向到主页
if (is_logged_in()) {
    redirect('index.php');
}

// 如果表单已提交
if ($_SERVER['REQUEST_METHOD'] == 'POST') {
    // 获取表单数据
    $username = sanitize_input($_POST['username'] ?? '');
    $password = $_POST['password'] ?? '';
    
    // 基本验证
    if (empty($username) || empty($password)) {
        $error_message = '请输入用户名和密码。';
    } else {
        // 查找用户
        $stmt = $mysqli->prepare("SELECT id, username, password_hash, is_admin FROM users WHERE username = ?");
        $stmt->bind_param("s", $username);
        $stmt->execute();
        $result = $stmt->get_result();
        
        if ($result->num_rows === 1) {
            $user = $result->fetch_assoc();
            
            // 验证密码
            if (verify_password($password, $user['password_hash'])) {
                // 密码正确，登录用户
                start_session_if_not_started();
                $_SESSION['user_id'] = $user['id'];
                $_SESSION['username'] = $user['username'];
                $_SESSION['is_admin'] = (bool)$user['is_admin'];
                
                // 重定向到适当的页面
                if ($_SESSION['is_admin']) {
                    redirect('admin/index.php');
                } else {
                    redirect('index.php');
                }
            } else {
                $error_message = '用户名或密码不正确。';
            }
        } else {
            $error_message = '用户名或密码不正确。';
        }
        
        $stmt->close();
    }
}
?>
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>登录 - 微信提示音修改器</title>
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
                <p class="text-muted">登录后即可上传铃声并参与社区分享</p>
            </div>
            
            <?php if (!empty($error_message)): ?>
                <div class="alert alert-danger">
                    <?php echo $error_message; ?>
                </div>
            <?php endif; ?>
            
            <form action="login.php" method="post">
                <div class="mb-3">
                    <label for="username" class="form-label">用户名</label>
                    <input type="text" class="form-control" id="username" name="username" value="<?php echo htmlspecialchars($username); ?>" required>
                </div>
                <div class="mb-3">
                    <label for="password" class="form-label">密码</label>
                    <input type="password" class="form-control" id="password" name="password" required>
                </div>
                <button type="submit" class="btn btn-primary w-100">登录</button>
            </form>
            <div class="auth-tip">
                如果你刚注册完成，这里可以直接使用刚刚的用户名和密码登录。
            </div>
            <p class="text-center mt-3">
                还没有账户？ <a href="register.php">注册</a>
            </p>
        </div>
    </div>
    <script src="assets/site.js?v=18" defer></script>
</body>
</html> 
