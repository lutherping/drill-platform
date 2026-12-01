<?php
require_once __DIR__ . '/../includes/config.php';

header('Location: ' . (empty($_SESSION['login_name']) ? 'login.php' : 'dashboard.php'));
exit;
