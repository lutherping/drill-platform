-- ============================================================
-- 云帆科技官网 + 后台管理系统 初始化数据
-- 注意：admins.password 为 32 位 MD5，故意使用弱口令以便 hashcat 爆破
-- ============================================================
USE corp_site;

SET NAMES utf8mb4;

DROP TABLE IF EXISTS admins;

CREATE TABLE admins (
    id           INT UNSIGNED NOT NULL AUTO_INCREMENT,
    username     VARCHAR(64)  NOT NULL,
    password     CHAR(32)     NOT NULL COMMENT 'MD5(password)',
    role         VARCHAR(32)  NOT NULL DEFAULT 'editor' COMMENT 'admin / editor',
    display_name VARCHAR(64)  DEFAULT NULL,
    last_login   DATETIME     DEFAULT NULL,
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_username (username)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci;

INSERT INTO admins (username, password, role, display_name, last_login)
VALUES ('admin', '0571749e2ac330a7455809c6b0e7af90', 'admin',  '系统管理员', '2026-11-20 09:12:44'),
       ('editor', '507bd2f59a3482b862eb61bd91e8d888', 'editor', '内容编辑',   '2026-11-19 17:40:03'),
       ('ops', 'f2378ec432b7c859b2130aee4ac4c7ef', 'editor', '运维专员',   '2026-11-21 08:05:27');

-- 站点公告 / 仪表盘数据（仅用于后台展示，增加真实感）
DROP TABLE IF EXISTS notices;

CREATE TABLE notices (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    title      VARCHAR(128) NOT NULL,
    content    VARCHAR(255) NOT NULL,
    created_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci;

INSERT INTO notices (title, content, created_at)
VALUES ('系统例行维护通知', '本周日 02:00 - 04:00 进行数据库例行维护，期间后台可能短暂不可用。', '2026-11-21 10:00:00'),
       ('安全基线升级完成', '全站已升级至最新安全基线，请各管理员及时更换弱口令。', '2026-11-18 15:30:00');

-- 后台最近登录记录（仅展示）
DROP TABLE IF EXISTS login_logs;

CREATE TABLE login_logs (
    id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
    username   VARCHAR(64)  NOT NULL,
    ip         VARCHAR(64)  NOT NULL,
    user_agent VARCHAR(255) DEFAULT NULL,
    login_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COLLATE = utf8mb4_unicode_ci;

INSERT INTO login_logs (username, ip, user_agent, login_at)
VALUES ('admin', '10.10.8.21', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', '2026-11-20 09:12:44'),
       ('editor', '10.10.8.35', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_2)', '2026-11-19 17:40:03'),
       ('ops', '10.10.8.42', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', '2026-11-21 08:05:27');
