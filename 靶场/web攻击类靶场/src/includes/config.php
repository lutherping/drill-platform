<?php
declare(strict_types=1);

if (session_status() === PHP_SESSION_NONE) {
    session_start();
}

date_default_timezone_set('Asia/Shanghai');

// 靶场环境：关闭 mysqli 异常模式，让 SQL 错误以「返回值 + error 文本」方式呈现，
// 便于演示报错注入（生产环境切勿这样写）。
mysqli_report(MYSQLI_REPORT_OFF);

/**
 * 获取数据库连接（单例）
 */
function db(): mysqli
{
    static $conn = null;
    if ($conn instanceof mysqli) {
        return $conn;
    }

    $host = getenv('DB_HOST') ?: 'db';
    $port = (int) (getenv('DB_PORT') ?: 3306);
    $name = getenv('DB_NAME') ?: 'corp_site';
    $user = getenv('DB_USER') ?: 'webapp';
    $pass = getenv('DB_PASS') ?: 'Web@pp_2026';

    $conn = @new mysqli($host, $user, $pass, $name, $port);
    if ($conn->connect_error) {
        http_response_code(503);
        exit('系统维护中，请稍后访问。');
    }
    $conn->set_charset('utf8mb4');

    return $conn;
}

/**
 * 演练通关凭证
 */
function range_flag(): string
{
    return getenv('RANGE_FLAG') ?: 'flag{sql_injection_admin_pwned_2026}';
}
