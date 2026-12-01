<?php
require_once __DIR__ . '/auth.php';

$conn = db();
$h = static fn ($value): string => htmlspecialchars((string) $value, ENT_QUOTES, 'UTF-8');

$notices = [];
$noticeResult = $conn->query('SELECT title, content, created_at FROM notices ORDER BY created_at DESC LIMIT 5');
if ($noticeResult) {
    while ($row = $noticeResult->fetch_assoc()) {
        $notices[] = $row;
    }
}

$logs = [];
$logResult = $conn->query('SELECT username, ip, login_at FROM login_logs ORDER BY login_at DESC LIMIT 6');
if ($logResult) {
    while ($row = $logResult->fetch_assoc()) {
        $logs[] = $row;
    }
}

$displayName = $admin['display_name'] ?: $admin['username'];
$flag = range_flag();
?>
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>管理控制台 · 云帆科技</title>
    <meta name="robots" content="noindex,nofollow">
    <link rel="stylesheet" href="../assets/css/admin.css">
</head>
<body class="admin-body">
<div class="admin-shell">
    <aside class="sidebar">
        <a class="side-brand" href="dashboard.php">
            <span class="brand-mark">YF</span>
            <span class="side-brand-text">
                <strong>云帆科技</strong>
                <small>ADMIN CONSOLE</small>
            </span>
        </a>

        <div class="side-section">工作台</div>
        <nav class="side-nav">
            <a class="nav-item active" href="dashboard.php">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/></svg>
                控制台
            </a>
            <a class="nav-item" href="#">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5h16"/><path d="M4 12h16"/><path d="M4 18.5h10"/></svg>
                内容管理
            </a>
            <a class="nav-item" href="#">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="8" r="3.2"/><path d="M3.5 19c.6-3 2.9-4.6 5.5-4.6s4.9 1.6 5.5 4.6"/><path d="M16 5.5a3 3 0 0 1 0 5"/><path d="M17.5 19c-.2-1.1-.5-2-1-2.8 2.1.3 3.6 1.7 4 3.8"/></svg>
                会员管理
            </a>
            <a class="nav-item" href="#">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 5 6v5.5c0 4.2 2.9 7.4 7 8.5 4.1-1.1 7-4.3 7-8.5V6l-7-3Z"/><path d="m9.2 11.8 2 2 3.8-4"/></svg>
                安全审计
            </a>
            <a class="nav-item" href="#">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-2.9 1.2V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-2.9-1.2l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.7 1.7 0 0 0 3 15H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.7 1.7 0 0 0 10 4.1V4a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1.9 1.2l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1A1.7 1.7 0 0 0 20 11h.1a2 2 0 1 1 0 4H20a1.7 1.7 0 0 0-.6.1Z"/></svg>
                系统设置
            </a>
        </nav>

        <div class="side-foot">
            <span>当前版本 v2.3.1</span>
            <span>© 2026 云帆科技</span>
        </div>
    </aside>

    <div class="admin-main">
        <header class="admin-topbar">
            <div class="topbar-title">
                <h1>控制台</h1>
                <p>欢迎回来，<?= $h($displayName) ?>（<?= $h($admin['username']) ?>）</p>
            </div>
            <div class="topbar-actions">
                <span class="status-pill"><i></i> 系统运行正常</span>
                <a class="logout-btn" href="logout.php">退出登录</a>
            </div>
        </header>

        <div class="admin-content">
            <section class="stat-grid">
                <div class="stat-card">
                    <span class="stat-label">注册会员</span>
                    <b>12,846</b>
                    <span class="stat-trend up">+3.2% 较昨日</span>
                </div>
                <div class="stat-card">
                    <span class="stat-label">今日订单</span>
                    <b>3,207</b>
                    <span class="stat-trend up">+8.6% 较昨日</span>
                </div>
                <div class="stat-card">
                    <span class="stat-label">待处理工单</span>
                    <b>48</b>
                    <span class="stat-trend">平均响应 12 分钟</span>
                </div>
                <div class="stat-card">
                    <span class="stat-label">当前在线</span>
                    <b>1,192</b>
                    <span class="stat-trend">峰值 3,580</span>
                </div>
            </section>

            <section class="panel-grid">
                <div class="card">
                    <div class="card-head">
                        <h2>系统公告</h2>
                        <span class="card-sub">NOTICE</span>
                    </div>

                    <?php if ($notices): ?>
                        <ul class="notice-list">
                            <?php foreach ($notices as $notice): ?>
                                <li>
                                    <div class="notice-head">
                                        <span class="notice-title"><?= $h($notice['title']) ?></span>
                                        <time><?= $h(date('Y-m-d H:i', strtotime((string) $notice['created_at']))) ?></time>
                                    </div>
                                    <p><?= $h($notice['content']) ?></p>
                                </li>
                            <?php endforeach; ?>
                        </ul>
                    <?php else: ?>
                        <p class="empty-tip">暂无公告。</p>
                    <?php endif; ?>
                </div>

                <div class="card flag-card">
                    <span class="flag-badge">演练通关凭证</span>
                    <h2>目标已达成</h2>
                    <p class="flag-desc">你已通过 SQL 注入漏洞获取管理员权限并登录后台。</p>
                    <div class="flag-code"><?= $h($flag) ?></div>
                    <p class="flag-tip">请复制该凭证，提交至演练平台完成本关。</p>
                </div>
            </section>

            <section class="card card-table">
                <div class="card-head">
                    <h2>最近登录记录</h2>
                    <span class="card-sub">LOGIN LOGS</span>
                </div>
                <div class="table-wrap">
                    <table class="log-table">
                        <thead>
                        <tr>
                            <th>账号</th>
                            <th>来源 IP</th>
                            <th>登录时间</th>
                            <th>状态</th>
                        </tr>
                        </thead>
                        <tbody>
                        <?php foreach ($logs as $log): ?>
                            <tr>
                                <td><?= $h($log['username']) ?></td>
                                <td class="mono"><?= $h($log['ip']) ?></td>
                                <td class="mono"><?= $h(date('Y-m-d H:i:s', strtotime((string) $log['login_at']))) ?></td>
                                <td><span class="tag-success">成功</span></td>
                            </tr>
                        <?php endforeach; ?>
                        </tbody>
                    </table>
                </div>
                <p class="table-foot">当前账号最近登录：<?= $admin['last_login'] ? $h(date('Y-m-d H:i:s', strtotime((string) $admin['last_login']))) : '首次登录' ?></p>
            </section>
        </div>
    </div>
</div>
</body>
</html>
