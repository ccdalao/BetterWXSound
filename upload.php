<?php
// 包含必要的文件
require_once 'includes/db_config.php';
require_once 'includes/functions.php';

// 检查用户是否已登录，未登录则重定向到登录页面
if (!is_logged_in()) {
    redirect('login.php');
}

// 初始化变量
$title = $description = '';
$error_message = $success_message = '';

// 如果表单已提交
if ($_SERVER['REQUEST_METHOD'] == 'POST') {
    // 获取表单数据
    $title = sanitize_input($_POST['title'] ?? '');
    $description = sanitize_input($_POST['description'] ?? '');
    
    // 基本验证
    if (empty($title)) {
        $error_message = '请输入铃声标题。';
    } elseif (!isset($_FILES['ringtone_file']) || $_FILES['ringtone_file']['error'] != 0) {
        $error_message = '请选择要上传的铃声文件。';
    } else {
        // 验证文件
        $file = $_FILES['ringtone_file'];
        $file_validation = validate_audio_file($file);
        
        if (!$file_validation['valid']) {
            $error_message = $file_validation['error'];
        } else {
            // 准备上传
            $user_id = $_SESSION['user_id'];
            $filename = $file['name'];
            $filesize = $file['size'];
            
            // 创建唯一文件名
            $new_filename = generate_unique_filename($filename);
            $upload_dir = 'uploads/ringtones/';
            
            // 确保上传目录存在
            if (!is_dir($upload_dir)) {
                mkdir($upload_dir, 0755, true);
            }
            
            $filepath = $upload_dir . $new_filename;
            
            // 上传文件
            if (move_uploaded_file($file['tmp_name'], $filepath)) {
                // 插入数据库
                $stmt = $mysqli->prepare("INSERT INTO ringtones (user_id, title, description, filename, filepath, filesize) VALUES (?, ?, ?, ?, ?, ?)");
                $stmt->bind_param("issssi", $user_id, $title, $description, $filename, $filepath, $filesize);
                
                if ($stmt->execute()) {
                    $success_message = '铃声上传成功！管理员审核后将可用于在线下载。';
                    $title = $description = ''; // 清空表单
                } else {
                    $error_message = '上传失败，请重试。';
                    // 删除已上传的文件
                    if (file_exists($filepath)) {
                        unlink($filepath);
                    }
                }
                
                $stmt->close();
            } else {
                $error_message = '文件上传失败，请重试。';
            }
        }
    }
}
?>
<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>上传铃声 - 微信提示音修改器</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css">
    <style>
        body {
            background-color: #f8f9fa;
            padding-top: 20px;
            padding-bottom: 50px;
        }
        .upload-container {
            max-width: 700px;
            margin: 0 auto;
            background-color: #fff;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 0 10px rgba(0,0,0,0.1);
        }
        .page-title {
            text-align: center;
            margin-bottom: 30px;
        }
        .btn-primary {
            background-color: #16C4AF;
            border-color: #16C4AF;
        }
        .btn-primary:hover {
            background-color: #12A897;
            border-color: #12A897;
        }
        .nav-link {
            color: #16C4AF;
        }
        .nav-link:hover {
            color: #12A897;
        }
    </style>
</head>
<body>
    <div class="container">
        <?php include 'includes/navbar.php'; ?>
        
        <div class="upload-container">
            <h2 class="page-title">上传铃声</h2>
            
            <?php if (!empty($error_message)): ?>
                <div class="alert alert-danger">
                    <?php echo $error_message; ?>
                </div>
            <?php endif; ?>
            
            <?php if (!empty($success_message)): ?>
                <div class="alert alert-success">
                    <?php echo $success_message; ?>
                </div>
            <?php endif; ?>
            
            <form action="upload.php" method="post" enctype="multipart/form-data">
                <div class="mb-3">
                    <label for="title" class="form-label">铃声标题</label>
                    <input type="text" class="form-control" id="title" name="title" value="<?php echo htmlspecialchars($title); ?>" required>
                </div>
                <div class="mb-3">
                    <label for="description" class="form-label">描述</label>
                    <textarea class="form-control" id="description" name="description" rows="3"><?php echo htmlspecialchars($description); ?></textarea>
                </div>
                <div class="mb-3">
                    <label for="ringtone_file" class="form-label">选择铃声文件 (仅支持WAV格式)</label>
                    <input type="file" class="form-control" id="ringtone_file" name="ringtone_file" accept=".wav" required>
                    <small class="form-text text-muted">文件大小限制: 5MB</small>
                </div>
                <div class="mb-3 form-check">
                    <input type="checkbox" class="form-check-input" id="agree_terms" required>
                    <label class="form-check-label" for="agree_terms">我确认我有权上传此铃声，并同意网站的使用条款。</label>
                </div>
                <button type="submit" class="btn btn-primary">上传铃声</button>
            </form>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html> 