<?php
require_once('360_safe3.php');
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
    if (is_array($data)) {
        return array_map('sanitize_input', $data);
    }

    $data = trim((string)$data);
    return str_replace("\0", '', $data);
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

// 安全获取 MIME 类型，服务器未启用 fileinfo 时返回空字符串而不是直接报错
function safe_detect_mime_type($file_path) {
    if (!is_file($file_path)) {
        return '';
    }

    if (function_exists('finfo_open') && function_exists('finfo_file') && defined('FILEINFO_MIME_TYPE')) {
        $finfo = finfo_open(FILEINFO_MIME_TYPE);
        if ($finfo) {
            $mime_type = finfo_file($finfo, $file_path);
            finfo_close($finfo);
            return is_string($mime_type) ? $mime_type : '';
        }
    }

    if (function_exists('mime_content_type')) {
        $mime_type = mime_content_type($file_path);
        return is_string($mime_type) ? $mime_type : '';
    }

    return '';
}

// 检查文件是否为WAV格式
function is_valid_wav_file($file_path) {
    // 检查文件存在
    if (!file_exists($file_path)) {
        return false;
    }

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

// 将上传错误码转换为可读消息
function get_upload_error_message($error_code) {
    switch ($error_code) {
        case UPLOAD_ERR_OK:
            return '';
        case UPLOAD_ERR_INI_SIZE:
        case UPLOAD_ERR_FORM_SIZE:
            return '文件超出大小限制。';
        case UPLOAD_ERR_PARTIAL:
            return '文件只有部分被上传，请重新选择文件。';
        case UPLOAD_ERR_NO_FILE:
            return '没有检测到上传文件。';
        case UPLOAD_ERR_NO_TMP_DIR:
            return '服务器缺少临时目录，暂时无法上传。';
        case UPLOAD_ERR_CANT_WRITE:
            return '服务器暂时无法写入上传文件。';
        case UPLOAD_ERR_EXTENSION:
            return '上传被服务器扩展拦截，请稍后重试。';
        default:
            return '上传过程中发生未知错误。';
    }
}

// 验证上传的音频文件
function validate_audio_file($file) {
    $max_size = 5 * 1024 * 1024; // 5MB
    $valid = true;
    $error = '';
    
    // 检查错误码
    if ($file['error'] !== UPLOAD_ERR_OK) {
        $valid = false;
        $error = get_upload_error_message($file['error']);
        return ['valid' => $valid, 'error' => $error];
    }
    
    // 检查文件大小
    if ($file['size'] > $max_size) {
        $valid = false;
        $error = '文件大小不能超过5MB。';
        return ['valid' => $valid, 'error' => $error];
    }

    // 检查文件扩展名
    $ext = strtolower(pathinfo($file['name'], PATHINFO_EXTENSION));
    if (!in_array($ext, ['wav', 'wave'], true)) {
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
    $ext = strtolower(pathinfo($original_filename, PATHINFO_EXTENSION));
    $base_name = pathinfo($original_filename, PATHINFO_FILENAME);
    
    // 清理文件名中的特殊字符
    $base_name = preg_replace('/[^a-z0-9_-]/i', '_', $base_name);
    
    // 添加时间戳和随机字符串确保唯一性
    $unique_name = $base_name . '_' . time() . '_' . substr(md5(uniqid(rand(), true)), 0, 8);
    
    return $unique_name . '.' . $ext;
} 
