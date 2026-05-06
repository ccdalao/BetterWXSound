<?php
// 启动SESSION（如果尚未启动）
function start_session_if_not_started() {
    if (session_status() === PHP_SESSION_NONE) {
        session_start();
    }
}

// 检查用户是否已登录
function is_logged_in() {
    start_session_if_not_started();
    
    return isset($_SESSION['user_id']) && !empty($_SESSION['user_id']);
}

// 检查用户是否是管理员
function is_admin() {
    if (!is_logged_in()) {
        return false;
    }
    
    return isset($_SESSION['is_admin']) && $_SESSION['is_admin'] === true;
}

// 安全处理输入，防止SQL注入和XSS攻击
function sanitize_input($data) {
    global $mysqli;
    $data = trim($data);
    $data = stripslashes($data);
    $data = htmlspecialchars($data);
    if ($mysqli) {
        $data = $mysqli->real_escape_string($data);
    }
    return $data;
}

// 生成随机字符串，用于安全令牌等
function generate_random_token($length = 32) {
    return bin2hex(random_bytes($length / 2));
}

// 安全散列密码
function hash_password($password) {
    return password_hash($password, PASSWORD_DEFAULT);
}

// 验证密码是否匹配
function verify_password($password, $hash) {
    return password_verify($password, $hash);
}

// 重定向到指定URL
function redirect($url) {
    header("Location: $url");
    exit;
}

// 获取基础URL
function get_base_url() {
    $protocol = isset($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off' ? 'https' : 'http';
    $host = $_SERVER['HTTP_HOST'];
    $uri = rtrim(dirname($_SERVER['PHP_SELF']), '/\\');
    
    // 如果函数从api子目录调用，返回到上级目录
    if (strpos($uri, '/api') !== false) {
        $uri = dirname($uri);
    }
    
    return "$protocol://$host$uri";
}

// 检查文件是否为WAV格式
function is_valid_wav_file($file_path) {
    // 检查文件存在
    if (!file_exists($file_path)) {
        return false;
    }
    
    // 检查MIME类型
    $finfo = finfo_open(FILEINFO_MIME_TYPE);
    $mime_type = finfo_file($finfo, $file_path);
    finfo_close($finfo);
    
    $valid_mime_types = ['audio/x-wav', 'audio/wav', 'audio/wave', 'audio/x-pn-wav'];
    
    if (!in_array($mime_type, $valid_mime_types)) {
        return false;
    }
    
    // 文件头检查
    $handle = fopen($file_path, 'rb');
    if (!$handle) {
        return false;
    }
    
    // WAV文件头格式检查: RIFF....WAVE
    $header = fread($handle, 12);
    fclose($handle);
    
    if (substr($header, 0, 4) !== 'RIFF' || substr($header, 8, 4) !== 'WAVE') {
        return false;
    }
    
    return true;
}

// 验证上传的音频文件
function validate_audio_file($file) {
    $max_size = 5 * 1024 * 1024; // 5MB
    $valid = true;
    $error = '';
    
    // 检查错误码
    if ($file['error'] !== UPLOAD_ERR_OK) {
        $valid = false;
        switch ($file['error']) {
            case UPLOAD_ERR_INI_SIZE:
            case UPLOAD_ERR_FORM_SIZE:
                $error = '文件超出大小限制。';
                break;
            case UPLOAD_ERR_PARTIAL:
                $error = '文件只有部分被上传。';
                break;
            case UPLOAD_ERR_NO_FILE:
                $error = '没有文件被上传。';
                break;
            default:
                $error = '上传过程中发生错误。';
                break;
        }
        return ['valid' => $valid, 'error' => $error];
    }
    
    // 检查文件大小
    if ($file['size'] > $max_size) {
        $valid = false;
        $error = '文件大小不能超过5MB。';
        return ['valid' => $valid, 'error' => $error];
    }
    
    // 检查MIME类型
    $finfo = finfo_open(FILEINFO_MIME_TYPE);
    $mime_type = finfo_file($finfo, $file['tmp_name']);
    finfo_close($finfo);
    
    $valid_mime_types = ['audio/x-wav', 'audio/wav', 'audio/wave', 'audio/x-pn-wav'];
    
    if (!in_array($mime_type, $valid_mime_types)) {
        $valid = false;
        $error = '只允许上传WAV格式的音频文件。';
        return ['valid' => $valid, 'error' => $error];
    }
    
    // 检查文件扩展名
    $ext = strtolower(pathinfo($file['name'], PATHINFO_EXTENSION));
    if ($ext !== 'wav') {
        $valid = false;
        $error = '只允许上传WAV格式的音频文件。';
        return ['valid' => $valid, 'error' => $error];
    }
    
    // 检查文件头部以确认是WAV格式
    $handle = fopen($file['tmp_name'], 'rb');
    if ($handle) {
        $header = fread($handle, 12);
        fclose($handle);
        
        if (substr($header, 0, 4) !== 'RIFF' || substr($header, 8, 4) !== 'WAVE') {
            $valid = false;
            $error = '无效的WAV文件格式。';
            return ['valid' => $valid, 'error' => $error];
        }
    } else {
        $valid = false;
        $error = '无法读取文件。';
        return ['valid' => $valid, 'error' => $error];
    }
    
    return ['valid' => $valid, 'error' => $error];
}

// 生成唯一文件名
function generate_unique_filename($original_filename) {
    $ext = pathinfo($original_filename, PATHINFO_EXTENSION);
    $base_name = pathinfo($original_filename, PATHINFO_FILENAME);
    
    // 清理文件名中的特殊字符
    $base_name = preg_replace('/[^a-z0-9_-]/i', '_', $base_name);
    
    // 添加时间戳和随机字符串确保唯一性
    $unique_name = $base_name . '_' . time() . '_' . substr(md5(uniqid(rand(), true)), 0, 8);
    
    return $unique_name . '.' . $ext;
} 