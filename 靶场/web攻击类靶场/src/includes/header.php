<?php
$page = $page ?? '';
$title = $title ?? '云帆科技';
$navItems = [
    'home'     => ['index.php',    '首页'],
    'about'    => ['about.php',    '关于我们'],
    'services' => ['services.php', '产品与服务'],
    'news'     => ['news.php',     '新闻中心'],
    'contact'  => ['contact.php',  '联系我们'],
];
?>
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title><?= htmlspecialchars($title) ?></title>
    <meta name="description" content="云帆科技 —— 以技术驱动业务增长，为成长型企业提供云原生、数据平台、网络安全与智能运维服务。">
    <link rel="stylesheet" href="assets/css/style.css">
</head>
<body>
<header class="site-header">
    <div class="container header-inner">
        <a class="brand" href="index.php" aria-label="云帆科技首页">
            <span class="brand-mark">YF</span>
            <span class="brand-text">云帆科技<small>YUNFAN TECH</small></span>
        </a>

        <nav class="main-nav" id="mainNav">
            <?php foreach ($navItems as $key => [$href, $label]): ?>
                <a href="<?= $href ?>" class="<?= $page === $key ? 'active' : '' ?>"><?= $label ?></a>
            <?php endforeach; ?>
        </nav>

        <a class="header-cta" href="contact.php">预约咨询</a>

        <button class="nav-toggle" type="button" aria-label="展开导航" aria-controls="mainNav" aria-expanded="false">
            <span></span><span></span><span></span>
        </button>
    </div>
</header>
<main>
