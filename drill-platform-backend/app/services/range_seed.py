import zipfile
from pathlib import Path
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.range_models import RangeCategoryMeta, RangeScenario, RangeWafConfig
from app.services.doc_engine import doc_engine

settings = get_settings()

DEFAULT_CATEGORIES = [
    {
        "key": "vulfocus",
        "name": "Web漏洞攻击场景",
        "en_tag": "VULFOCUS · WEB EXPLOIT",
        "subtitle": "SQL注入、RCE远程代码执行、任意文件上传、反序列化等漏洞验证与防护演练",
        "cover_url": "/covers/web_vuln.jpg",
        "default_vmid": 101,
        "sort_order": 1,
    },
    {
        "key": "virus_malware",
        "name": "病毒与恶意软件场景",
        "en_tag": "VIRUS · WORM · TROJAN",
        "subtitle": "一机多快照切换：勒索病毒加密、挖矿木马高负载、远控木马驻留、内网蠕虫扩散（输出 Windows RDP 展示与处置）",
        "cover_url": "/covers/ransomware.jpg",
        "default_vmid": 104,
        "sort_order": 2,
    },
    {
        "key": "data_breach",
        "name": "数据泄露场景",
        "en_tag": "DATA BREACH · EXFILTRATION",
        "subtitle": "核心数据库脱库、敏感凭据窃取、未授权接口批量导出与违规外传溯源演练",
        "cover_url": "/covers/data_breach.jpg",
        "default_vmid": 105,
        "sort_order": 3,
    },
    {
        "key": "web_deface",
        "name": "网页篡改场景",
        "en_tag": "WEB DEFACEMENT · RECOVERY",
        "subtitle": "门户首页篡改、恶意暗链与跳转植入（支持上传展示页面一键改名切换，同时提供 SSH 登录应急处置）",
        "cover_url": "/covers/web_deface.jpg",
        "default_vmid": 103,
        "sort_order": 4,
    },
    {
        "key": "phishing",
        "name": "邮件钓鱼场景",
        "en_tag": "PHISHING · SOCIAL ENG",
        "subtitle": "钓鱼邮件投递、高仿真登录页凭据窃取、恶意宏附件触发与应急封堵演练",
        "cover_url": "/covers/phishing.jpg",
        "default_vmid": 106,
        "sort_order": 5,
    },
    {
        "key": "combo_lateral",
        "name": "综合攻击场景",
        "en_tag": "MULTI-STAGE · LATERAL MOVE",
        "subtitle": "多靶机协同编组：边界双网卡跳板机（对外演练口 + 仅主机内网口 vmbr10）配合内网靶机开展多阶段横向移动演练",
        "cover_url": "/covers/lateral_group.jpg",
        "default_vmid": 101,
        "sort_order": 6,
    },
]


