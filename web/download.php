<?php
// 包含必要的文件
require_once 'includes/db_config.php';
require_once 'includes/functions.php';

// 定义存储下载次数的JSON文件
$statsFile = 'download_stats.json';

// 初始化统计数据的函数
function initStats() {
    return [
        'page_views' => 0,    // 页面浏览次数（每次+0.5）
        'downloads' => 0,     // 实际下载次数
        'last_updated' => date('Y-m-d H:i:s')
    ];
}

// 获取或创建统计数据
function getStats($file) {
    if (file_exists($file)) {
        $data = json_decode(file_get_contents($file), true);
        if ($data) return $data;
    }
    return initStats();
}

// 保存统计数据
function saveStats($file, $stats) {
    $stats['last_updated'] = date('Y-m-d H:i:s');
    file_put_contents($file, json_encode($stats, JSON_PRETTY_PRINT));
}

// 获取统计数据
$stats = getStats($statsFile);

// 处理页面浏览（增加0.5次）
$stats['page_views'] += 0.5;
saveStats($statsFile, $stats);

// 获取最新版本信息 (仅用于展示版本号和更新说明)
$version_info = []; 
$version_stmt = $mysqli->prepare("SELECT version, release_notes FROM app_version ORDER BY id DESC LIMIT 1");

if ($version_stmt) { 
    $version_stmt->execute();
    $result = $version_stmt->get_result();

    if ($result && $result->num_rows > 0) {
        $version_info = $result->fetch_assoc();
    } else {
        $version_info = [
            'version' => '1.0.0',
            'release_notes' => '暂无版本说明'
        ];
    }
    $version_stmt->close();
} else {
    $version_info = [
        'version' => '1.0.0',
        'release_notes' => '暂无版本说明'
    ];
}

// 处理下载请求
if (isset($_GET['download']) && $_GET['download'] === 'true') {
    // 增加下载计数
    $stats = getStats($statsFile);
    $stats['downloads'] += 1;
    saveStats($statsFile, $stats);
    
    // 【终极修复】无视数据库链接，直接重定向到固定的网盘下载地址
    $download_url = 'https://www.123684.com/s/gphzVv-AGr2H';
    header("Location: " . $download_url);
    exit;
}

// 计算总下载次数（四舍五入）
$totalDownloads = round($stats['page_views'] + $stats['downloads']);
?>
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>下载客户端 - 微信提示音修改器</title>
    <link rel="stylesheet" href="assets/site.css?v=18">
    <style>
        body {
            padding-bottom: 3rem;
        }
        .download-subtitle {
            color: #60727a;
            max-width: 560px;
            margin: 0 auto 1.8rem;
        }
        .community-button {
            background: linear-gradient(135deg, #f29f5c 0%, #f0b072 100%);
            color: #fff;
            box-shadow: 0 12px 24px rgba(242, 159, 92, 0.24);
        }
    </style>
</head>
<body>
    <div class="container">
        <?php include 'includes/navbar.php'; ?>
        
        <div class="download-container">
            <div class="text-center mb-4">
                <div class="download-icon">
                    <i class="bi bi-cloud-download"></i>
                </div>
                <h2>下载微信提示音修改器</h2>
                <p class="download-subtitle">站点资源已改为优先本地加载，国内网络环境下打开页面会更稳定。</p>
                <p class="lead">当前版本：<?php echo htmlspecialchars($version_info['version']); ?></p>
            </div>
            
            <div class="row mb-4">
                <div class="col-md-6">
                    <div class="card h-100">
                        <div class="card-header">
                            <h5 class="mb-0">版本说明</h5>
                        </div>
                        <div class="card-body">
                            <div class="release-notes">
                                <?php echo nl2br(htmlspecialchars($version_info['release_notes'])); ?>
                            </div>
                        </div>
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="card h-100">
                        <div class="card-header">
                            <h5 class="mb-0">系统要求</h5>
                        </div>
                        <div class="card-body">
                            <ul class="list-group">
                                <li class="list-group-item">操作系统：Windows 10/11</li>
                                <li class="list-group-item">内存：至少512MB RAM</li>
                                <li class="list-group-item">存储空间：50MB可用空间</li>
                                <li class="list-group-item">网络连接：用于在线功能</li>
                            </ul>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="text-center">
                <a href="?download=true" target="_blank" class="btn btn-primary btn-lg px-5 py-3">
                    <i class="bi bi-download me-2"></i> 立即下载
                </a>
                
                <div class="download-count">
                    已有 <strong><?php echo $totalDownloads; ?></strong> 次下载
                </div>
            </div>
            <br>
             <div class="text-center">
                <button type="button" id="showImageBtn" class="btn community-button btn-lg px-5 py-3">
                    <i class="bi bi-wechat me-2"></i> 点击加入微信讨论群
                </button>
            </div>
            <div class="system-req mt-4">
                <h5><i class="bi bi-info-circle"></i> 使用说明</h5>
                <ol>
                    <li>下载并解压缩文件到您选择的文件夹。</li>
                    <li>运行 <code>微信铃声修改.exe</code> 启动应用程序。</li>
                    <li>软件将自动检查更新，确保您使用的是最新版本。</li>
                    <li>在“在线铃声”页面中分别浏览“新消息通知”和“通话来电铃声”两个页面。</li>
                    <li>下载后，客户端会自动切换到对应的本地替换页面。</li>
                    <li>选择您喜欢的铃声并应用。</li>
                </ol>
            </div>
            
            <div class="alert alert-warning mt-4">
                <i class="bi bi-exclamation-triangle"></i> <strong>注意：</strong> 本工具完全免费，仅供个人娱乐，禁止破坏/影响/违反微信用户条约
            </div>
        </div>
    </div>
    
    <div class="site-dialog" id="wechatDialog" aria-hidden="true">
        <div class="site-dialog-card">
            <h3>微信群如果满了，请加 QQ 群：1012659079</h3>
            <p class="text-muted">二维码若过期，请联系站点管理员更新图片。</p>
            <img src="wechat.jpg" alt="微信讨论群二维码">
            <div class="site-dialog-actions">
                <button type="button" class="btn btn-primary" id="closeWechatDialog">我知道了</button>
            </div>
        </div>
    </div>
    <script src="assets/site.js?v=18" defer></script>
    <script>
        document.addEventListener('DOMContentLoaded', function () {
            const showImageBtn = document.getElementById('showImageBtn');
            const dialog = document.getElementById('wechatDialog');
            const closeDialogBtn = document.getElementById('closeWechatDialog');

            function closeDialog() {
                dialog.classList.remove('is-open');
                dialog.setAttribute('aria-hidden', 'true');
            }

            showImageBtn.addEventListener('click', function () {
                dialog.classList.add('is-open');
                dialog.setAttribute('aria-hidden', 'false');
            });

            closeDialogBtn.addEventListener('click', closeDialog);
            dialog.addEventListener('click', function (event) {
                if (event.target === dialog) {
                    closeDialog();
                }
            });
        });
    </script>
</body>
</html>
