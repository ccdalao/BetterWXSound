<?php
// 确保session已启动
start_session_if_not_started();
?>
<nav class="navbar navbar-expand-lg navbar-light bg-light mb-4" style="border-radius: 10px; box-shadow: 0 2px 5px rgba(0,0,0,0.1);">
    <div class="container-fluid">
        <a class="navbar-brand" href="index.php">微信提示音修改器</a>
        <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav" aria-controls="navbarNav" aria-expanded="false" aria-label="Toggle navigation">
            <span class="navbar-toggler-icon"></span>
        </button>
        <div class="collapse navbar-collapse" id="navbarNav">
            <ul class="navbar-nav me-auto mb-2 mb-lg-0">
                <li class="nav-item">
                    <a class="nav-link" href="index.php">首页</a>
                </li>
                <li class="nav-item">
                    <a class="nav-link" href="ringtones.php">铃声库</a>
                </li>
                <?php if (is_logged_in()): ?>
                <li class="nav-item">
                    <a class="nav-link" href="upload.php">上传铃声</a>
                </li>
                <li class="nav-item">
                    <a class="nav-link" href="my_uploads.php">我的上传</a>
                </li>
                <?php endif; ?>
                <?php if (is_admin()): ?>
                <li class="nav-item">
                    <a class="nav-link" href="admin/index.php">管理面板</a>
                </li>
                <?php endif; ?>
                <li class="nav-item">
                    <a class="nav-link" href="download.php">下载客户端</a>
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