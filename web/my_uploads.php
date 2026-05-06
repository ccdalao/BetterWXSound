<?php
require_once 'includes/db_config.php';
require_once 'includes/functions.php';

if (!is_logged_in()) {
    redirect('login.php');
}

$user_id = intval($_SESSION['user_id']);
$current_page = isset($_GET['page']) ? max(1, intval($_GET['page'])) : 1;
$per_page = 10;
$offset = ($current_page - 1) * $per_page;

$status_filter = isset($_GET['status']) ? sanitize_input($_GET['status']) : 'all';
$allowed_status = ['all', 'approved', 'pending'];
if (!in_array($status_filter, $allowed_status, true)) {
    $status_filter = 'all';
}

$where_clause = "WHERE user_id = ?";
if ($status_filter === 'approved') {
    $where_clause .= " AND approved = 1";
} elseif ($status_filter === 'pending') {
    $where_clause .= " AND approved = 0";
}

$stats_sql = "
    SELECT
        COUNT(*) AS total_uploads,
        SUM(CASE WHEN approved = 1 THEN 1 ELSE 0 END) AS approved_uploads,
        SUM(CASE WHEN approved = 0 THEN 1 ELSE 0 END) AS pending_uploads,
        COALESCE(SUM(download_count), 0) AS total_downloads
    FROM ringtones
    WHERE user_id = ?
";
$stats_stmt = $mysqli->prepare($stats_sql);
$stats_stmt->bind_param("i", $user_id);
$stats_stmt->execute();
$stats_result = $stats_stmt->get_result();
$stats = $stats_result->fetch_assoc() ?: [
    'total_uploads' => 0,
    'approved_uploads' => 0,
    'pending_uploads' => 0,
    'total_downloads' => 0
];
$stats_stmt->close();

$count_sql = "SELECT COUNT(*) AS total_records FROM ringtones $where_clause";
$count_stmt = $mysqli->prepare($count_sql);
$count_stmt->bind_param("i", $user_id);
$count_stmt->execute();
$count_result = $count_stmt->get_result();
$total_records = intval(($count_result->fetch_assoc()['total_records'] ?? 0));
$count_stmt->close();

$total_pages = max(1, (int)ceil($total_records / $per_page));
if ($current_page > $total_pages) {
    $current_page = $total_pages;
    $offset = ($current_page - 1) * $per_page;
}

$sql = "
    SELECT id, title, sound_type, description, filepath, filename, filesize, upload_date, approved, download_count, like_count
    FROM ringtones
    $where_clause
    ORDER BY upload_date DESC
    LIMIT ? OFFSET ?
";
$stmt = $mysqli->prepare($sql);
$stmt->bind_param("iii", $user_id, $per_page, $offset);
$stmt->execute();
$result = $stmt->get_result();
$my_uploads = [];
while ($row = $result->fetch_assoc()) {
    $my_uploads[] = $row;
}
$stmt->close();

function format_filesize($size_in_bytes) {
    if ($size_in_bytes >= 1024 * 1024) {
        return round($size_in_bytes / (1024 * 1024), 2) . ' MB';
    }

    if ($size_in_bytes >= 1024) {
        return round($size_in_bytes / 1024, 2) . ' KB';
    }

    return intval($size_in_bytes) . ' B';
}
?>
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>我的上传 - 微信提示音修改器</title>
    <link rel="stylesheet" href="assets/site.css?v=18">
    <style>
        body {
            padding-bottom: 3rem;
        }
        .page-title {
            text-align: center;
            margin-bottom: 0.9rem;
        }
        .page-subtitle {
            text-align: center;
            color: #60727a;
            margin-bottom: 1.8rem;
        }
        .summary-card {
            text-align: center;
            height: 100%;
        }
        .summary-value {
            font-size: 2rem;
            font-weight: 700;
            color: #0070ff;
            margin-bottom: 0.45rem;
        }
        .summary-label {
            color: #60727a;
        }
        .upload-meta {
            display: flex;
            flex-wrap: wrap;
            gap: 0.75rem;
            margin: 1rem 0;
            color: #60727a;
            font-size: 0.95rem;
        }
        .status-note {
            margin-bottom: 1.2rem;
            padding: 0.95rem 1rem;
            border-radius: 16px;
            background: #f6fbfb;
            border: 1px solid #dceceb;
            color: #60727a;
        }
        .card-actions {
            display: flex;
            flex-wrap: wrap;
            gap: 0.75rem;
            margin-top: 1rem;
        }
    </style>
