<script>
var _hmt = _hmt || [];
(function() {
  var hm = document.createElement("script");
  hm.src = "https://hm.baidu.com/hm.js?486174714ac10d23347907aea3d99cbd";
  var s = document.getElementsByTagName("script")[0]; 
  s.parentNode.insertBefore(hm, s);
})();
</script>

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
    SELECT r.id, r.title, r.sound_type, r.download_count, r.like_count, u.username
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
    SELECT r.id, r.title, r.sound_type, r.upload_date, u.username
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
    <title>电脑微信提示音修改器 - 首页</title>
    <link rel="stylesheet" href="assets/site.css?v=18">
    <style>
        .hero-actions {
            display: flex;
            justify-content: center;
            flex-wrap: wrap;
            gap: 0.9rem;
            margin-top: 1.75rem;
        }
        .hero-tag {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            padding: 0.45rem 0.85rem;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.16);
            color: rgba(255, 255, 255, 0.95);
            margin-bottom: 1rem;
        }
        .section-title {
            text-align: center;
            margin-bottom: 1.5rem;
        }
        .feature-card .card-body,
        .hero-metric {
            text-align: center;
        }
        .guide-step {
            padding: 1rem;
            border-radius: 18px;
            background: #f8fcfc;
            border: 1px solid #dfeceb;
            height: 100%;
        }
        .guide-step h4 {
            margin-bottom: 0.6rem;
        }
        .hero-logo {
            width: 74px;
            height: 74px;
            border-radius: 22px;
            margin-bottom: 1rem;
            box-shadow: 0 12px 28px rgba(0, 0, 0, 0.14);
        }
        @media (max-width: 767px) {
            .hero-tag {
                font-size: 0.95rem;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <?php include 'includes/navbar.php'; ?>
        
        <!-- 英雄区域 -->
        <div class="hero-section text-center">
            <div class="hero-tag"><i class="bi bi-cloud-download"></i> 面向国内环境优化的本地化铃声站</div>
            <div>
                <img src="logo.png" alt="微信提示音修改器" class="hero-logo">
            </div>
            <h1 class="display-4">电脑微信提示音修改器</h1>
            <p class="lead">自定义您的微信提示音，让通知更有个性。<br>浏览、上传、下载一体化，现已支持微信 4.0。</p>
            <div class="hero-actions">
                <a href="download.php" class="btn btn-light btn-lg me-2">
                    <i class="bi bi-download"></i> 下载客户端
                </a>
                <a href="notify_ringtones.php" class="btn btn-outline-light btn-lg">
                    <i class="bi bi-bell"></i> 通知铃声
                </a>
                <a href="call_ringtones.php" class="btn btn-outline-light btn-lg">
                    <i class="bi bi-telephone"></i> 来电铃声
                </a>
            </div>
        </div>

        <div class="stats-section mb-5">
            <div class="row">
                <div class="col-md-4">
                    <div class="hero-metric">
                        <div class="stat-value"><?php echo intval($ringtones_count); ?></div>
                        <div class="stat-label">已通过审核的铃声</div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="hero-metric">
                        <div class="stat-value"><?php echo count($popular_ringtones); ?></div>
                        <div class="stat-label">热门推荐精选</div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="hero-metric">
                        <div class="stat-value"><?php echo count($latest_ringtones); ?></div>
                        <div class="stat-label">最新上传展示</div>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- 功能特性 -->
        <h2 class="section-title">功能特点</h2>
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
        <h2 class="section-title">最受欢迎的铃声</h2>
        <div class="row mb-5">
            <?php foreach ($popular_ringtones as $ringtone): ?>
            <div class="col-md-4 mb-4">
                <div class="card h-100">
                    <div class="card-body">
                        <h5 class="card-title"><?php echo htmlspecialchars($ringtone['title']); ?></h5>
                        <p class="card-text text-primary"><?php echo ($ringtone['sound_type'] ?? 'notify') === 'call_ring' ? '通话来电铃声' : '新消息通知'; ?></p>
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
                        <div class="guide-step">
                            <h4>第1步：下载并安装客户端</h4>
                            <p>从网站下载最新版本的微信提示音修改器客户端，解压后即可运行。</p>
                        </div>
                    </div>
                    <div class="col-md-6">
                        <div class="guide-step">
                            <h4>第2步：浏览在线铃声</h4>
                            <p>在客户端或网站中浏览、试听社区上传的铃声，快速找到适合自己的提示音。</p>
                        </div>
                    </div>
                    <div class="col-md-6 mt-3">
                        <div class="guide-step">
                            <h4>第3步：选择并应用</h4>
                            <p>找到喜欢的铃声后，点击下载并在客户端中应用，即可替换默认提示音。</p>
                        </div>
                    </div>
                    <div class="col-md-6 mt-3">
                        <div class="guide-step">
                            <h4>第4步：分享您的作品</h4>
                            <p>注册一个账户后即可上传自己制作的铃声，等待管理员审核通过后公开展示。</p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- 最新铃声 -->
        <h2 class="section-title">最新上传</h2>
        <div class="row mb-5">
            <?php foreach ($latest_ringtones as $ringtone): ?>
            <div class="col-md-4 mb-4">
                <div class="card h-100">
                    <div class="card-body">
                        <h5 class="card-title"><?php echo htmlspecialchars($ringtone['title']); ?></h5>
                        <p class="card-text text-primary"><?php echo ($ringtone['sound_type'] ?? 'notify') === 'call_ring' ? '通话来电铃声' : '新消息通知'; ?></p>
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
            <p class="mb-4">下载客户端，免费享受更稳定、更个性化的微信提示音体验。</p>
            <a href="download.php" class="btn btn-primary btn-lg">立即下载</a>
        </div>
    </div>
    
    <footer class="bg-dark text-white py-4 mt-5">
        <div class="container text-center">
            <p>&copy; <?php echo date('Y'); ?> 微信提示音修改器. 保留所有权利.</p><a href="http://www.ddooo.com" target="_blank"><font color="#FF0000">友情链接：多多软件站</font></a>
        </div>
    </footer>
    
    <script src="assets/site.js?v=18" defer></script>
</body>
</html> 
