<?php
// 包含必要的文件
require_once 'includes/db_config.php';
require_once 'includes/functions.php';

// 获取最新版本信息
$version_stmt = $mysqli->prepare("SELECT version, download_url, release_notes FROM app_version ORDER BY id DESC LIMIT 1");
$version_stmt->execute();
$result = $version_stmt->get_result();

if ($result->num_rows > 0) {
    $version_info = $result->fetch_assoc();
} else {
    $version_info = [
        'version' => '1.0.0',
        'download_url' => '#',
        'release_notes' => '暂无版本说明'
    ];
}

$version_stmt->close();

// 下载计数（可选）
if (isset($_GET['download']) && $_GET['download'] === 'true') {
    // 这里可以添加下载计数逻辑
    
    // 重定向到实际下载链接
    header("Location: " . $version_info['download_url']);
    exit;
}

?>
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>下载客户端 - 微信提示音修改器</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.8.1/font/bootstrap-icons.css">
    <style>
        body {
            background-color: #f8f9fa;
            padding-top: 20px;
            padding-bottom: 50px;
        }
        .download-container {
            max-width: 800px;
            margin: 0 auto;
            background-color: #fff;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 0 10px rgba(0,0,0,0.1);
        }
        .download-icon {
            font-size: 5rem;
            color: #16C4AF;
            margin-bottom: 20px;
        }
        .release-notes {
            max-height: 300px;
            overflow-y: auto;
            background-color: #f8f9fa;
            padding: 15px;
            border-radius: 5px;
            white-space: pre-line;
        }
        .system-req {
            background-color: #e9ecef;
            padding: 15px;
            border-radius: 5px;
            margin-top: 20px;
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
                                <li class="list-group-item">操作系统：Windows 7/8/10/11</li>
                                <li class="list-group-item">内存：至少512MB RAM</li>
                                <li class="list-group-item">存储空间：50MB可用空间</li>
                                <li class="list-group-item">网络连接：用于在线功能</li>
                            </ul>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="text-center">
                <a href="?download=true" class="btn btn-primary btn-lg px-5 py-3">
                    <i class="bi bi-download me-2"></i> 立即下载
                </a>
            </div>
            
            <div class="system-req mt-4">
                <h5><i class="bi bi-info-circle"></i> 使用说明</h5>
                <ol>
                    <li>下载并解压缩文件到您选择的文件夹。</li>
                    <li>运行 <code>tttt.py</code> 启动应用程序。</li>
                    <li>软件将自动检查更新，确保您使用的是最新版本。</li>
                    <li>在"在线铃声"标签浏览和下载提示音。</li>
                    <li>选择您喜欢的铃声并应用。</li>
                </ol>
            </div>
            
            <div class="alert alert-warning mt-4">
                <i class="bi bi-exclamation-triangle"></i> <strong>注意：</strong> 请确保您已备份原始的微信提示音文件，以便在需要时恢复。
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>