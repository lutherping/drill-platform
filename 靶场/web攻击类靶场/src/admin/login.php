<?php
require_once __DIR__ . '/../includes/config.php';

if (!empty($_SESSION['login_name'])) {
    header('Location: dashboard.php');
    exit;
}

$error = '';
$username = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $username = (string) ($_POST['username'] ?? '');
    $password = (string) ($_POST['password'] ?? '');

    if ($username === '' || $password === '') {
        $error = '请输入管理员账号和密码。';
    } else {
        $conn = db();
        $passwordHash = md5($password);

        // ⚠️ 漏洞点：用户名未做任何过滤，直接拼接进 SQL 语句
        // SELECT ... WHERE username = '$username' AND password = '<md5>'
        $sql = "SELECT id, username, role FROM admins WHERE username = '$username' AND password = '$passwordHash'";
        $result = $conn->query($sql);

        if ($result === false) {
            // 靶场特性：将数据库错误回显到页面（便于报错注入演示）
            $error = '数据库错误：' . $conn->error;
        } elseif ($result->num_rows > 0) {
            session_regenerate_id(true);
            $_SESSION['login_name'] = $username;
            $_SESSION['login_at'] = time();
            header('Location: dashboard.php');
            exit;
        } else {
            $error = '用户名或密码错误，请重试。';
        }
    }
}
?>
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>管理后台登录 · 云帆科技</title>
    <meta name="robots" content="noindex,nofollow">
    <link rel="stylesheet" href="../assets/css/admin.css">
</head>
<body class="admin-login-body">
<div class="login-wrap">
    <div class="login-card">
        <div class="login-brand">
            <span class="brand-mark">YF</span>
            <div class="login-brand-text">
                <strong>云帆科技</strong>
                <span>管理后台 · ADMIN CONSOLE</span>
            </div>
        </div>

        <h1>管理员登录</h1>
        <p class="login-sub">请使用您的管理员账号登录系统</p>

        <?php if ($error !== ''): ?>
            <div class="alert alert-error">
                <span class="alert-title">系统提示</span>
                <span class="alert-text"><?= htmlspecialchars($error, ENT_QUOTES, 'UTF-8') ?></span>
            </div>
        <?php endif; ?>

        <?php if (isset($_GET['expired'])): ?>
            <div class="alert alert-warn">
                <span class="alert-title">会话已过期</span>
                <span class="alert-text">请重新登录后继续操作。</span>
            </div>
        <?php endif; ?>

        <form method="post" autocomplete="off">
            <label class="field">
                <span>管理员账号</span>
                <input type="text" name="username" placeholder="请输入账号" required>
            </label>
            <label class="field">
                <span>登录密码</span>
                <input type="password" name="password" placeholder="请输入密码" required>
            </label>
            <button class="login-btn" type="submit">登 录</button>
        </form>

        <div class="login-foot">
            <span>© 2026 云帆科技 · 仅限授权人员访问</span>
            <span>v2.3.1</span>
        </div>
    </div>
    <p class="login-note">本系统仅限公司内部授权人员使用，所有登录行为均会被记录。</p>
</div>
</body>
</html>
