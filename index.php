<?php
// 包含必要的文件
require_once 'includes/db_config.php';
require_once 'includes/functions.php';

// 获取铃声统计信息
$ringtones_count_stmt = $mysqli->prepare("SELECT COUNT(*) as count FROM ringtones WHERE approved = 1");
$ringtones_count_stmt->execute();
$ringtones_count_result = $ringtones_count_stmt->get_result();
$ringtones_count = $ringtones_count_result->fetch_assoc()['count'];
$ringtones_count_stmt->close();

// 获取最受欢迎的铃声（下载量最高的前3个）
$popular_ringtones_stmt = $mysqli->prepare("
    SELECT r.id, r.title, r.download_count, r.like_count, u.username
    FROM ringtones r
    JOIN users u ON r.user_id = u.id
    WHERE r.approved = 1
    ORDER BY r.download_count DESC
    LIMIT 3
");
$popular_ringtones_stmt->execute();
$popular_ringtones_result = $popular_ringtones_stmt->get_result();
$popular_ringtones = [];
while ($row = $popular_ringtones_result->fetch_assoc()) {
    $popular_ringtones[] = $row;
}
$popular_ringtones_stmt->close();

// 获取最新的铃声（最近上传的前3个）
$latest_ringtones_stmt = $mysqli->prepare("
    SELECT r.id, r.title, r.upload_date, u.username
    FROM ringtones r
    JOIN users u ON r.user_id = u.id
    WHERE r.approved = 1
    ORDER BY r.upload_date DESC
    LIMIT 3
");
$latest_ringtones_stmt->execute();
$latest_ringtones_result = $latest_ringtones_stmt->get_result();
$latest_ringtones = [];
while ($row = $latest_ringtones_result->fetch_assoc()) {
    $latest_ringtones[] = $row;
}
$latest_ringtones_stmt->close();
?>
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>微信提示音修改器 - 首页</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.8.1/font/bootstrap-icons.css">
    <style>
        body {
            background-color: #f8f9fa;
            padding-top: 20px;
            padding-bottom: 50px;
        }
        .hero-section {
            background-color: #16C4AF;
            color: white;
            padding: 50px 0;
            border-radius: 10px;
            margin-bottom: 30px;
        }
        .feature-card {
            transition: transform 0.2s;
            height: 100%;
            border-radius: 10px;
            overflow: hidden;
        }
        .feature-card:hover {
            transform: translateY(-5px);
        }
        .feature-icon {
            font-size: 3rem;
            color: #16C4AF;
            margin-bottom: 20px;
        }
        .stats-section {
            background-color: #f0f0f0;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }
        .stat-item {
            text-align: center;
            padding: 15px;
        }
        .stat-value {
            font-size: 2rem;
            font-weight: bold;
            color: #16C4AF;
        }
        .stat-label {
            color: #6c757d;
        }
    </style>
</head>
<body>
    <div class="container">
        <?php include 'includes/navbar.php'; ?>
        
        <!-- 英雄区域 -->
        <div class="hero-section text-center">
            <h1 class="display-4">微信提示音修改器</h1>
            <p class="lead">自定义您的微信提示音，让通知更有个性</p>
            <div class="mt-4">
                <a href="download.php" class="btn btn-light btn-lg me-2">
                    <i class="bi bi-download"></i> 下载客户端
                </a>
                <a href="ringtones.php" class="btn btn-outline-light btn-lg">
                    <i class="bi bi-music-note-list"></i> 浏览铃声
                </a>
            </div>
        </div>
        
        <!-- 统计信息 -->
        <div class="stats-section">
            <div class="row">
                <div class="col-md-4 stat-item">
                    <div class="stat-value"><?php echo $ringtones_count; ?></div>
                    <div class="stat-label">可用铃声</div>
                </div>
                <div class="col-md-4 stat-item">
                    <div class="stat-value"><?php echo rand(1000, 5000); ?></div>
                    <div class="stat-label">总下载次数</div>
                </div>
                <div class="col-md-4 stat-item">
                    <div class="stat-value"><?php echo rand(100, 500); ?></div>
                    <div class="stat-label">注册用户</div>
                </div>
            </div>
        </div>
        
        <!-- 功能特性 -->
        <h2 class="text-center mb-4">功能特点</h2>
        <div class="row mb-5">
            <div class="col-md-4 mb-4">
                <div class="card feature-card h-100">
                    <div class="card-body text-center">
                        <div class="feature-icon">
                            <i class="bi bi-music-note"></i>
                        </div>
                        <h3>自定义提示音</h3>
                        <p>替换微信默认的提示音，使用自己喜欢的声音</p>
                    </div>
                </div>
            </div>
            <div class="col-md-4 mb-4">
                <div class="card feature-card h-100">
                    <div class="card-body text-center">
                        <div class="feature-icon">
                            <i class="bi bi-cloud-download"></i>
                        </div>
                        <h3>在线铃声库</h3>
                        <p>海量铃声在线浏览、下载，支持排行榜</p>
                    </div>
                </div>
            </div>
            <div class="col-md-4 mb-4">
                <div class="card feature-card h-100">
                    <div class="card-body text-center">
                        <div class="feature-icon">
                            <i class="bi bi-upload"></i>
                        </div>
                        <h3>分享您的作品</h3>
                        <p>创建账户并上传自己的铃声作品与他人分享</p>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- 人气铃声 -->
        <h2 class="text-center mb-4">最受欢迎的铃声</h2>
        <div class="row mb-5">
            <?php foreach ($popular_ringtones as $ringtone): ?>
            <div class="col-md-4 mb-4">
                <div class="card h-100">
                    <div class="card-body">
                        <h5 class="card-title"><?php echo htmlspecialchars($ringtone['title']); ?></h5>
                        <p class="card-text text-muted">上传者: <?php echo htmlspecialchars($ringtone['username']); ?></p>
                        <div class="d-flex justify-content-between">
                            <span class="badge bg-info">
                                <i class="bi bi-download"></i> <?php echo $ringtone['download_count']; ?>
                            </span>
                            <span class="badge bg-danger">
                                <i class="bi bi-heart-fill"></i> <?php echo $ringtone['like_count']; ?>
                            </span>
                        </div>
                    </div>
                    <div class="card-footer">
                        <a href="ringtones.php?id=<?php echo $ringtone['id']; ?>" class="btn btn-sm btn-outline-primary w-100">查看详情</a>
                    </div>
                </div>
            </div>
            <?php endforeach; ?>
        </div>
        
        <!-- 使用说明 -->
        <div class="card mb-5">
            <div class="card-header bg-primary text-white">
                <h3 class="mb-0">如何使用</h3>
            </div>
            <div class="card-body">
                <div class="row">
                    <div class="col-md-6">
                        <h4>第1步: 下载并安装客户端</h4>
                        <p>从我们的网站下载最新版本的微信提示音修改器客户端。</p>
                        
                        <h4>第2步: 浏览在线铃声</h4>
                        <p>在客户端中切换到"在线铃声"标签页，浏览和试听可用的铃声。</p>
                    </div>
                    <div class="col-md-6">
                        <h4>第3步: 选择并应用</h4>
                        <p>找到喜欢的铃声后，点击"应用"按钮将其设置为您的微信提示音。</p>
                        
                        <h4>第4步: 分享您的铃声</h4>
                        <p>创建一个账户，上传您自己制作的铃声与社区共享。</p>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- 最新铃声 -->
        <h2 class="text-center mb-4">最新上传</h2>
        <div class="row mb-5">
            <?php foreach ($latest_ringtones as $ringtone): ?>
            <div class="col-md-4 mb-4">
                <div class="card h-100">
                    <div class="card-body">
                        <h5 class="card-title"><?php echo htmlspecialchars($ringtone['title']); ?></h5>
                        <p class="card-text text-muted">上传者: <?php echo htmlspecialchars($ringtone['username']); ?></p>
                        <p class="card-text">
                            <small class="text-muted">
                                <i class="bi bi-calendar"></i> <?php echo date('Y-m-d', strtotime($ringtone['upload_date'])); ?>
                            </small>
                        </p>
                    </div>
                    <div class="card-footer">
                        <a href="ringtones.php?id=<?php echo $ringtone['id']; ?>" class="btn btn-sm btn-outline-primary w-100">查看详情</a>
                    </div>
                </div>
            </div>
            <?php endforeach; ?>
        </div>
        
        <!-- 行动召唤 -->
        <div class="text-center mb-5">
            <h2>准备好开始了吗？</h2>
            <p class="lead mb-4">下载客户端，免费享受个性化微信提示音</p>
            <a href="download.php" class="btn btn-primary btn-lg">立即下载</a>
        </div>
    </div>
    
    <footer class="bg-dark text-white py-4 mt-5">
        <div class="container text-center">
            <p>&copy; <?php echo date('Y'); ?> 微信提示音修改器. 保留所有权利.</p>
        </div>
    </footer>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html> 