def seed_range_scenarios(db: Session) -> None:
    base_assets = Path(settings.STORAGE_DIR) / "scenario_assets"
    base_assets.mkdir(parents=True, exist_ok=True)
    doc_engine.ensure_default_templates()
    default_plan = str(doc_engine.tpl_dir / "standard_drill_plan_template.docx")

    # 1. 初始化或同步 6 大标准场景类别
    existing_cats = {c.key: c for c in db.query(RangeCategoryMeta).all()}
    for item in DEFAULT_CATEGORIES:
        if item["key"] not in existing_cats:
            db.add(RangeCategoryMeta(**item))
    db.commit()

    # 2. 初始化内置 WAF 配置（默认关联 VM 102）
    waf = db.query(RangeWafConfig).first()
    if not waf:
        db.add(
            RangeWafConfig(
                name="内置 Web 应用防火墙 (WAF) 虚拟机",
                engine="pve_qemu",
                pve_vmid=102,
                bridge="vmbr2",
                net_mode="dhcp",
                mgmt_port=9443,
                mgmt_proto="https",
                admin_username="admin",
                admin_password="",
                notes="关联 PVE 中的 VM 102。当客户现场缺少安全监测设备时，一键启动内置 WAF 接入演练网络提供告警审计与实时拦截演示。",
                is_configured=True,
            )
        )
        db.commit()
    else:
        changed_waf = False
        if not waf.pve_vmid:
            waf.pve_vmid = 102
            waf.is_configured = True
            changed_waf = True
        if "雷池" in (waf.name or "") or "SafeLine" in (waf.name or ""):
            waf.name = "内置 Web 应用防火墙 (WAF) 虚拟机"
            changed_waf = True
        if "雷池" in (waf.notes or ""):
            waf.notes = (waf.notes or "").replace("雷池虚拟机", "内置 WAF 虚拟机").replace("雷池", "WAF")
            changed_waf = True
        if changed_waf:
            db.commit()

    # 3. 如果库里仍是旧版单层演示数据（含旧编码 WEB-DOCKER-01），自动升级替换为贴合 101~106 靶机与多快照模型的样板数据
    old_marker = db.query(RangeScenario).filter(RangeScenario.code == "WEB-DOCKER-01").first()
    if old_marker:
        db.query(RangeScenario).delete()
        db.commit()

    intro_defaults = {
        "VUL-SQLI-01": "本场景模拟某单位对外门户与业务查询系统因参数未做严格预编译过滤，存在高危 SQL 注入漏洞。攻击者通过构造恶意联合查询与报错注入载荷，非法获取后台管理员凭据并突破管理后台；演练重点考察安全监测告警发现、Web 访问日志研判、攻击源封禁以及应用层代码加固能力。",
        "VUL-RCE-02": "本场景模拟「政企协同办公 OA · 工单附件与运维诊断中心」同时存在任意文件上传与运维命令拼接执行（RCE）缺陷。攻击者可上传脚本附件或利用网络连通性 Ping 诊断接口拼接系统指令获取容器控制权；应急人员需通过 SSH 登录排查 `/opt/drill-ranges/scenario1-2/logs/oa_audit.log`、清理异常附件并修复白名单校验。",
        "VUL-SSRF-03": "本场景模拟「智慧供应链远程电子回执预览系统」在服务端拉取外部 URL 时未对目标地址做内网网段黑名单过滤，导致存在服务端请求伪造（SSRF）漏洞。攻击者可借此探测主机内部仅回环监听（`127.0.0.1:8088`）的结算配置中心敏感接口；演练考察内网异常探测研判与服务端 URL 协议/网段白名单加固。",
        "VUL-XSS-04": "本场景模拟「在线客服工单反馈与值班审核系统」在管理员审核后台直接渲染未转义的工单内容（存储型 XSS），且管理员会话 Cookie 未开启 `HttpOnly` 保护。攻击者提交恶意脚本工单即可在值班人员查阅时窃取后台会话；演练重点考察恶意工单清理、HTML 实体转义修复及安全 Cookie 属性加固。",
        "VUL-IDOR-05": "本场景模拟「企业人事薪酬单自助查询系统」API 接口（`/api/v1/payslip?emp_id=`）缺失对象级归属鉴权导致水平越权（IDOR），普通员工篡改工号即可遍历高管薪酬敏感数据，同时遗留未鉴权调试导出接口（`/api/v1/debug/export-roster`）；演练聚焦 API 审计日志溯源与会话身份强绑定修复。",
        "MAL-RANSOM-01": "本场景模拟办公或业务 Windows 服务器遭受勒索病毒入侵感染的真实突发事件：核心业务文档被高强度加密篡改后缀，桌面弹出勒索赎金提示信。演练旨在检验现场应急团队接警后的第一时间物理/逻辑断网隔离、样本提取留存、加密范围评估及依托备份还原业务的标准化应急响应能力。",
        "MAL-MINER-02": "本场景模拟服务器因弱口令或未修复漏洞被植入隐蔽挖矿木马：系统 CPU 长期处于 90% 以上满载导致业务严重卡顿，同时存在隐蔽计划任务、守护进程与境外矿池加密外联。现场人员需通过 RDP 登录服务器定位异常高占用进程、清除持久化自启动项并阻断矿池通信。",
        "MAL-TROJAN-03": "本场景模拟终端主机被植入免杀远控木马（RAT），木马通过注册表服务项实现开机自启，并定时向外部控制端发起反向心跳连接窃取主机信息。演练重点考察网络连接状态排查（netstat/TCPView）、恶意注册表启动项清理与主机安全加固。",
        "MAL-WORM-04": "本场景模拟内网主机感染具备自主扫描扩散能力的网络蠕虫，受控主机持续向局域网高频探测 445/135/3389 等高危服务端口并尝试横向复制传播。演练检验现场人员快速封堵高危端口、切断横向扩散路径与系统补丁加固处置流程。",
        "DATA-LEAK-01": "本场景模拟核心业务系统因未授权访问接口缺陷或内部高权限账号泄露，导致客户敏感身份与业务数据被批量拉取打包并违规外传。演练涵盖异常大流量外传识别、数据库与 Web 访问审计日志溯源、泄露路径封堵及合规通报流程。",
        "DEFACE-PORTAL-01": "本场景模拟政务或企事业单位官方门户网站遭受黑客入侵，首页被恶意篡改为黑页标语或被植入暗链跳转，造成不良社会舆情影响。演练现场可直观展示正常门户页面与被篡改页面的实时对比，应急人员需立即通过 SSH 登录服务器完成页面下线止损、篡改文件取证与正常基线页面恢复。",
        "PHISH-MAIL-01": "本场景模拟针对单位内部员工的定向鱼叉式钓鱼邮件攻击：攻击者伪造内部通知邮件诱导点击高仿真认证页面或运行恶意宏附件。演练覆盖钓鱼邮件样本研判、邮件网关拦截规则下发、受骗终端排查及全员安全意识复盘。",
        "COMBO-LATERAL-01": "本场景模拟真实红队多阶段纵深渗透全过程：攻击者首先从外部网络利用 Web 漏洞攻陷具有双网卡的边界跳板服务器（对外连接客户网络，对内连接仅主机隔离内网 vmbr10），随后以边界机为跳板建立内网代理隧道，对仅处于内部隔离网段的单网卡核心服务器发起二阶段横向移动突破。全面检验跨网段纵深防御、东西向流量监测与多节点协同隔离处置能力。",
    }

    cover_upgrades = {
        "VUL-SQLI-01": ("/covers/web_vuln.jpg", "/covers/sqli_db.jpg"),
        "VUL-RCE-02": ("/covers/web_vuln.jpg", "/covers/rce_upload.jpg"),
        "VUL-SSRF-03": ("", "/covers/web_vuln.jpg"),
        "VUL-XSS-04": ("", "/covers/portal_guard.jpg"),
        "VUL-IDOR-05": ("", "/covers/api_leak.jpg"),
        "MAL-MINER-02": ("/covers/ransomware.jpg", "/covers/crypto_miner.jpg"),
        "MAL-TROJAN-03": ("/covers/ransomware.jpg", "/covers/trojan_rat.jpg"),
        "MAL-WORM-04": ("/covers/ransomware.jpg", "/covers/network_worm.jpg"),
        "DATA-LEAK-01": ("/covers/data_breach.jpg", "/covers/api_leak.jpg"),
        "DEFACE-PORTAL-01": ("/covers/web_deface.jpg", "/covers/portal_guard.jpg"),
        "PHISH-MAIL-01": ("/covers/phishing.jpg", "/covers/spear_phish.jpg"),
        "COMBO-LATERAL-01": ("/covers/lateral_group.jpg", "/covers/tunnel_pivot.jpg"),
    }

    # 准备 4 类标准可下载样板文件（配套资料 manual / 演练脚本 script / 演练方案 plan / 工具包 toolkit）
    manual_md = base_assets / "drill_operation_manual.md"
    manual_md.write_text(
        "# 现场应急演练操作与处置配套资料\n\n"
        "1. **环境启动**：在平台选择对应场景快照并选择演练网口（第2口静态IP 或 第3口动态DHCP）一键开机。\n"
        "2. **现象展示**：通过平台输出的 Web 地址或 RDP 远程桌面展示攻击触发后的真实业务/主机现象。\n"
        "3. **应急处置**：现场工程师在客户单位网络内，通过平台提供的 SSH / RDP 地址登录靶机完成排查、止损与恢复。\n",
        encoding="utf-8",
    )

    sample_script = base_assets / "drill_verify_script.py"
    sample_script.write_text(
        "#!/usr/bin/env python3\n"
        "# 演练场景连通性与模拟请求触发脚本\n"
        "import sys, urllib.request\n"
        "target = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1'\n"
        "print('[*] Checking target service:', target)\n"
        "try:\n"
        "    r = urllib.request.urlopen(target, timeout=5)\n"
        "    print('[+] HTTP Status:', r.status)\n"
        "except Exception as exc:\n"
        "    print('[-] Notice:', exc)\n",
        encoding="utf-8",
    )

    sample_toolkit = base_assets / "emergency_response_toolkit.zip"
    if not sample_toolkit.exists():
        with zipfile.ZipFile(sample_toolkit, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "README_工具包说明.txt",
                "本压缩包用于存放该场景配套的现场利用演示程序、日志排查脚本或应急处置工具（可在平台直接上传替换为实际工具包）。\n",
            )

    normal_html = base_assets / "portal_normal_index.html"
    normal_html.write_text(
        "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>官方网站正常首页</title></head>"
        "<body style='margin:0;font-family:Microsoft YaHei,sans-serif;background:#f1f5f9;color:#0f172a'>"
        "<div style='background:#1e3a8a;color:#fff;padding:24px 48px'><h1>单位综合门户网站（正常基线页面）</h1></div>"
        "<div style='max-width:960px;margin:32px auto;background:#fff;padding:32px;border-radius:10px'>"
        "<h3>通知公告与业务动态</h3><p>当前门户页面处于正常对外服务状态。</p></div></body></html>",
        encoding="utf-8",
    )

    tampered_html = base_assets / "portal_tampered_index.html"
    tampered_html.write_text(
        "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'><title>页面异常告警</title></head>"
        "<body style='margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:#090d16;color:#f8fafc;font-family:Microsoft YaHei,sans-serif'>"
        "<div style='border:2px solid #ef4444;padding:48px 64px;border-radius:12px;text-align:center;background:rgba(127,29,29,.25)'>"
        "<h1 style='color:#ef4444'>⚠️ 门户首页已被篡改（应急演练演示） ⚠️</h1>"
        "<p>请现场处置人员立即通过 SSH 登录 Web 服务器排查被篡改页面并恢复正常基线。</p></div></body></html>",
        encoding="utf-8",
    )

    def common_assets(plan_title: str) -> dict:
        return {
            "manual_filename": f"{plan_title}_配套资料说明.md",
            "manual_path": str(manual_md),
            "script_filename": "drill_verify_script.py",
            "script_path": str(sample_script),
            "plan_filename": f"{plan_title}_实施方案.docx",
            "plan_path": default_plan,
            "toolkit_filename": f"{plan_title}_配套工具包.zip",
            "toolkit_path": str(sample_toolkit),
        }

    def web_node(snap: str, web_label: str, port: int = 80, path: str = "/") -> list[dict]:
        return [
            {
                "node_key": "web-attack-vm",
                "node_name": "Web靶机 (Web-Attack)",
                "engine": "pve_qemu",
                "pve_vmid": 101,
                "snapshot_name": snap,
                "nics": [{"iface": "net2", "role": "customer_ext", "bridge": "vmbr2", "label": "演练接入网口"}],
                "access_methods": [
                    {"type": "web", "proto": "http", "port": port, "path": path, "label": web_label},
                    {"type": "ssh", "port": 22, "username": "root", "password": "drill@123", "label": "靶机 SSH 远程处置连接"},
                ],
            }
        ]

    extra_web_scenarios = [
        RangeScenario(
            code="VUL-UPLOAD-02",
            title="企业 CMS 门户后台发现与文件上传场景 (WordPress)",
            category="vulfocus",
            cover_url="/covers/rce_upload.jpg",
            summary="基于完整 WordPress 中文企业内容管理系统构建，支持开展端口与指纹识别、目录扫描发现管理后台、接口用户名枚举、后台认证及主题/插件模块文件上传全流程演练。",
            scenario_intro="本场景部署完整的「华诚数科集团 · 企业门户」WordPress 内容管理系统（80端口）。前台呈现标准企业资讯站点，参演人员需依次执行指纹识别、目录与 REST 接口信息收集、后台认证以及管理后台模块上传验证，并由蓝队通过 SSH 开展日志溯源与上传目录加固。",
            attack_guide="1. 信息收集：扫描识别端口与 CMS 指纹，结合目录扫描及 `/wp-json/wp/v2/users` 接口定位后台入口与管理员用户名。\n2. 后台验证：登录 `/wp-admin/` 后测试插件/主题归档包上传流程。\n3. 应急处置：SSH 登录靶机排查 `wp-cms` 容器日志与 `/var/www/html/wp-content/` 目录权限。",
            tags=["CMS完整业务系统", "信息收集+后台上传", "scenario1-2", "VM-101"],
            nodes_config=web_node("scenario1-2", "企业 CMS 门户首页 (:80)", 80, "/"),
            **common_assets("企业CMS后台文件上传演练"),
        ),
        RangeScenario(
            code="VUL-THINKPHP-03",
            title="ThinkPHP 5 业务框架远程代码执行场景 (CVE-2018-20062)",
            category="vulfocus",
            cover_url="/covers/web_vuln.jpg",
            summary="采用官方 Vulhub ThinkPHP 5.0.23 靶标镜像（8080端口），支持开展非标端口探测、框架版本指纹识别、CVE 漏洞扫描发现与应急修复全流程演练。",
            scenario_intro="本场景基于官方 `vulhub/thinkphp:5.0.23` 构建企业 Web 开发框架运行环境（监听 8080 端口）。参演人员需先通过全端口扫描定位 8080 服务，结合响应特征识别框架版本并通过漏扫检出 CVE-2018-20062 风险，再由防守方开展日志排查与路由补丁修复。",
            attack_guide="1. 侦察扫描：使用 Nmap 发现 `:8080` 服务，结合指纹与漏洞扫描器识别 ThinkPHP 5.0.23 历史漏洞。\n2. 应急处置：SSH 连接靶机检查 `vulhub-thinkphp` 容器访问日志并加固路由过滤规则。",
            tags=["Vulhub官方镜像", "CVE-2018-20062", "ThinkPHP5", "scenario1-3"],
            nodes_config=web_node("scenario1-3", "ThinkPHP 业务服务 (:8080)", 8080, "/"),
            **common_assets("ThinkPHP框架漏洞演练"),
        ),
        RangeScenario(
            code="VUL-SHIRO-04",
            title="Apache Shiro 认证组件反序列化场景 (CVE-2016-4437)",
            category="vulfocus",
            cover_url="/covers/portal_guard.jpg",
            summary="采用官方 Vulhub Apache Shiro 1.2.4 靶标镜像（8080端口），还原企业级 Java 身份认证门户 RememberMe 硬编码密钥反序列化检测与加固演练。",
            scenario_intro="本场景基于官方 `vulhub/shiro:1.2.4` 部署企业 Java Web 认证登录系统（监听 8080 端口）。参演人员通过抓包分析登录响应头中的 `rememberMe=deleteMe` 识别组件指纹，核验 CVE-2016-4437 风险，并由应急人员完成密钥更换加固。",
            attack_guide="1. 指纹发现：访问 `:8080/login` 抓包识别 Apache Shiro 组件特征。\n2. 扫描验证：使用专项检测工具核验 CVE-2016-4437 配置风险。\n3. 应急处置：SSH 登录服务器排查 `vulhub-shiro` 容器日志并更新密钥配置。",
            tags=["Vulhub官方镜像", "CVE-2016-4437", "Java反序列化", "scenario1-4"],
            nodes_config=web_node("scenario1-4", "Shiro 企业认证门户 (:8080)", 8080, "/login"),
            **common_assets("Shiro反序列化应急演练"),
        ),
        RangeScenario(
            code="VUL-GRAFANA-05",
            title="Grafana 监控平台未授权目录遍历场景 (CVE-2021-43798)",
            category="vulfocus",
            cover_url="/covers/api_leak.jpg",
            summary="采用官方 Vulhub Grafana 8.2.6 企业可视化监控平台镜像（3000端口），支持开展资产测绘、组件版本识别、CVE-2021-43798 扫描验证与应急加固演练。",
            scenario_intro="本场景基于官方 `vulhub/grafana:8.2.6` 运行企业运维指标监控面板（监听 3000 端口）。参演人员在资产测绘阶段定位 3000 端口监控系统并识别版本号 v8.2.6，通过漏洞扫描检出 CVE-2021-43798 路径读取风险，演练配置文件保护与版本升级。",
            attack_guide="1. 资产测绘：端口扫描发现 `:3000` Grafana 监控面板并识别 `v8.2.6` 版本。\n2. 扫描验证：通过漏扫工具验证 CVE-2021-43798 静态路径遍历风险。\n3. 应急处置：SSH 登录靶机审计 `vulhub-grafana` 访问日志并升级加固。",
            tags=["Vulhub官方镜像", "CVE-2021-43798", "任意文件读取", "scenario1-5"],
            nodes_config=web_node("scenario1-5", "Grafana 监控控制台 (:3000)", 3000, "/login"),
            **common_assets("Grafana目录遍历应急演练"),
        ),
    ]

    if db.query(RangeScenario).count() > 0:
        changed = False
        for legacy_code in ("VUL-RCE-02", "VUL-SSRF-03", "VUL-XSS-04", "VUL-IDOR-05"):
            old_r = db.query(RangeScenario).filter(RangeScenario.code == legacy_code).first()
            if old_r:
                db.delete(old_r)
                changed = True
        if changed:
            db.flush()

        existing_by_code = {r.code: r for r in db.query(RangeScenario).all()}
        for extra in extra_web_scenarios:
            if extra.code not in existing_by_code:
                db.add(extra)
                changed = True

        for row in db.query(RangeScenario).all():
            if not getattr(row, "scenario_intro", ""):
                row.scenario_intro = intro_defaults.get(
                    row.code,
                    f"本场景围绕「{row.title}」构建高仿真靶标环境，供现场演练人员开展信息收集、检测验证、日志取证溯源与应急恢复处置。",
                )
                changed = True
        if changed:
            db.commit()
        return

    presets = [
        # 1. Web漏洞攻击场景 (VM 101 Web-Attack)
        RangeScenario(
            code="VUL-SQLI-01",
            title="SQL 注入与后台突破漏洞场景",
            category="vulfocus",
            cover_url="/covers/sqli_db.jpg",
            summary="基于 VM 101 快照 scenario1-1 拉起 SQL 注入漏洞靶标，提供对外漏洞 Web 访问地址及后台 SSH 处置连接。",
            attack_guide="1. 选择演练网口（第2口静态IP 或 第3口动态DHCP）启动快照 `scenario1-1`。\n2. 使用配套演练脚本或工具包对输出的 Web 地址进行漏洞验证。\n3. 应急演练环节可通过 SSH 地址登录靶机排查日志与修复配置。",
            tags=["SQL注入", "scenario1-1", "VM-101"],
            nodes_config=web_node("scenario1-1", "漏洞靶标 Web 地址"),
            **common_assets("Web漏洞SQL注入演练"),
        ),
        *extra_web_scenarios,
        # 2. 病毒与恶意软件场景 (VM 104 Virus-Worm-Trojan -> 4个不同快照：勒索/挖矿/木马/蠕虫！)
        RangeScenario(
            code="MAL-RANSOM-01",
            title="勒索病毒感染与桌面加密应急演练",
            category="virus_malware",
            cover_url="/covers/ransomware.jpg",
            summary="切换 VM 104 (Virus-Worm-Trojan) 至第1快照【勒索病毒】，启动后直接提供 Windows RDP 远程桌面连接进行现场展示与断网处置。",
            attack_guide="1. 点击启动将自动切换 VM 104 至 `snap_ransomware` 快照并开机。\n2. 点击右侧【下载 .rdp 连接文件】或使用 `mstsc` 直连 Windows 桌面展示勒索弹窗与加密现象，由现场工程师远程登录完成隔离处置。",
            tags=["第1快照·勒索病毒", "Windows RDP展示", "VM-104"],
            nodes_config=[
                {
                    "node_key": "virus-win",
                    "node_name": "病毒演练靶机 (Virus-Worm-Trojan)",
                    "engine": "pve_qemu",
                    "pve_vmid": 104,
                    "snapshot_name": "snap_ransomware",
                    "nics": [{"iface": "net0", "role": "customer_ext", "bridge": "vmbr2", "label": "演练接入网口"}],
                    "access_methods": [
                        {"type": "rdp", "port": 3389, "username": "Administrator", "password": "drill@123", "label": "Windows RDP 远程桌面展示与处置"}
                    ],
                }
            ],
            **common_assets("勒索病毒应急演练"),
        ),
        RangeScenario(
            code="MAL-MINER-02",
            title="挖矿病毒异常高负载排查演练",
            category="virus_malware",
            cover_url="/covers/ransomware.jpg",
            summary="切换 VM 104 至第2快照【挖矿病毒】，通过 RDP 登录展示 CPU 异常飙升、计划任务驻留与矿池外联排查。",
            attack_guide="启动后自动加载 `snap_miner` 挖矿病毒快照，使用输出的 RDP 地址远程登录 Windows 靶机进行进程与计划任务清除处置。",
            tags=["第2快照·挖矿病毒", "CPU异常排查", "VM-104"],
            nodes_config=[
                {
                    "node_key": "virus-win",
                    "node_name": "病毒演练靶机 (Virus-Worm-Trojan)",
                    "engine": "pve_qemu",
                    "pve_vmid": 104,
                    "snapshot_name": "snap_miner",
                    "nics": [{"iface": "net0", "role": "customer_ext", "bridge": "vmbr2", "label": "演练接入网口"}],
                    "access_methods": [
                        {"type": "rdp", "port": 3389, "username": "Administrator", "password": "drill@123", "label": "Windows RDP 远程桌面展示与处置"}
                    ],
                }
            ],
            **common_assets("挖矿木马应急演练"),
        ),
        RangeScenario(
            code="MAL-TROJAN-03",
            title="远控木马后门驻留与外联查杀演练",
            category="virus_malware",
            cover_url="/covers/ransomware.jpg",
            summary="切换 VM 104 至第3快照【远控木马】，模拟隐蔽自启动木马外联控制端，供现场工程师 RDP 连接取证查杀。",
            attack_guide="启动后自动加载 `snap_trojan` 木马快照，使用配套工具包中的排查工具通过 RDP 远程桌面分析网络连接与注册表启动项。",
            tags=["第3快照·远控木马", "外联取证", "VM-104"],
            nodes_config=[
                {
                    "node_key": "virus-win",
                    "node_name": "病毒演练靶机 (Virus-Worm-Trojan)",
                    "engine": "pve_qemu",
                    "pve_vmid": 104,
                    "snapshot_name": "snap_trojan",
                    "nics": [{"iface": "net0", "role": "customer_ext", "bridge": "vmbr2", "label": "演练接入网口"}],
                    "access_methods": [
                        {"type": "rdp", "port": 3389, "username": "Administrator", "password": "drill@123", "label": "Windows RDP 远程桌面展示与处置"}
                    ],
                }
            ],
            **common_assets("远控木马应急演练"),
        ),
        RangeScenario(
            code="MAL-WORM-04",
            title="内网蠕虫病毒传播抑制应急演练",
            category="virus_malware",
            cover_url="/covers/ransomware.jpg",
            summary="切换 VM 104 至第4快照【蠕虫病毒】，模拟内网端口扫描与横向复制传播现象，演练主机隔离与补丁加固。",
            attack_guide="启动后自动加载 `snap_worm` 蠕虫快照，通过 RDP 连接靶机封堵高危端口并清除蠕虫服务。",
            tags=["第4快照·内网蠕虫", "端口封堵", "VM-104"],
            nodes_config=[
                {
                    "node_key": "virus-win",
                    "node_name": "病毒演练靶机 (Virus-Worm-Trojan)",
                    "engine": "pve_qemu",
                    "pve_vmid": 104,
                    "snapshot_name": "snap_worm",
                    "nics": [{"iface": "net0", "role": "customer_ext", "bridge": "vmbr2", "label": "演练接入网口"}],
                    "access_methods": [
                        {"type": "rdp", "port": 3389, "username": "Administrator", "password": "drill@123", "label": "Windows RDP 远程桌面展示与处置"}
                    ],
                }
            ],
            **common_assets("蠕虫病毒应急演练"),
        ),
        # 3. 数据泄露场景 (VM 105 Data-Breach)
        RangeScenario(
            code="DATA-LEAK-01",
            title="敏感业务数据窃取与违规外传演练",
            category="data_breach",
            cover_url="/covers/data_breach.jpg",
            summary="基于 VM 105 (Data-Breach) 快照启动敏感数据存储与业务终端环境，提供业务 Web 地址与 RDP 远程取证地址。",
            attack_guide="启动靶机后演示未授权敏感数据拉取或打包外传，现场处置人员通过 RDP 远程登录靶机开展日志审计溯源与权限封禁。",
            tags=["数据窃取", "违规外传", "VM-105"],
            nodes_config=[
                {
                    "node_key": "data-vm",
                    "node_name": "数据泄露演练靶机 (Data-Breach)",
                    "engine": "pve_qemu",
                    "pve_vmid": 105,
                    "snapshot_name": "snap_databreach",
                    "nics": [{"iface": "net2", "role": "customer_ext", "bridge": "vmbr2", "label": "演练接入网口"}],
                    "access_methods": [
                        {"type": "web", "proto": "http", "port": 80, "path": "/", "label": "业务系统 Web 地址"},
                        {"type": "rdp", "port": 3389, "username": "Administrator", "password": "drill@123", "label": "Windows RDP 溯源处置桌面"},
                    ],
                }
            ],
            **common_assets("数据泄露应急演练"),
        ),
        # 4. 网页篡改场景 (VM 103 Web-Defacement -> 展示页 + SSH登录处置！)
        RangeScenario(
            code="DEFACE-PORTAL-01",
            title="门户网站首页篡改与恶意暗链应急演练",
            category="web_deface",
            cover_url="/covers/web_deface.jpg",
            summary="基于 VM 103 (Web-Defacement) 启动门户环境，支持上传要展示的正常页面与篡改页一键切换，同时提供 SSH 登录供现场人员排查恢复。",
            attack_guide="1. 可在左侧上传客户克隆的正常 `index.html` 与预置篡改页面。\n2. 启动场景后，用【门户网站展示地址】投屏正常页面；点击【一键切换为已篡改页面】实时展示被黑效果。\n3. 应急处置工程师通过右侧给出的【SSH 远程登录地址】进入 Linux 服务器排查篡改文件并恢复。",
            tags=["首页篡改", "提供展示页+SSH处置", "VM-103"],
            nodes_config=[
                {
                    "node_key": "deface-vm",
                    "node_name": "网页篡改演练服务器 (Web-Defacement)",
                    "engine": "pve_qemu",
                    "pve_vmid": 103,
                    "snapshot_name": "initi",
                    "deface_target_dir": "/var/www/html",
                    "nics": [{"iface": "net2", "role": "customer_ext", "bridge": "vmbr2", "label": "演练接入网口"}],
                    "access_methods": [
                        {"type": "web", "proto": "http", "port": 80, "path": "/", "label": "门户网站展示地址"},
                        {"type": "ssh", "port": 22, "username": "root", "password": "drill@123", "label": "服务器 SSH 应急处置登录"},
                    ],
                }
            ],
            normal_html_filename="portal_normal_index.html",
            normal_html_path=str(normal_html),
            tampered_html_filename="portal_tampered_index.html",
            tampered_html_path=str(tampered_html),
            **common_assets("网页篡改应急演练"),
        ),
        # 5. 邮件钓鱼场景 (VM 106 Phishing)
        RangeScenario(
            code="PHISH-MAIL-01",
            title="钓鱼邮件投递与伪造登录页演练",
            category="phishing",
            cover_url="/covers/phishing.jpg",
            summary="基于 VM 106 (Phishing) 快照拉起钓鱼邮件服务与伪造认证页面，输出钓鱼平台 Web 地址与后台 SSH 管理处置入口。",
            attack_guide="启动场景后通过输出的 Web 地址配置钓鱼邮件模板与诱导页面，演练完成后一键回滚快照清除投递记录。",
            tags=["钓鱼邮件", "恶意附件", "VM-106"],
            nodes_config=[
                {
                    "node_key": "phishing-vm",
                    "node_name": "邮件钓鱼靶机 (Phishing)",
                    "engine": "pve_qemu",
                    "pve_vmid": 106,
                    "snapshot_name": "snap_phishing",
                    "nics": [{"iface": "net2", "role": "customer_ext", "bridge": "vmbr2", "label": "演练接入网口"}],
                    "access_methods": [
                        {"type": "web", "proto": "http", "port": 3333, "path": "/", "label": "钓鱼演练平台 Web 入口"},
                        {"type": "ssh", "port": 22, "username": "root", "password": "drill@123", "label": "服务器 SSH 远程连接"},
                    ],
                }
            ],
            **common_assets("邮件钓鱼应急演练"),
        ),
        # 6. 综合攻击场景 (多靶机配合：双网卡边界机 + vmbr10 仅主机内网单网卡靶机)
        RangeScenario(
            code="COMBO-LATERAL-01",
            title="边界 Web 突破 + 内网横向移动多靶机协同演练",
            category="combo_lateral",
            cover_url="/covers/lateral_group.jpg",
            summary="多靶机配合：第1台边界 Linux 系统配双网卡（对外接客户演练口，对内接 vmbr10 仅主机虚拟网卡），第2台内网 Windows 靶机单网卡仅接 vmbr10 内部通信。",
            attack_guide="1. 点击部署将联动启动组内两台靶机对应的快照。\n2. 边界主机对外接入客户演练网口（动态 vmbr2 或静态 vmbr1），第二块网卡通过仅主机虚拟网桥 `vmbr10` 与内网 Windows 主机隔离互通。\n3. 演示从外部突破边界机建立隧道，向仅主机内网的 Windows 靶机发起二阶段横向渗透。",
            tags=["多靶机配合", "双网卡边界机", "vmbr10仅主机内网", "横向移动"],
            nodes_config=[
                {
                    "node_key": "edge-pivot",
                    "node_name": "第1台：边界双网卡跳板主机",
                    "engine": "pve_qemu",
                    "pve_vmid": 101,
                    "snapshot_name": "snap_pivot",
                    "nics": [
                        {"iface": "net2", "role": "customer_ext", "bridge": "vmbr2", "label": "对外网卡(接演练口)"},
                        {"iface": "net3", "role": "internal_only", "bridge": "vmbr10", "ip": "172.16.10.10/24", "label": "对内网卡(vmbr10仅主机)"},
                    ],
                    "access_methods": [
                        {"type": "web", "proto": "http", "port": 80, "path": "/", "label": "边界对外 Web 入口"},
                        {"type": "ssh", "port": 22, "username": "root", "password": "drill@123", "label": "边界主机 SSH 处置登录"},
                    ],
                },
                {
                    "node_key": "internal-win",
                    "node_name": "第2台：内网单网卡目标靶机",
                    "engine": "pve_qemu",
                    "pve_vmid": 203,
                    "snapshot_name": "snap_internal",
                    "fallback_ip": "172.16.10.20",
                    "nics": [
                        {"iface": "net0", "role": "internal_only", "bridge": "vmbr10", "ip": "172.16.10.20/24", "label": "单网卡(仅vmbr10内部通信)"}
                    ],
                    "access_methods": [
                        {"type": "rdp", "port": 3389, "username": "Administrator", "password": "drill@123", "label": "内网靶机 RDP 桌面 (经内网可达)"}
                    ],
                },
            ],
            **common_assets("多阶段综合横向攻击演练"),
        ),
    ]
    for p in presets:
        if not getattr(p, "scenario_intro", ""):
            p.scenario_intro = intro_defaults.get(p.code, "")
        if p.code in cover_upgrades:
            p.cover_url = cover_upgrades[p.code][1]
    db.add_all(presets)
    db.commit()
