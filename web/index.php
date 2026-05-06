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

function fetch_ringtones_by_type($mysqli, $sound_type, $order_sql, $limit = 3) {
    $sql = "
        SELECT r.id, r.title, r.sound_type, r.download_count, r.like_count, r.upload_date, u.username
        FROM ringtones r
        JOIN users u ON r.user_id = u.id
        WHERE r.approved = 1 AND r.sound_type = ?
        ORDER BY $order_sql
        LIMIT ?
    ";
    $stmt = $mysqli->prepare($sql);
    if (!$stmt) {
        return [];
    }
    $stmt->bind_param("si", $sound_type, $limit);
    $stmt->execute();
    $result = $stmt->get_result();
    $items = [];
    while ($row = $result->fetch_assoc()) {
        $items[] = $row;
    }
    $stmt->close();
    return $items;
}

function render_home_ringtone_items($items, $mode = 'popular') {
    if (empty($items)) {
        echo '<div class="home-empty-state">当前还没有可展示的铃声。</div>';
        return;
    }

    $total = count($items);
    foreach ($items as $index => $ringtone) {
        $is_last = ($index === $total - 1);
        echo '<div class="home-ringtone-item' . ($is_last ? '' : ' with-divider') . '">';
        echo '<h5 class="card-title">' . htmlspecialchars($ringtone['title']) . '</h5>';
        echo '<p class="card-text text-muted mb-2">上传者: ' . htmlspecialchars($ringtone['username']) . '</p>';

        if ($mode === 'latest') {
            echo '<small class="text-muted"><i class="bi bi-calendar"></i> ' . date('Y-m-d', strtotime($ringtone['upload_date'])) . '</small>';
        } else {
            echo '<div class="d-flex justify-content-between">';
            echo '<span class="badge bg-info"><i class="bi bi-download"></i> ' . intval($ringtone['download_count']) . '</span>';
            echo '<span class="badge bg-danger"><i class="bi bi-heart-fill"></i> ' . intval($ringtone['like_count']) . '</span>';
            echo '</div>';
        }

        echo '</div>';
    }
}

$popular_notify_ringtones = fetch_ringtones_by_type($mysqli, 'notify', 'r.download_count DESC, r.upload_date DESC');
$popular_call_ringtones = fetch_ringtones_by_type($mysqli, 'call_ring', 'r.download_count DESC, r.upload_date DESC');
$latest_notify_ringtones = fetch_ringtones_by_type($mysqli, 'notify', 'r.upload_date DESC');
$latest_call_ringtones = fetch_ringtones_by_type($mysqli, 'call_ring', 'r.upload_date DESC');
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
        .type-section {
            margin-bottom: 2rem;
        }
        .type-section-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            margin-bottom: 1rem;
            flex-wrap: wrap;
        }
        .type-section-title {
            margin: 0;
        }
        .type-section-desc {
            margin: 0.35rem 0 0;
            color: #607d8b;
        }
        .type-card {
            border-radius: 18px;
            overflow: hidden;
        }
        .type-card .card-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.75rem;
        }
        .home-ringtone-item {
            padding: 0.15rem 0;
        }
        .home-ringtone-item.with-divider {
            border-bottom: 1px solid #e7efef;
            margin-bottom: 0.9rem;
            padding-bottom: 0.9rem;
        }
        .home-empty-state {
            padding: 1rem 0;
            color: #78909c;
            text-align: center;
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
                        <div class="stat-value"><?php echo count($popular_notify_ringtones) + count($popular_call_ringtones); ?></div>
                        <div class="stat-label">热门推荐精选</div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="hero-metric">
                        <div class="stat-value"><?php echo count($latest_notify_ringtones) + count($latest_call_ringtones); ?></div>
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
        
        <div class="type-section">
            <div class="type-section-header">
                <div>
                    <h2 class="type-section-title">通知铃声专区</h2>
                    <p class="type-section-desc">首页单独展示新消息通知资源，不再与来电铃声混排。</p>
                </div>
                <a href="notify_ringtones.php" class="btn btn-outline-primary">
                    <i class="bi bi-bell"></i> 进入通知铃声库
                </a>
            </div>
            <div class="row mb-5">
                <div class="col-md-6 mb-4">
                    <div class="card type-card h-100">
                        <div class="card-header bg-light">
                            <h4 class="mb-0">热门通知铃声</h4>
                            <span class="badge bg-primary">TOP</span>
                        </div>
                        <div class="card-body">
                            <?php render_home_ringtone_items($popular_notify_ringtones, 'popular'); ?>
                            <a href="notify_ringtones.php?sort_by=download_count&sort_order=desc" class="btn btn-sm btn-outline-primary w-100">查看通知热门榜</a>
                        </div>
                    </div>
                </div>
                <div class="col-md-6 mb-4">
                    <div class="card type-card h-100">
                        <div class="card-header bg-light">
                            <h4 class="mb-0">最新通知铃声</h4>
                            <span class="badge bg-success">NEW</span>
                        </div>
                        <div class="card-body">
                            <?php render_home_ringtone_items($latest_notify_ringtones, 'latest'); ?>
                            <a href="notify_ringtones.php?sort_by=upload_date&sort_order=desc" class="btn btn-sm btn-outline-primary w-100">查看通知最新上传</a>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <div class="type-section">
            <div class="type-section-header">
                <div>
                    <h2 class="type-section-title">来电铃声专区</h2>
                    <p class="type-section-desc">首页单独展示通话来电铃声资源，和通知铃声完全分组。</p>
                </div>
                <a href="call_ringtones.php" class="btn btn-outline-primary">
                    <i class="bi bi-telephone"></i> 进入来电铃声库
                </a>
            </div>
            <div class="row mb-5">
                <div class="col-md-6 mb-4">
                    <div class="card type-card h-100">
                        <div class="card-header bg-light">
                            <h4 class="mb-0">热门来电铃声</h4>
                            <span class="badge bg-primary">TOP</span>
                        </div>
                        <div class="card-body">
                            <?php render_home_ringtone_items($popular_call_ringtones, 'popular'); ?>
                            <a href="call_ringtones.php?sort_by=download_count&sort_order=desc" class="btn btn-sm btn-outline-primary w-100">查看来电热门榜</a>
                        </div>
                    </div>
                </div>
                <div class="col-md-6 mb-4">
                    <div class="card type-card h-100">
                        <div class="card-header bg-light">
                            <h4 class="mb-0">最新来电铃声</h4>
                            <span class="badge bg-success">NEW</span>
                        </div>
                        <div class="card-body">
                            <?php render_home_ringtone_items($latest_call_ringtones, 'latest'); ?>
                            <a href="call_ringtones.php?sort_by=upload_date&sort_order=desc" class="btn btn-sm btn-outline-primary w-100">查看来电最新上传</a>
                        </div>
                    </div>
                </div>
            </div>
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
