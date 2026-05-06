<?php
// 包含必要的文件
require_once 'includes/db_config.php';
require_once 'includes/functions.php';

// 初始化变量
$sort_by = isset($_GET['sort']) && in_array($_GET['sort'], ['title', 'upload_date', 'download_count', 'like_count']) ? $_GET['sort'] : 'upload_date';
$sort_order = isset($_GET['order']) && $_GET['order'] === 'asc' ? 'ASC' : 'DESC';
$current_page = isset($_GET['page']) ? max(1, intval($_GET['page'])) : 1;
$per_page = 10;
$offset = ($current_page - 1) * $per_page;
$search_term = isset($_GET['search']) ? sanitize_input($_GET['search']) : '';
$sound_type = isset($_GET['sound_type']) ? sanitize_input($_GET['sound_type']) : 'notify';
$allowed_sound_types = ['notify', 'call_ring'];
if (!in_array($sound_type, $allowed_sound_types, true)) {
    $sound_type = 'notify';
}
$page_title = $sound_type === 'call_ring' ? '通话来电铃声库' : '新消息通知铃声库';
$page_subtitle = $sound_type === 'call_ring'
    ? '浏览、试听、下载用于微信 4.x 通话来电铃声的在线资源。'
    : '浏览、试听、下载用于微信提示音的新消息通知资源。';
$self_page = basename($_SERVER['PHP_SELF'] ?? 'ringtones.php');

// 构建查询
$where_clause = "WHERE approved = 1 AND sound_type = ?";
if (!empty($search_term)) {
    $search_term_like = '%' . $search_term . '%';
    $where_clause .= " AND (title LIKE ? OR description LIKE ?)";
}

// 计算总记录数
$count_sql = "SELECT COUNT(*) FROM ringtones $where_clause";
$count_stmt = $mysqli->prepare($count_sql);

if (!empty($search_term)) {
    $count_stmt->bind_param("sss", $sound_type, $search_term_like, $search_term_like);
} else {
    $count_stmt->bind_param("s", $sound_type);
}

$count_stmt->execute();
$count_stmt->bind_result($total_records);
$count_stmt->fetch();
$count_stmt->close();

$total_pages = ceil($total_records / $per_page);

// 获取铃声列表
$sql = "SELECT r.*, u.username FROM ringtones r 
        JOIN users u ON r.user_id = u.id 
        $where_clause
        ORDER BY $sort_by $sort_order
        LIMIT ? OFFSET ?";

$stmt = $mysqli->prepare($sql);

if (!empty($search_term)) {
    $stmt->bind_param("sssii", $sound_type, $search_term_like, $search_term_like, $per_page, $offset);
} else {
    $stmt->bind_param("sii", $sound_type, $per_page, $offset);
}

$stmt->execute();
$result = $stmt->get_result();
$ringtones = [];

while ($row = $result->fetch_assoc()) {
    $ringtones[] = $row;
}

$stmt->close();
?>
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title><?php echo $page_title; ?> - 微信提示音修改器</title>
    <link rel="stylesheet" href="assets/site.css?v=18">
    <style>
        body {
            padding-bottom: 3rem;
        }
        .page-title {
            text-align: center;
            margin-bottom: 1rem;
        }
        .page-subtitle {
            text-align: center;
            color: #60727a;
            margin-bottom: 1.8rem;
        }
    </style>
