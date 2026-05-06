<?php
// 包含必要的文件
require_once '../includes/db_config.php';
require_once '../includes/functions.php';

// 检查用户是否为管理员，如果不是则重定向
if (!is_admin()) {
    redirect('../login.php');
}

// 初始化变量
$filter = isset($_GET['filter']) ? sanitize_input($_GET['filter']) : 'pending';
$current_page = isset($_GET['page']) ? max(1, intval($_GET['page'])) : 1;
$per_page = 10;
$offset = ($current_page - 1) * $per_page;

// 构建查询条件
$where_clause = "";
if ($filter === 'pending') {
    $where_clause = "WHERE r.approved = 0";
} elseif ($filter === 'approved') {
    $where_clause = "WHERE r.approved = 1";
} // 否则显示全部

// 计算总记录数
$count_sql = "SELECT COUNT(*) FROM ringtones r $where_clause";
$count_stmt = $mysqli->prepare($count_sql);
$count_stmt->execute();
$count_stmt->bind_result($total_records);
$count_stmt->fetch();
$count_stmt->close();

$total_pages = ceil($total_records / $per_page);

// 获取铃声列表
$sql = "SELECT r.*, u.username FROM ringtones r 
        JOIN users u ON r.user_id = u.id 
        $where_clause
        ORDER BY r.upload_date DESC
        LIMIT ? OFFSET ?";

