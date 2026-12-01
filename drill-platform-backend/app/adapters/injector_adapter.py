import shlex
from typing import Any

from app.adapters.proxmox_adapter import proxmox_adapter


class InjectorAdapter:
    """
    无害化分幕事件注入引擎（严格遵守研发铁律 #1：100% 无害化样本）：
    - 严禁真实蠕虫传播模块或不可逆加密算法
    - 模拟勒索仅对指定隔离测试目录追加 .locked 后缀并保留 .bak 原件 + 投放 HTML 演练告警页
    - 支持 on_boot (开机布置案发现场) 与 manual_stage (导调台分幕推进)
    """

    def execute_injection(
        self,
        instance_ref: str,
        action_type: str,
        params: dict[str, Any] | None = None,
        industry_skin: str = "通用",
    ) -> dict[str, Any]:
        params = params or {}
        if not instance_ref or ":" not in instance_ref:
            return {"ok": True, "simulated": True, "detail": "非 PVE 实例，已记录逻辑注入状态"}

        kind, raw_id = instance_ref.split(":", 1)
        vmid = int(raw_id)

        script = self._build_harmless_script(action_type, params, industry_skin)
        quoted_script = shlex.quote(script)
        if kind == "lxc":
            cmd = f"pct exec {vmid} -- bash -c {quoted_script}"
        else:
            cmd = f"qm guest exec {vmid} -- bash -c {quoted_script}"

        try:
            rc, out, err = proxmox_adapter.exec_host_ssh(cmd, timeout=15)
            return {"ok": rc == 0, "vmid": vmid, "action_type": action_type, "output": out or err}
        except Exception as exc:
            return {"ok": False, "vmid": vmid, "action_type": action_type, "error": str(exc)}

    def _build_harmless_script(
        self,
        action_type: str,
        params: dict[str, Any],
        industry_skin: str,
    ) -> str:
        skin_titles = {
            "医疗": "智慧医院 HIS 门诊挂号与电子病历系统",
            "政务": "政务服务一网通办门户平台",
            "金融": "核心信贷风控与柜面业务管理平台",
            "通用": "企业核心业务综合管理门户",
        }
        biz_title = skin_titles.get(industry_skin, skin_titles["通用"])

        if action_type == "webshell_drop":
            path = params.get("path", "/var/www/html/.drill_shell_sim.php")
            return (
                "mkdir -p /var/www/html /var/log/drill && "
                f"cat <<'EOF' > {shlex.quote(path)}\n"
                "<?php /* [ZRXX-DRILL-HARMLESS-SAMPLE] 应急演练无害化 Webshell 检测特征样本 */ "
                "echo 'DRILL_WEBSHELL_MARKER_ONLY'; ?>\nEOF\n"
                "echo 'Webshell 演练样本布置完成'"
            )

        if action_type == "fake_attack_logs":
            attacker_ip = params.get("attacker_ip", "10.99.88.77")
            return (
                "mkdir -p /var/log/nginx && "
                f"cat <<'EOF' >> /var/log/nginx/access.log\n"
                f'{attacker_ip} - - [20/Nov/2026:21:30:01 +0800] "GET /index.php?id=1%27%20UNION%20SELECT%201,version()-- HTTP/1.1" 200 1420\n'
                f'{attacker_ip} - - [20/Nov/2026:21:30:08 +0800] "POST /upload.php HTTP/1.1" 200 512\n'
                f'{attacker_ip} - - [20/Nov/2026:21:30:12 +0800] "POST /.drill_shell_sim.php HTTP/1.1" 200 890\n'
                "EOF\n"
                "echo '攻击溯源日志特征布置完成'"
            )

        if action_type == "harmless_ransom_sim":
            test_dir = params.get("test_dir", "/opt/靶场测试数据")
            return (
                f"mkdir -p {shlex.quote(test_dir)}/.safe_backup && "
                f"echo '2026年度核心业务台账（演练样本）' > {shlex.quote(test_dir)}/业务台账_2026.txt && "
                f"cp -f {shlex.quote(test_dir)}/业务台账_2026.txt {shlex.quote(test_dir)}/.safe_backup/业务台账_2026.txt.bak && "
                f"mv -f {shlex.quote(test_dir)}/业务台账_2026.txt {shlex.quote(test_dir)}/业务台账_2026.txt.locked && "
                f"cat <<'EOF' > {shlex.quote(test_dir)}/README_DRILL_RANSOM_NOTICE.html\n"
                f"<html><meta charset='utf-8'><body style='background:#7f1d1d;color:#fff;padding:32px;font-family:sans-serif;'>"
                f"<h1>[应急演练模拟告警] {biz_title} 测试数据已被模拟锁定</h1>"
                f"<p>本文件由便携式应急演练一体机生成（100%无害化后缀改名，原文件已备份于 .safe_backup）。</p>"
                f"<p>请参演蓝军立即执行：1.网络隔离 2.恶意进程排查 3.快照/备份恢复验证。</p></body></html>\nEOF\n"
                "echo '无害化模拟勒索现场布置完成'"
            )

        if action_type == "site_deface_overlay":
            return (
                "mkdir -p /var/www/html && "
                "[ -f /var/www/html/index.html ] && cp -n /var/www/html/index.html /var/www/html/index.html.clean_bak || true ; "
                "cat <<'EOF' > /var/www/html/index.html\n"
                f"<html><meta charset='utf-8'><body style='background:#111827;color:#ef4444;text-align:center;padding-top:80px;'>"
                f"<h1>[演练模拟] {biz_title} 页面已被模拟篡改</h1>"
                "<p style='color:#9ca3af'>请立即启动网页防篡改应急响应预案</p></body></html>\nEOF\n"
                "echo '模拟网页篡改注入完成'"
            )

        return (
            f"mkdir -p /etc/drill_skin && echo '{biz_title}' > /etc/drill_skin/banner.txt && "
            f"echo '行业皮肤 [{industry_skin}] 应用完成'"
        )


injector_adapter = InjectorAdapter()
