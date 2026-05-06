<?php
// 确保session已启动
start_session_if_not_started();

$current_page = basename($_SERVER['PHP_SELF'] ?? '');
?>
<nav class="navbar navbar-expand-lg navbar-light bg-light mb-4">
    <div class="container-fluid">
        <a class="navbar-brand" href="index.php">微信提示音修改器</a>
        <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav" aria-controls="navbarNav" aria-expanded="false" aria-label="Toggle navigation">
            <span class="navbar-toggler-icon"></span>
        </button>
        <div class="collapse navbar-collapse" id="navbarNav">
            <ul class="navbar-nav me-auto mb-2 mb-lg-0">
                <li class="nav-item">
                    <a class="nav-link <?php echo $current_page === 'index.php' ? 'is-active' : ''; ?>" href="index.php">首页</a>
                </li>
                <li class="nav-item">
                    <a class="nav-link <?php echo $current_page === 'ringtones.php' ? 'is-active' : ''; ?>" href="ringtones.php">铃声库</a>
                </li>
                <li class="nav-item">
                    <a class="nav-link <?php echo $current_page === 'notify_ringtones.php' ? 'is-active' : ''; ?>" href="notify_ringtones.php">通知铃声</a>
                </li>
                <li class="nav-item">
                    <a class="nav-link <?php echo $current_page === 'call_ringtones.php' ? 'is-active' : ''; ?>" href="call_ringtones.php">来电铃声</a>
                </li>
                <?php if (is_logged_in()): ?>
                <li class="nav-item">
                    <a class="nav-link <?php echo $current_page === 'upload.php' ? 'is-active' : ''; ?>" href="upload.php">上传铃声</a>
                </li>
                <li class="nav-item">
                    <a class="nav-link <?php echo $current_page === 'my_uploads.php' ? 'is-active' : ''; ?>" href="my_uploads.php">我的上传</a>
                </li>
                <?php endif; ?>
                <?php if (is_admin()): ?>
                <li class="nav-item">
                    <a class="nav-link" href="admin/index.php">管理面板</a>
                </li>
                <?php endif; ?>
                <li class="nav-item">
                    <a class="nav-link <?php echo $current_page === 'download.php' ? 'is-active' : ''; ?>" href="download.php">下载客户端</a>
                </li>
            </ul>
            
            <div class="d-flex">
                <?php if (is_logged_in()): ?>
                    <span class="navbar-text me-3">
                        欢迎，<?php echo htmlspecialchars($_SESSION['username']); ?>
                    </span>
                    <a href="logout.php" class="btn btn-outline-danger btn-sm">退出</a>
                <?php else: ?>
                    <a href="login.php" class="btn btn-outline-success btn-sm me-2">登录</a>
                    <a href="register.php" class="btn btn-outline-primary btn-sm">注册</a>
                <?php endif; ?>
            </div>
        </div>
    </div>
</nav> 