</head>
<body>
    <div class="container">
        <?php include 'includes/navbar.php'; ?>
        
        <div class="content-container">
            <h2 class="page-title"><?php echo $page_title; ?></h2>
            <p class="page-subtitle"><?php echo $page_subtitle; ?></p>
            
            <!-- 搜索表单 -->
            <form action="<?php echo htmlspecialchars($self_page); ?>" method="get" class="mb-4">
                <input type="hidden" name="sound_type" value="<?php echo htmlspecialchars($sound_type); ?>">
                <div class="input-group">
                    <input type="text" class="form-control" placeholder="搜索铃声..." name="search" value="<?php echo htmlspecialchars($search_term); ?>">
                    <button class="btn btn-primary" type="submit"><i class="bi bi-search"></i> 搜索</button>
                </div>
            </form>

            <div class="btn-group mb-4" role="group" aria-label="铃声类型筛选">
                <a href="?sound_type=notify&sort=<?php echo urlencode($sort_by); ?>&order=<?php echo urlencode($sort_order); ?>&search=<?php echo urlencode($search_term); ?>" class="btn btn-outline-primary <?php echo $sound_type === 'notify' ? 'active' : ''; ?>">新消息通知</a>
                <a href="?sound_type=call_ring&sort=<?php echo urlencode($sort_by); ?>&order=<?php echo urlencode($sort_order); ?>&search=<?php echo urlencode($search_term); ?>" class="btn btn-outline-primary <?php echo $sound_type === 'call_ring' ? 'active' : ''; ?>">通话来电铃声</a>
            </div>
            
            <!-- 排序选项 -->
            <div class="mb-4">
                <div class="card">
                    <div class="card-header bg-light">
                        排序方式
                    </div>
                    <div class="card-body">
                        <div class="row">
                            <div class="col">
                                <a href="?sound_type=<?php echo urlencode($sound_type); ?>&sort=title&order=<?php echo $sort_by == 'title' && $sort_order == 'ASC' ? 'desc' : 'asc'; ?>&search=<?php echo urlencode($search_term); ?>" class="sort-link <?php echo $sort_by == 'title' ? 'current-sort' : ''; ?>">
                                    标题 <?php echo $sort_by == 'title' ? ($sort_order == 'ASC' ? '↑' : '↓') : ''; ?>
                                </a>
                            </div>
                            <div class="col">
                                <a href="?sound_type=<?php echo urlencode($sound_type); ?>&sort=upload_date&order=<?php echo $sort_by == 'upload_date' && $sort_order == 'DESC' ? 'asc' : 'desc'; ?>&search=<?php echo urlencode($search_term); ?>" class="sort-link <?php echo $sort_by == 'upload_date' ? 'current-sort' : ''; ?>">
                                    上传时间 <?php echo $sort_by == 'upload_date' ? ($sort_order == 'ASC' ? '↑' : '↓') : ''; ?>
                                </a>
                            </div>
                            <div class="col">
                                <a href="?sound_type=<?php echo urlencode($sound_type); ?>&sort=download_count&order=<?php echo $sort_by == 'download_count' && $sort_order == 'DESC' ? 'asc' : 'desc'; ?>&search=<?php echo urlencode($search_term); ?>" class="sort-link <?php echo $sort_by == 'download_count' ? 'current-sort' : ''; ?>">
                                    下载量 <?php echo $sort_by == 'download_count' ? ($sort_order == 'ASC' ? '↑' : '↓') : ''; ?>
                                </a>
                            </div>
                            <div class="col">
                                <a href="?sound_type=<?php echo urlencode($sound_type); ?>&sort=like_count&order=<?php echo $sort_by == 'like_count' && $sort_order == 'DESC' ? 'asc' : 'desc'; ?>&search=<?php echo urlencode($search_term); ?>" class="sort-link <?php echo $sort_by == 'like_count' ? 'current-sort' : ''; ?>">
                                    点赞数 <?php echo $sort_by == 'like_count' ? ($sort_order == 'ASC' ? '↑' : '↓') : ''; ?>
                                </a>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- 铃声列表 -->
            <?php if (count($ringtones) > 0): ?>
                <div class="row">
                    <?php foreach ($ringtones as $ringtone): ?>
                        <div class="col-md-6">
                            <div class="card ringtone-card">
                                <div class="card-body">
                                    <h5 class="card-title"><?php echo htmlspecialchars($ringtone['title']); ?></h5>
                                    <h6 class="card-subtitle mb-2 text-primary"><?php echo $ringtone['sound_type'] === 'call_ring' ? '通话来电铃声' : '新消息通知'; ?></h6>
                                    <h6 class="card-subtitle mb-2 text-muted">上传者: <?php echo htmlspecialchars($ringtone['username']); ?></h6>
                                    <p class="card-text">
                                        <?php echo !empty($ringtone['description']) ? htmlspecialchars($ringtone['description']) : '<em>无描述</em>'; ?>
                                    </p>
                                    <div class="mb-3">
                                        <audio controls class="w-100">
                                            <source src="<?php echo htmlspecialchars($ringtone['filepath']); ?>" type="audio/wav">
                                            您的浏览器不支持音频播放。
                                        </audio>
                                    </div>
                                    <div class="d-flex justify-content-between align-items-center">
                                        <div class="text-muted">
                                            <small>
                                                <i class="bi bi-calendar"></i> 
                                                <?php echo date('Y-m-d', strtotime($ringtone['upload_date'])); ?>
                                            </small>
                                        </div>
                                        <div>
                                            <span class="badge bg-info">
                                                <i class="bi bi-download"></i> <?php echo $ringtone['download_count']; ?>
                                            </span>
                                            <span class="badge bg-danger">
                                                <i class="bi bi-heart-fill"></i> <?php echo $ringtone['like_count']; ?>
                                            </span>
                                        </div>
                                    </div>
                                    <div class="mt-3">
                                        <a href="download_ringtone.php?id=<?php echo $ringtone['id']; ?>" class="btn btn-sm btn-outline-primary">
                                            <i class="bi bi-download"></i> 下载
                                        </a>
                                        <button onclick="likeRingtone(<?php echo $ringtone['id']; ?>, this)" class="btn btn-sm btn-outline-danger like-btn" data-ringtone-id="<?php echo $ringtone['id']; ?>">
                                            <i class="bi bi-heart"></i> 点赞
                                        </button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    <?php endforeach; ?>
                </div>
                
                <!-- 分页 -->
                <?php if ($total_pages > 1): ?>
                    <nav aria-label="Page navigation">
                        <ul class="pagination justify-content-center mt-4">
                            <?php if ($current_page > 1): ?>
                                <li class="page-item">
                                    <a class="page-link" href="?page=1&sound_type=<?php echo urlencode($sound_type); ?>&sort=<?php echo $sort_by; ?>&order=<?php echo $sort_order; ?>&search=<?php echo urlencode($search_term); ?>">首页</a>
                                </li>
                                <li class="page-item">
                                    <a class="page-link" href="?page=<?php echo $current_page - 1; ?>&sound_type=<?php echo urlencode($sound_type); ?>&sort=<?php echo $sort_by; ?>&order=<?php echo $sort_order; ?>&search=<?php echo urlencode($search_term); ?>">上一页</a>
                                </li>
                            <?php endif; ?>
                            
                            <?php
                            $start_page = max(1, $current_page - 2);
                            $end_page = min($total_pages, $current_page + 2);
                            
                            for ($i = $start_page; $i <= $end_page; $i++) {
                                echo '<li class="page-item ' . ($current_page == $i ? 'active' : '') . '">';
                                echo '<a class="page-link" href="?page=' . $i . '&sound_type=' . urlencode($sound_type) . '&sort=' . $sort_by . '&order=' . $sort_order . '&search=' . urlencode($search_term) . '">' . $i . '</a>';
                                echo '</li>';
                            }
                            ?>
                            
                            <?php if ($current_page < $total_pages): ?>
                                <li class="page-item">
                                    <a class="page-link" href="?page=<?php echo $current_page + 1; ?>&sound_type=<?php echo urlencode($sound_type); ?>&sort=<?php echo $sort_by; ?>&order=<?php echo $sort_order; ?>&search=<?php echo urlencode($search_term); ?>">下一页</a>
                                </li>
                                <li class="page-item">
                                    <a class="page-link" href="?page=<?php echo $total_pages; ?>&sound_type=<?php echo urlencode($sound_type); ?>&sort=<?php echo $sort_by; ?>&order=<?php echo $sort_order; ?>&search=<?php echo urlencode($search_term); ?>">尾页</a>
                                </li>
                            <?php endif; ?>
                        </ul>
                    </nav>
                <?php endif; ?>
                
            <?php else: ?>
                <div class="alert alert-info">
                    没有找到符合条件的铃声。
                </div>
            <?php endif; ?>
        </div>
    </div>
    
    <script src="assets/site.js?v=18" defer></script>
    <script>
    function likeRingtone(ringtoneId, buttonElement) {
        // 禁用按钮防止重复点击
        buttonElement.disabled = true;
        buttonElement.innerHTML = '<i class="bi bi-hourglass-split"></i> 处理中...';
        
        // 发送AJAX请求
        fetch('api/like_ringtone.php', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: 'ringtone_id=' + ringtoneId
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // 更新按钮文本和样式
                if (data.liked) {
                    buttonElement.innerHTML = '<i class="bi bi-heart-fill"></i> 已赞 (' + data.like_count + ')';
                    buttonElement.className = 'btn btn-sm btn-danger like-btn';
                } else {
                    buttonElement.innerHTML = '<i class="bi bi-heart"></i> 点赞 (' + data.like_count + ')';
                    buttonElement.className = 'btn btn-sm btn-outline-danger like-btn';
                }
                
                // 更新点赞数显示
                updateLikeCountDisplay(ringtoneId, data.like_count);
                
                // 显示成功消息
                showMessage(data.message, 'success');
            } else {
                // 显示错误消息
                showMessage(data.message || '点赞失败', 'error');
                // 恢复按钮
                buttonElement.innerHTML = '<i class="bi bi-heart"></i> 点赞';
            }
        })
        .catch(error => {
            console.error('点赞请求失败:', error);
            showMessage('网络错误，请稍后重试', 'error');
            // 恢复按钮
            buttonElement.innerHTML = '<i class="bi bi-heart"></i> 点赞';
        })
        .finally(() => {
            // 重新启用按钮
            buttonElement.disabled = false;
        });
    }
    
    function updateLikeCountDisplay(ringtoneId, newLikeCount) {
        // 查找并更新点赞数显示
        const badges = document.querySelectorAll('.badge.bg-danger');
        badges.forEach(badge => {
            if (badge.innerHTML.includes('bi-heart-fill')) {
                // 找到对应的铃声卡片
                const card = badge.closest('.card');
                const likeBtn = card.querySelector('.like-btn[data-ringtone-id="' + ringtoneId + '"]');
                if (likeBtn) {
                    badge.innerHTML = '<i class="bi bi-heart-fill"></i> ' + newLikeCount;
                }
            }
        });
    }
    
    function showMessage(message, type) {
        // 创建提示消息
        const alertClass = type === 'success' ? 'alert-success' : 'alert-danger';
        const alertHtml = `
            <div class="alert ${alertClass} alert-dismissible fade show" role="alert" style="position: fixed; top: 20px; right: 20px; z-index: 9999; min-width: 300px;">
                ${message}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        `;
        
        // 添加到页面
        document.body.insertAdjacentHTML('beforeend', alertHtml);
        
        // 3秒后自动消失
        setTimeout(() => {
            const alerts = document.querySelectorAll('.alert');
            if (alerts.length > 0) {
                alerts[alerts.length - 1].remove();
            }
        }, 3000);
    }
    </script>
</body>
</html> 
