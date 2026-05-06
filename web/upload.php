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
$sound_type = 'notify';
$error_message = $success_message = '';

// 如果表单已提交
if ($_SERVER['REQUEST_METHOD'] == 'POST') {
    // 获取表单数据
    $title = sanitize_input($_POST['title'] ?? '');
    $description = sanitize_input($_POST['description'] ?? '');
    $sound_type = sanitize_input($_POST['sound_type'] ?? 'notify');
    $allowed_sound_types = ['notify', 'call_ring'];
    if (!in_array($sound_type, $allowed_sound_types, true)) {
        $sound_type = 'notify';
    }
    
    // 基本验证
    if (empty($title)) {
        $error_message = '请输入铃声标题。';
    } elseif (!isset($_FILES['ringtone_file'])) {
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
            $upload_relative_dir = 'uploads/ringtones/';
            $upload_dir = __DIR__ . DIRECTORY_SEPARATOR . 'uploads' . DIRECTORY_SEPARATOR . 'ringtones' . DIRECTORY_SEPARATOR;
            
            // 确保上传目录存在
            if (!is_dir($upload_dir)) {
                if (!mkdir($upload_dir, 0755, true) && !is_dir($upload_dir)) {
                    $error_message = '上传目录创建失败，请联系管理员检查服务器权限。';
                }
            }

            if (empty($error_message) && !is_writable($upload_dir)) {
                $error_message = '上传目录不可写，请联系管理员检查权限配置。';
            }

            $filepath = $upload_relative_dir . $new_filename;
            $absolute_filepath = $upload_dir . $new_filename;

            // 上传文件
            if (empty($error_message) && move_uploaded_file($file['tmp_name'], $absolute_filepath)) {
                // 插入数据库
                $stmt = $mysqli->prepare("INSERT INTO ringtones (user_id, title, sound_type, description, filename, filepath, filesize) VALUES (?, ?, ?, ?, ?, ?, ?)");
                if ($stmt) {
                    $stmt->bind_param("isssssi", $user_id, $title, $sound_type, $description, $filename, $filepath, $filesize);

                    if ($stmt->execute()) {
                        $success_message = '铃声上传成功！管理员审核后将可用于在线下载。';
                        $title = $description = '';
                        $sound_type = 'notify';
                    } else {
                        $error_message = '上传成功，但写入数据库失败，请稍后重试。';
                        // 删除已上传的文件
                        if (file_exists($absolute_filepath)) {
                            unlink($absolute_filepath);
                        }
                    }

                    $stmt->close();
                } else {
                    $error_message = '上传成功，但数据库语句初始化失败，请检查表结构。';
                    // 删除已上传的文件
                    if (file_exists($absolute_filepath)) {
                        unlink($absolute_filepath);
                    }
                }
            } elseif (empty($error_message)) {
                $error_message = '文件写入失败，请检查 PHP 上传目录或磁盘权限配置。';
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
    <link rel="stylesheet" href="assets/site.css?v=18">
    <style>
        body {
            padding-bottom: 3rem;
        }
        .page-title {
            text-align: center;
            margin-bottom: 1rem;
        }
        .upload-note {
            margin-bottom: 1.5rem;
            padding: 1rem 1.1rem;
            border-radius: 16px;
            background: #f6fbfb;
            border: 1px solid #dceceb;
            color: #60727a;
        }
    </style>
</head>
<body>
    <div class="container">
        <?php include 'includes/navbar.php'; ?>
        
        <div class="upload-container">
            <h2 class="page-title">上传铃声</h2>
            <p class="text-center text-muted mb-4">建议优先上传处理好的短提示音，审核会更快。</p>
            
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

            <div class="upload-note">
                支持 `.wav` 文件。系统会检查文件头和扩展名，尽量兼容不同浏览器或 Windows 环境下的上传识别差异。
            </div>
            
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
                    <label for="sound_type" class="form-label">铃声类型</label>
                    <select class="form-control" id="sound_type" name="sound_type" required>
                        <option value="notify" <?php echo $sound_type === 'notify' ? 'selected' : ''; ?>>新消息通知</option>
                        <option value="call_ring" <?php echo $sound_type === 'call_ring' ? 'selected' : ''; ?>>通话来电铃声</option>
                    </select>
                    <small class="form-text text-muted">请按实际用途选择类型，客户端会按类型展示并应用到对应微信 4.x 声音目标。</small>
                </div>
                <div class="mb-3">
                    <label for="ringtone_file" class="form-label">选择铃声文件 (仅支持WAV格式)</label>
                    <input type="file" class="form-control" id="ringtone_file" name="ringtone_file" accept=".wav,.wave" required>
                    <small class="form-text text-muted">建议使用 WAV 格式短音频，文件大小不超过 5MB。原始提示音更短时，客户端侧可能会做截断。</small>
                </div>
                <div class="mb-3 form-check">
                    <input type="checkbox" class="form-check-input" id="agree_terms" required>
                    <label class="form-check-label" for="agree_terms">我确认我有权上传此铃声，并同意网站的使用条款。</label>
                </div>
                <button type="submit" class="btn btn-primary">上传铃声</button>
            </form>
        </div>
    </div>
    
    <script src="assets/site.js?v=18" defer></script>
</body>
</html> 
