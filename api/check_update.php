<?php
// 包含必要的文件
require_once '../includes/db_config.php';
require_once '../includes/functions.php';

// 设置响应头为JSON
header('Content-Type: application/json');

// 获取客户端版本
$client_version = isset($_GET['version']) ? sanitize_input($_GET['version']) : '';

if (empty($client_version)) {
    echo json_encode([
        'success' => false,
        'message' => '未提供客户端版本'
    ]);
    exit;
}

// 从数据库获取最新的版本信息
$stmt = $mysqli->prepare("SELECT version, download_url, release_notes FROM app_version ORDER BY id DESC LIMIT 1");
$stmt->execute();
$result = $stmt->get_result();

if ($result->num_rows === 0) {
    echo json_encode([
        'success' => false,
        'message' => '无法获取版本信息'
    ]);
    exit;
}

$version_info = $result->fetch_assoc();
$stmt->close();

// 比较版本号
$latest_version = $version_info['version'];
$update_required = version_compare($client_version, $latest_version) < 0;

// 准备响应
$response = [
    'success' => true,
    'version' => [
        'client_version' => $client_version,
        'latest_version' => $latest_version,
        'update_required' => $update_required
    ]
];

// 如果需要更新，添加额外的信息
if ($update_required) {
    $response['version']['download_url'] = $version_info['download_url'];
    $response['version']['release_notes'] = $version_info['release_notes'];
}

echo json_encode($response);
?> 