</head>
<body>
    <div class="container">
        <?php include 'includes/navbar.php'; ?>

        <div class="content-container">
            <h2 class="page-title">我的上传</h2>
            <p class="page-subtitle">这里可以查看你自己上传的铃声、下载量以及当前审核状态。</p>

            <div class="row mb-4">
                <div class="col-md-4 mb-3">
                    <div class="card summary-card">
                        <div class="card-body">
                            <div class="summary-value"><?php echo intval($stats['total_uploads']); ?></div>
                            <div class="summary-label">总上传数</div>
                        </div>
                    </div>
                </div>
                <div class="col-md-4 mb-3">
                    <div class="card summary-card">
                        <div class="card-body">
                            <div class="summary-value"><?php echo intval($stats['approved_uploads']); ?></div>
                            <div class="summary-label">已审核通过</div>
                        </div>
                    </div>
                </div>
                <div class="col-md-4 mb-3">
                    <div class="card summary-card">
                        <div class="card-body">
                            <div class="summary-value"><?php echo intval($stats['total_downloads']); ?></div>
                            <div class="summary-label">累计下载量</div>
                        </div>
                    </div>
                </div>
            </div>

            <div class="status-note">
                待审核的铃声只有你和管理员能看到；审核通过后才会出现在公开铃声库中。
            </div>

            <div class="btn-group mb-4" role="group" aria-label="状态筛选">
                <a href="?status=all" class="btn btn-outline-primary <?php echo $status_filter === 'all' ? 'active' : ''; ?>">全部</a>
                <a href="?status=approved" class="btn btn-outline-success <?php echo $status_filter === 'approved' ? 'active' : ''; ?>">已通过</a>
                <a href="?status=pending" class="btn btn-outline-warning <?php echo $status_filter === 'pending' ? 'active' : ''; ?>">待审核</a>
            </div>

            <?php if (count($my_uploads) > 0): ?>
                <div class="row">
                    <?php foreach ($my_uploads as $ringtone): ?>
                        <div class="col-md-6 mb-4">
                            <div class="card ringtone-card h-100">
                                <div class="card-body">
                                    <div class="d-flex justify-content-between align-items-center mb-3">
                                        <h5 class="card-title mb-0"><?php echo htmlspecialchars($ringtone['title']); ?></h5>
                                        <?php if (intval($ringtone['approved']) === 1): ?>
                                            <span class="badge bg-success">已审核</span>
                                        <?php else: ?>
                                            <span class="badge bg-warning">待审核</span>
                                        <?php endif; ?>
                                    </div>

                                    <div class="mb-2 text-primary">
                                        <?php echo ($ringtone['sound_type'] ?? 'notify') === 'call_ring' ? '通话来电铃声' : '新消息通知'; ?>
                                    </div>

                                    <p class="card-text">
                                        <?php echo !empty($ringtone['description']) ? htmlspecialchars($ringtone['description']) : '<em>暂无描述</em>'; ?>
                                    </p>

                                    <div class="mb-3">
                                        <audio controls class="w-100">
                                            <source src="<?php echo htmlspecialchars($ringtone['filepath']); ?>" type="audio/wav">
                                            您的浏览器不支持音频播放。
                                        </audio>
                                    </div>

                                    <div class="upload-meta">
                                        <span><i class="bi bi-calendar"></i> 上传时间：<?php echo date('Y-m-d H:i', strtotime($ringtone['upload_date'])); ?></span>
                                        <span>文件大小：<?php echo format_filesize(intval($ringtone['filesize'])); ?></span>
                                        <span>原文件名：<?php echo htmlspecialchars($ringtone['filename']); ?></span>
                                    </div>

                                    <div class="d-flex justify-content-between align-items-center">
                                        <div>
                                            <span class="badge bg-info">
                                                <i class="bi bi-download"></i> <?php echo intval($ringtone['download_count']); ?>
                                            </span>
                                            <span class="badge bg-danger">
                                                <i class="bi bi-heart-fill"></i> <?php echo intval($ringtone['like_count']); ?>
                                            </span>
                                        </div>
                                        <div class="text-muted">
                                            ID：<?php echo intval($ringtone['id']); ?>
                                        </div>
                                    </div>

                                    <div class="card-actions">
                                        <?php if (intval($ringtone['approved']) === 1): ?>
                                            <a href="download_ringtone.php?id=<?php echo intval($ringtone['id']); ?>" class="btn btn-sm btn-outline-primary">
                                                <i class="bi bi-download"></i> 下载
                                            </a>
                                            <a href="ringtones.php" class="btn btn-sm btn-outline-secondary">公开铃声库</a>
                                        <?php else: ?>
                                            <span class="btn btn-sm btn-outline-warning" style="pointer-events: none;">等待管理员审核</span>
                                        <?php endif; ?>
                                    </div>
                                </div>
                            </div>
                        </div>
                    <?php endforeach; ?>
                </div>

                <?php if ($total_pages > 1): ?>
                    <nav aria-label="我的上传分页">
                        <ul class="pagination justify-content-center mt-4">
                            <?php if ($current_page > 1): ?>
                                <li class="page-item">
                                    <a class="page-link" href="?page=1&status=<?php echo urlencode($status_filter); ?>">首页</a>
                                </li>
                                <li class="page-item">
                                    <a class="page-link" href="?page=<?php echo $current_page - 1; ?>&status=<?php echo urlencode($status_filter); ?>">上一页</a>
                                </li>
                            <?php endif; ?>

                            <?php
                            $start_page = max(1, $current_page - 2);
                            $end_page = min($total_pages, $current_page + 2);
                            for ($i = $start_page; $i <= $end_page; $i++) {
                                echo '<li class="page-item ' . ($current_page === $i ? 'active' : '') . '">';
                                echo '<a class="page-link" href="?page=' . $i . '&status=' . urlencode($status_filter) . '">' . $i . '</a>';
                                echo '</li>';
                            }
                            ?>

                            <?php if ($current_page < $total_pages): ?>
                                <li class="page-item">
                                    <a class="page-link" href="?page=<?php echo $current_page + 1; ?>&status=<?php echo urlencode($status_filter); ?>">下一页</a>
                                </li>
                                <li class="page-item">
                                    <a class="page-link" href="?page=<?php echo $total_pages; ?>&status=<?php echo urlencode($status_filter); ?>">尾页</a>
                                </li>
                            <?php endif; ?>
                        </ul>
                    </nav>
                <?php endif; ?>
            <?php else: ?>
                <div class="alert alert-info">
                    当前筛选条件下还没有上传记录。你可以先去 <a href="upload.php">上传铃声</a>。
                </div>
            <?php endif; ?>
        </div>
    </div>

    <script src="assets/site.js?v=18" defer></script>
</body>
</html>
