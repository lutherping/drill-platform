<?php
/**
 * 后台鉴权：验证会话，并再次核对数据库中的管理员身份。
 */
require_once __DIR__ . '/../includes/config.php';

if (empty($_SESSION['login_name'])) {
    header('Location: login.php');
    exit;
}

$conn = db();
$loginName = (string) $_SESSION['login_name'];
$escapedName = $conn->real_escape_string($loginName);

$result = $conn->query(
    "SELECT id, username, role, display_name, last_login
     FROM admins
     WHERE username = '$escapedName' AND role = 'admin'
     LIMIT 1"
);

if ($result === false || $result->num_rows !== 1) {
    $_SESSION = [];
    if (ini_get('session.use_cookies')) {
        $params = session_get_cookie_params();
        setcookie(session_name(), '', time() - 42000, $params['path'], $params['domain'], $params['secure'], $params['httponly']);
    }
    session_destroy();
    header('Location: login.php?expired=1');
    exit;
}

$admin = $result->fetch_assoc();
