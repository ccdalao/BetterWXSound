<?php
header('Content-Type: application/json');
require_once '../includes/db_config.php';
require_once '../includes/functions.php';

// Parameters for pagination and sorting (client can send these)
$sort_by = isset($_GET['sort']) && in_array($_GET['sort'], ['title', 'upload_date', 'download_count', 'like_count', 'combined_score']) ? $_GET['sort'] : 'upload_date';
$sort_order = isset($_GET['order']) && $_GET['order'] === 'asc' ? 'ASC' : 'DESC';
$page = isset($_GET['page']) ? max(1, intval($_GET['page'])) : 1;
$per_page = isset($_GET['limit']) ? max(1, min(100, intval($_GET['limit']))) : 20;
$offset = ($page - 1) * $per_page;
$sound_type = isset($_GET['sound_type']) ? $_GET['sound_type'] : 'notify';
$allowed_sound_types = ['notify', 'call_ring'];
if (!in_array($sound_type, $allowed_sound_types, true)) {
    $sound_type = 'notify';
}

// Ensure session is started for $_SESSION['client_likes'] to work if API is hit directly by client
if (session_status() == PHP_SESSION_NONE) {
    session_start();
}

// 检测Python客户端并获取其点赞状态
$is_python_client = (isset($_SERVER['HTTP_USER_AGENT']) && strpos($_SERVER['HTTP_USER_AGENT'], 'python') !== false) ||
                   isset($_POST['client_type']) && $_POST['client_type'] === 'python';

$python_liked_ringtones = [];
if ($is_python_client && isset($_POST['python_liked_ringtones'])) {
    // 解析Python客户端发送的点赞铃声ID列表
    if (is_string($_POST['python_liked_ringtones'])) {
        // 如果是JSON字符串，解析它
        $decoded = json_decode($_POST['python_liked_ringtones'], true);
        if (is_array($decoded)) {
            $python_liked_ringtones = array_map('intval', $decoded);
        }
    } elseif (is_array($_POST['python_liked_ringtones'])) {
        // 如果直接是数组
        $python_liked_ringtones = array_map('intval', $_POST['python_liked_ringtones']);
    }
}
 
// Get ringtones with like_count from the ringtones table directly
$sql = "SELECT r.id, r.title, r.sound_type, r.description, r.filename, r.filepath, r.upload_date, r.download_count, r.like_count,
               u.username as uploader
        FROM ringtones r
        JOIN users u ON r.user_id = u.id
        WHERE r.approved = 1 AND r.sound_type = ?";

// Append ORDER BY clause
$sql .= " ORDER BY ";
if ($sort_by === 'like_count') {
    $sql .= "r.like_count $sort_order, r.upload_date DESC"; 
} elseif ($sort_by === 'download_count') {
    $sql .= "r.download_count $sort_order, r.upload_date DESC";
} elseif ($sort_by === 'title') {
    $sql .= "r.title $sort_order, r.upload_date DESC";
} elseif ($sort_by === 'combined_score') {
    // Weights are 1:1, so effectively download_count + like_count
    $sql .= "(r.download_count + r.like_count) $sort_order, r.upload_date DESC";
} else { // Default to upload_date
    $sql .= "r.upload_date $sort_order";
}

$sql .= " LIMIT ? OFFSET ?";

$ringtones = [];
$error = null;

if ($stmt = $mysqli->prepare($sql)) {
    $stmt->bind_param("sii", $sound_type, $per_page, $offset);
    if ($stmt->execute()) {
        $result = $stmt->get_result();
        while ($row = $result->fetch_assoc()) {
            // Construct full URL for filepath for client consumption
            $row['full_filepath'] = get_base_url() . '/api/download_ringtone.php?ringtone_id=' . $row['id'];
            
            // Ensure description is not null for JSON
            $row['description'] = $row['description'] ?? '';
            
            // Ensure like_count is integer
            $row['like_count'] = (int)$row['like_count'];

            // Add simulated client like status to the response for each ringtone
            $row['client_liked_simulated'] = false; // default, indicates if client has a *simulated* like for this
            
            if ($is_python_client) {
                // 处理Python客户端的点赞状态
                if (in_array($row['id'], $python_liked_ringtones)) {
                    $row['client_liked_simulated'] = true;
                    // 为Python客户端调整点赞数显示
                    $row['like_count'] = $row['like_count'] + 1;
                }
            } else {
                // 处理Web客户端的session点赞状态
                if (isset($_SESSION['client_likes']) && isset($_SESSION['client_likes'][$row['id']]) && $_SESSION['client_likes'][$row['id']]) {
                    $row['client_liked_simulated'] = true;
                    // Adjust like_count for client display if client has simulated a like for this ringtone
                    $row['like_count'] = $row['like_count'] + 1; 
                }
            }
            $ringtones[] = $row;
        }
        $stmt->close();
    } else {
        $error = "API Error: Execute failed: " . $stmt->error;
    }
} else {
    $error = "API Error: Prepare failed: " . $mysqli->error;
}

// Get total count for pagination info (optional for client, but good for them to know)
$total_count = 0;
if (!$error) {
    $count_sql_total = "SELECT COUNT(*) as total FROM ringtones WHERE approved = 1 AND sound_type = ?";
    if ($count_stmt_total = $mysqli->prepare($count_sql_total)) {
        $count_stmt_total->bind_param("s", $sound_type);
        if ($count_stmt_total->execute()) {
            $count_result_total = $count_stmt_total->get_result();
            $total_count = (int)$count_result_total->fetch_assoc()['total'];
        }
        $count_stmt_total->close();
    }
}

$mysqli->close();

if ($error) {
    http_response_code(500);
    echo json_encode(['error' => $error, 'ringtones' => []]);
} else {
    echo json_encode([
        'ringtones' => $ringtones,
        'total_ringtones' => $total_count,
        'page' => $page,
        'limit' => $per_page,
        'total_pages' => ceil($total_count / $per_page),
        'sound_type' => $sound_type
    ]);
}
?> 