$stmt = $mysqli->prepare($sql);
$stmt->bind_param("ii", $per_page, $offset);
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
    <title>管理面板 - 微信提示音修改器</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.8.1/font/bootstrap-icons.css">
    <style>
        body {
            background-color: #f8f9fa;
            padding-top: 20px;
            padding-bottom: 50px;
        }
        .content-container {
            max-width: 1200px;
            margin: 0 auto;
            background-color: #fff;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 0 10px rgba(0,0,0,0.1);
        }
        .page-title {
            margin-bottom: 30px;
        }
        .admin-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
        }
        .badge-admin {
            background-color: #6c757d;
            color: white;
            padding: 5px 10px;
            border-radius: 5px;
            margin-left: 10px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="content-container">
            <div class="admin-header">
                <div>
                    <h2 class="page-title">管理面板 <span class="badge-admin">管理员</span></h2>
                </div>
                <div>
                    <a href="../index.php" class="btn btn-outline-secondary">
                        <i class="bi bi-arrow-left"></i> 返回网站
                    </a>
                </div>
            </div>
            
            <!-- 过滤器 -->
            <div class="btn-group mb-4" role="group" aria-label="过滤器">
                <a href="?filter=all" class="btn btn-outline-primary <?php echo $filter === 'all' ? 'active' : ''; ?>">
                    全部
                </a>
                <a href="?filter=pending" class="btn btn-outline-warning <?php echo $filter === 'pending' ? 'active' : ''; ?>">
                    待审核 <span class="badge bg-warning text-dark" id="pending-count"></span>
                </a>
                <a href="?filter=approved" class="btn btn-outline-success <?php echo $filter === 'approved' ? 'active' : ''; ?>">
                    已批准
                </a>
            </div>
            
            <!-- 铃声列表 -->
            <?php if (count($ringtones) > 0): ?>
                <div class="table-responsive">
                    <table class="table table-striped table-hover">
                        <thead>
                            <tr>
                                <th>ID</th>
                                <th>标题</th>
                                <th>描述</th>
                                <th>上传者</th>
                                <th>上传时间</th>
                                <th>文件</th>
                                <th>下载/点赞</th>
                                <th>状态</th>
                                <th>操作</th>
                            </tr>
                        </thead>
                        <tbody>
                            <?php foreach ($ringtones as $ringtone): ?>
                                <tr>
                                    <td><?php echo $ringtone['id']; ?></td>
                                    <td><?php echo htmlspecialchars($ringtone['title']); ?></td>
                                    <td>
                                        <?php echo !empty($ringtone['description']) ? 
                                            (strlen($ringtone['description']) > 50 ? 
                                                htmlspecialchars(substr($ringtone['description'], 0, 50)) . '...' : 
                                                htmlspecialchars($ringtone['description'])) : 
                                            '<em>无描述</em>'; ?>
                                    </td>
                                    <td><?php echo htmlspecialchars($ringtone['username']); ?></td>
                                    <td><?php echo date('Y-m-d', strtotime($ringtone['upload_date'])); ?></td>
                                    <td>
                                        <audio controls style="width: 150px;">
                                            <source src="../<?php echo htmlspecialchars($ringtone['filepath']); ?>" type="audio/wav">
                                        </audio>
                                    </td>
                                    <td>
                                        <i class="bi bi-download"></i> <?php echo $ringtone['download_count']; ?> / 
                                        <i class="bi bi-heart-fill text-danger"></i> <?php echo $ringtone['like_count']; ?>
                                    </td>
                                    <td>
                                        <?php if ($ringtone['approved']): ?>
                                            <span class="badge bg-success">已批准</span>
                                        <?php else: ?>
                                            <span class="badge bg-warning text-dark">待审核</span>
                                        <?php endif; ?>
                                    </td>
                                    <td>
                                        <?php if (!$ringtone['approved']): ?>
                                            <button class="btn btn-sm btn-success approve-btn" data-id="<?php echo $ringtone['id']; ?>">
                                                <i class="bi bi-check-circle"></i> 批准
                                            </button>
                                        <?php else: ?>
                                            <button class="btn btn-sm btn-warning unapprove-btn" data-id="<?php echo $ringtone['id']; ?>">
                                                <i class="bi bi-x-circle"></i> 取消批准
                                            </button>
                                        <?php endif; ?>
                                        <button class="btn btn-sm btn-danger delete-btn" data-id="<?php echo $ringtone['id']; ?>" data-title="<?php echo htmlspecialchars($ringtone['title']); ?>">
                                            <i class="bi bi-trash"></i> 删除
                                        </button>
                                    </td>
                                </tr>
                            <?php endforeach; ?>
                        </tbody>
                    </table>
                </div>
                
                <!-- 分页 -->
                <?php if ($total_pages > 1): ?>
                    <nav aria-label="Page navigation">
                        <ul class="pagination justify-content-center mt-4">
                            <?php if ($current_page > 1): ?>
                                <li class="page-item">
                                    <a class="page-link" href="?page=1&filter=<?php echo $filter; ?>">首页</a>
                                </li>
                                <li class="page-item">
                                    <a class="page-link" href="?page=<?php echo $current_page - 1; ?>&filter=<?php echo $filter; ?>">上一页</a>
                                </li>
                            <?php endif; ?>
                            
                            <?php
                            $start_page = max(1, $current_page - 2);
                            $end_page = min($total_pages, $current_page + 2);
                            
                            for ($i = $start_page; $i <= $end_page; $i++) {
                                echo '<li class="page-item ' . ($current_page == $i ? 'active' : '') . '">';
                                echo '<a class="page-link" href="?page=' . $i . '&filter=' . $filter . '">' . $i . '</a>';
                                echo '</li>';
                            }
                            ?>
                            
                            <?php if ($current_page < $total_pages): ?>
                                <li class="page-item">
                                    <a class="page-link" href="?page=<?php echo $current_page + 1; ?>&filter=<?php echo $filter; ?>">下一页</a>
                                </li>
                                <li class="page-item">
                                    <a class="page-link" href="?page=<?php echo $total_pages; ?>&filter=<?php echo $filter; ?>">尾页</a>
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
    
    <!-- 确认删除对话框 -->
    <div class="modal fade" id="deleteModal" tabindex="-1" aria-labelledby="deleteModalLabel" aria-hidden="true">
        <div class="modal-dialog">
            <div class="modal-content">
                <div class="modal-header">
                    <h5 class="modal-title" id="deleteModalLabel">确认删除</h5>
                    <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body">
                    您确定要删除铃声 "<span id="ringtone-title"></span>" 吗？此操作无法撤销。
                </div>
                <div class="modal-footer">
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">取消</button>
                    <button type="button" class="btn btn-danger" id="confirm-delete">删除</button>
                </div>
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        document.addEventListener('DOMContentLoaded', function() {
            // 更新待审核数量
            fetch('../api/pending_count.php')
                .then(response => response.json())
                .then(data => {
                    if (data.count > 0) {
                        document.getElementById('pending-count').textContent = data.count;
                    }
                });
            
            // 批准按钮点击事件
            document.querySelectorAll('.approve-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    const ringtoneId = this.getAttribute('data-id');
                    approveRingtone(ringtoneId, true);
                });
            });
            
            // 取消批准按钮点击事件
            document.querySelectorAll('.unapprove-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    const ringtoneId = this.getAttribute('data-id');
                    approveRingtone(ringtoneId, false);
                });
            });
            
            // 批准/取消批准函数
            function approveRingtone(ringtoneId, approve) {
                fetch('../api/admin_approve.php', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/x-www-form-urlencoded',
                    },
                    body: `id=${ringtoneId}&approve=${approve ? 1 : 0}`
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        // 刷新页面以反映更改
                        location.reload();
                    } else {
                        alert('操作失败: ' + data.message);
                    }
                })
                .catch(error => {
                    console.error('Error:', error);
                    alert('发生错误，请重试。');
                });
            }
            
            // 删除按钮点击事件
            let ringtoneIdToDelete = null;
            
            document.querySelectorAll('.delete-btn').forEach(btn => {
                btn.addEventListener('click', function() {
                    ringtoneIdToDelete = this.getAttribute('data-id');
                    const ringtoneTitle = this.getAttribute('data-title');
                    document.getElementById('ringtone-title').textContent = ringtoneTitle;
                    
                    const deleteModal = new bootstrap.Modal(document.getElementById('deleteModal'));
                    deleteModal.show();
                });
            });
            
            // 确认删除按钮点击事件
            document.getElementById('confirm-delete').addEventListener('click', function() {
                if (ringtoneIdToDelete) {
                    fetch('../api/admin_delete.php', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/x-www-form-urlencoded',
                        },
                        body: `id=${ringtoneIdToDelete}`
                    })
                    .then(response => response.json())
                    .then(data => {
                        if (data.success) {
                            // 关闭模态框并刷新页面
                            bootstrap.Modal.getInstance(document.getElementById('deleteModal')).hide();
                            location.reload();
                        } else {
                            alert('删除失败: ' + data.message);
                        }
                    })
                    .catch(error => {
                        console.error('Error:', error);
                        alert('发生错误，请重试。');
                    });
                }
            });
        });
    </script>
</body>
</html> 