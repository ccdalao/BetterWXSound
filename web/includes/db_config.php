<?php
// 数据库连接配置
$db_host = 'localhost'; // 数据库主机名
$db_username = 'wxwxdbdb';  // 数据库用户名
$db_password = 'RRWJKbG7DzpPFGBW';      // 数据库密码
$db_name = 'wxwxdbdb'; // 数据库名称

// 创建数据库连接
$mysqli = new mysqli($db_host, $db_username, $db_password, $db_name);

// 检查连接是否成功
if ($mysqli->connect_error) {
    die('数据库连接失败: ' . $mysqli->connect_error);
}

// 设置编码为UTF-8
$mysqli->set_charset("utf8mb4"); 