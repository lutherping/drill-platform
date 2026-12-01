from datetime import datetime
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.entities import (
    BizCustomer,
    DocSolution,
    DocVersion,
    LibComponent,
    LibEnvTemplate,
    LibScenario,
    SysUser,
)
from app.services.doc_engine import doc_engine


def seed_initial_data(db: Session) -> None:
    """初始化默认管理员账号、基础模板池、内置演练场景库与归档母版方案（幂等执行）"""
    doc_engine.ensure_default_templates()

    # 1. 默认角色账号
    if db.query(SysUser).count() == 0:
        db.add_all(
            [
                SysUser(
                    username="admin",
                    full_name="平台超级管理员",
                    password_hash=hash_password("admin123"),
                    role="admin",
                ),
                SysUser(
                    username="director",
                    full_name="现场演练导调长",
                    password_hash=hash_password("drill123"),
                    role="director",
                ),
                SysUser(
                    username="operator",
                    full_name="蓝军应急处置工程师",
                    password_hash=hash_password("drill123"),
                    role="operator",
                ),
            ]
        )
        db.commit()

    # 2. 示例客户单位
    if db.query(BizCustomer).count() == 0:
        c1 = BizCustomer(
            name="某市第一人民医院",
            industry="医疗",
            contact_info={"leader": "信息科王主任", "phone": "13800138001", "site": "住院部中心机房"},
            notes="重点保障 HIS 与电子病历业务连续性，要求离线演练",
        )
        c2 = BizCustomer(
            name="某市政务大数据局",
            industry="政务",
            contact_info={"leader": "网安处李处长", "phone": "13900139002", "site": "政务云核心机房"},
            notes="年度护网前网页防篡改与边界告警联动检验",
        )
        c3 = BizCustomer(
            name="某农村商业银行总行",
            industry="金融",
            contact_info={"leader": "科技部陈总", "phone": "13700137003", "site": "总行灾备中心"},
            notes="勒索病毒专项桌面推演与实机隔离恢复考核",
        )
        db.add_all([c1, c2, c3])
        db.commit()

    # 3. 预置底层靶机模板池 (对齐 PVE CT-9001 及本地 Debian 12 模板)
    if db.query(LibEnvTemplate).count() == 0:
        db.add_all(
            [
                LibEnvTemplate(
                    name="Debian 12 综合业务靶机模板 (LVM-Thin Linked Clone)",
                    adapter_type="pve_lxc",
                    ref_id="9001",
                    default_spec_json={"cpu": 2, "memory_mb": 1024, "disk_gb": 8},
                    os_type="linux",
                    description="预置在 PVE local-lvm 上的 CT-9001 只读母版，支持 3 秒链接克隆与快照还原",
                ),
                LibEnvTemplate(
                    name="Windows Server 2019 精简业务靶机模板 (VirtIO + QGA)",
                    adapter_type="pve_kvm",
                    ref_id="9002",
                    default_spec_json={"cpu": 4, "memory_mb": 4096, "disk_gb": 32},
                    os_type="windows",
                    description="关闭休眠与 Defender 实时查杀，预装 VirtIO 驱动与 qemu-guest-agent，支持 RDP 录屏",
                ),
                LibEnvTemplate(
                    name="客户官网静态镜像防篡改演示容器",
                    adapter_type="docker",
                    ref_id="nginx:alpine",
                    default_spec_json={"cpu": 1, "memory_mb": 256},
                    os_type="linux",
                    description="支持现场导入客户门户静态网页包，秒级模拟网页篡改与应急恢复",
                ),
            ]
        )
        db.commit()

    # 4. 预置无害化攻击注入组件与行业换皮包
    if db.query(LibComponent).count() == 0:
        db.add_all(
            [
                LibComponent(
                    comp_type="attack_inject",
                    name="无害化模拟勒索现场布置器 (.locked + 原件备份)",
                    industry="通用",
                    payload_json={"test_dir": "/opt/靶场测试数据", "reversible": True},
                ),
                LibComponent(
                    comp_type="attack_inject",
                    name="无害化 Webshell 特征样本与 SQLi 入侵日志生成",
                    industry="通用",
                    payload_json={"path": "/var/www/html/.drill_shell_sim.php"},
                ),
                LibComponent(
                    comp_type="skin_overlay",
                    name="智慧医院 HIS 门诊门户皮肤包",
                    industry="医疗",
                    payload_json={"theme": "medical-blue", "banner": "智慧医院 HIS 核心业务系统"},
                ),
                LibComponent(
                    comp_type="skin_overlay",
                    name="政务一网通办门户皮肤包",
                    industry="政务",
                    payload_json={"theme": "gov-red", "banner": "政务服务一网通办平台"},
                ),
                LibComponent(
                    comp_type="skin_overlay",
                    name="金融信贷核心柜面皮肤包",
                    industry="金融",
                    payload_json={"theme": "fin-gold", "banner": "核心信贷风控业务系统"},
                ),
            ]
        )
        db.commit()

    # 5. 核心演练场景知识库 (Scenario Manifest JSON 声明式编排)
    if db.query(LibScenario).count() == 0:
        scenarios = [
            LibScenario(
                code="SCN-RANSOM-001",
                title="勒索病毒感染爆发与快照恢复实战演练",
                description="模拟内网核心业务服务器遭遇勒索病毒攻击导致测试业务数据被追加 .locked 后缀锁定，检验参演团队断网隔离、进程排查、溯源取证与备份/快照秒级恢复能力。",
                category="basic",
                difficulty="medium",
                estimated_minutes=40,
                industry_tags=["医疗", "金融", "企业", "政务"],
                manifest_json={
                    "version": "1.0",
                    "supported_skins": ["通用", "医疗", "金融", "政务"],
                    "networks": [
                        {"name": "盒内高危隔离内网", "bridge": "vmbr10", "cidr": "172.16.10.0/24", "isolated": True, "requires_eth1_unlock": False}
                    ],
                    "nodes": [
                        {
                            "key": "biz-srv-01",
                            "name": "核心业务与文件服务器",
                            "role": "victim",
                            "adapter": "pve_lxc",
                            "template_ref": "9001",
                            "cpu": 2,
                            "memory_mb": 1024,
                            "bridge": "vmbr10",
                            "ip": "172.16.10.11/24",
                            "protocol": "ssh",
                            "port": 22,
                            "credentials": {"username": "root", "password": "drill@123"},
                        }
                    ],
                    "injections": [
                        {
                            "stage": 1,
                            "trigger": "on_boot",
                            "target_node": "biz-srv-01",
                            "title": "应用行业业务皮肤与初始测试台账",
                            "action_type": "skin_apply",
                            "params": {},
                        },
                        {
                            "stage": 2,
                            "trigger": "manual_stage",
                            "target_node": "biz-srv-01",
                            "title": "触发无害化模拟勒索锁定与告警页",
                            "action_type": "harmless_ransom_sim",
                            "params": {"test_dir": "/opt/靶场测试数据"},
                        },
                    ],
                },
                steps_json=[
                    {"step": 1, "phase": "监测预警", "role": "监控值班员", "action": "发现核心业务目录异常告警并上报应急指挥组"},
                    {"step": 2, "phase": "隔离抑制", "role": "网络与系统组", "action": "立即切断受感染节点横向访问策略，封堵可疑源IP"},
                    {"step": 3, "phase": "排查根除", "role": "蓝军处置组", "action": "通过零客户端终端登录靶机，定位异常脚本与计划任务并清除"},
                    {"step": 4, "phase": "业务恢复", "role": "系统恢复组", "action": "校验备份或执行 LVM-Thin 干净快照回滚，验证核心业务台账恢复正常"},
                ],
            ),
            LibScenario(
                code="SCN-WEBDEF-002",
                title="门户网站 SQL 注入入侵与网页防篡改应急演练",
                description="模拟攻击者利用 Web 漏洞植入无害化 Webshell 特征样本并篡改门户首页，支持结合 ETH1 红口向客户真实 WAF/态势感知发送受控测试特征包触发真实告警。",
                category="basic",
                difficulty="easy",
                estimated_minutes=30,
                industry_tags=["政务", "教育", "企业", "医疗"],
                manifest_json={
                    "version": "1.0",
                    "supported_skins": ["政务", "通用", "医疗"],
                    "networks": [
                        {"name": "DMZ 模拟演练网", "bridge": "vmbr11", "cidr": "172.16.11.0/24", "isolated": True, "requires_eth1_unlock": True}
                    ],
                    "nodes": [
                        {
                            "key": "portal-web-01",
                            "name": "对外门户 Web 服务器",
                            "role": "victim",
                            "adapter": "pve_lxc",
                            "template_ref": "9001",
                            "cpu": 2,
                            "memory_mb": 1024,
                            "bridge": "vmbr11",
                            "ip": "172.16.11.20/24",
                            "protocol": "ssh",
                            "port": 22,
                            "credentials": {"username": "root", "password": "drill@123"},
                        }
                    ],
                    "injections": [
                        {
                            "stage": 1,
                            "trigger": "on_boot",
                            "target_node": "portal-web-01",
                            "title": "植入无害化 Webshell 样本与 SQL 注入访问日志",
                            "action_type": "webshell_drop",
                            "params": {"path": "/var/www/html/.drill_shell_sim.php"},
                        },
                        {
                            "stage": 1,
                            "trigger": "on_boot",
                            "target_node": "portal-web-01",
                            "title": "写入模拟攻击源 Nginx 审计日志",
                            "action_type": "fake_attack_logs",
                            "params": {"attacker_ip": "10.88.77.66"},
                        },
                        {
                            "stage": 2,
                            "trigger": "manual_stage",
                            "target_node": "portal-web-01",
                            "title": "触发门户首页模拟篡改黑页",
                            "action_type": "site_deface_overlay",
                            "params": {},
                        },
                    ],
                },
                steps_json=[
                    {"step": 1, "phase": "告警发现", "role": "安全监测组", "action": "WAF/监测平台捕获 SQL 注入与网页篡改告警，立即启动预案"},
                    {"step": 2, "phase": "下线切换", "role": "运维保障组", "action": "切换静态维护提示页，保留现场内存与 Web 访问日志证据"},
                    {"step": 3, "phase": "入侵溯源", "role": "应急分析组", "action": "分析 /var/log/nginx/access.log 定位攻击者 IP、漏洞入口及驻留后门 .drill_shell_sim.php"},
                    {"step": 4, "phase": "清理上线", "role": "应用加固组", "action": "清除模拟 Webshell，恢复干净首页基线并复测确认正常"},
                ],
            ),
            LibScenario(
                code="SCN-APTCHAIN-003",
                title="综合分幕演练：边界 Web 突破 -> 内网横向移动 -> 核心勒索爆发",
                description="多节点大型综合红蓝对抗应急场景：完整串联 DMZ 边界失守、内网跳板横向探测与核心数据库/文件节点勒索爆发三幕剧情，支持导调台按节奏手动推进。",
                category="composite",
                difficulty="hard",
                estimated_minutes=90,
                industry_tags=["金融", "政务", "医疗", "能源"],
                manifest_json={
                    "version": "1.0",
                    "supported_skins": ["金融", "医疗", "政务", "通用"],
                    "networks": [
                        {"name": "DMZ 隔离区", "bridge": "vmbr12", "cidr": "172.16.12.0/24", "isolated": True, "requires_eth1_unlock": True},
                        {"name": "核心业务内网区", "bridge": "vmbr13", "cidr": "172.16.13.0/24", "isolated": True, "requires_eth1_unlock": False},
                    ],
                    "nodes": [
                        {
                            "key": "dmz-gateway-web",
                            "name": "DMZ 门户接入节点",
                            "role": "pivot",
                            "adapter": "pve_lxc",
                            "template_ref": "9001",
                            "cpu": 2,
                            "memory_mb": 1024,
                            "bridge": "vmbr12",
                            "ip": "172.16.12.10/24",
                            "protocol": "ssh",
                            "port": 22,
                            "credentials": {"username": "root", "password": "drill@123"},
                        },
                        {
                            "key": "core-db-srv",
                            "name": "内网核心账务数据节点",
                            "role": "victim",
                            "adapter": "pve_lxc",
                            "template_ref": "9001",
                            "cpu": 2,
                            "memory_mb": 1024,
                            "bridge": "vmbr13",
                            "ip": "172.16.13.50/24",
                            "protocol": "ssh",
                            "port": 22,
                            "credentials": {"username": "root", "password": "drill@123"},
                        },
                    ],
                    "injections": [
                        {
                            "stage": 1,
                            "trigger": "on_boot",
                            "target_node": "dmz-gateway-web",
                            "title": "第一幕：DMZ 门户 Webshell 驻留与边界告警触发",
                            "action_type": "webshell_drop",
                            "params": {"path": "/var/www/html/.drill_pivot.php"},
                        },
                        {
                            "stage": 2,
                            "trigger": "manual_stage",
                            "target_node": "dmz-gateway-web",
                            "title": "第二幕：跳板节点横向扫描日志特征生成",
                            "action_type": "fake_attack_logs",
                            "params": {"attacker_ip": "172.16.12.10"},
                        },
                        {
                            "stage": 3,
                            "trigger": "manual_stage",
                            "target_node": "core-db-srv",
                            "title": "第三幕：核心账务节点无害化模拟勒索爆发",
                            "action_type": "harmless_ransom_sim",
                            "params": {"test_dir": "/opt/核心账务测试库"},
                        },
                    ],
                },
                steps_json=[
                    {"step": 1, "phase": "第一幕：边界失守研判", "role": "安全监测组", "action": "通过客户侧 IDS/WAF 告警定位 DMZ 失陷主机"},
                    {"step": 2, "phase": "第二幕：横向阻断遏制", "role": "网络防火墙组", "action": "收敛 DMZ 至核心内网域间访问控制策略，切断跳板通道"},
                    {"step": 3, "phase": "第三幕：多点协同恢复", "role": "蓝军联合处置组", "action": "并行完成前后端后门清除、快照回滚与全链路取证复盘"},
                ],
            ),
        ]
        db.add_all(scenarios)
        db.commit()

    # 6. 预置 2 份已归档锁定的标准历史交付方案母版（体现“不可变归档铁律 + 一键克隆派生”）
    if db.query(DocSolution).count() == 0:
        scn_ransom = db.query(LibScenario).filter(LibScenario.code == "SCN-RANSOM-001").first()
        scn_web = db.query(LibScenario).filter(LibScenario.code == "SCN-WEBDEF-002").first()
        cust_med = db.query(BizCustomer).filter(BizCustomer.industry == "医疗").first()
        cust_gov = db.query(BizCustomer).filter(BizCustomer.industry == "政务").first()

        s1 = DocSolution(
            customer_id=cust_med.id if cust_med else None,
            scenario_id=scn_ransom.id if scn_ransom else None,
            title="【医疗行业标准母版】三级医院 HIS 系统勒索病毒应急演练方案",
            summary="已交付归档标准方案（只读保护），支持现场一键克隆派生并自动替换医院名称、日期与受控 IP。",
            status="archived",
            is_locked=True,
            created_by="admin",
        )
        db.add(s1)
        db.flush()

        vars_1 = {
            "customer_name": cust_med.name if cust_med else "某市第一人民医院",
            "industry": "医疗",
            "version_no": "v1.0-归档母版",
            "drill_date": datetime.now().strftime("%Y-%m-%d"),
            "director_name": "信息科王主任 / 安服李工",
            "participants": "医院信息科、HIS运维组、网络安全服务团队",
            "emergency_contact": "王主任 138-0013-8001",
            "ttl_minutes": "90",
            "drill_scope": "便携演练箱 vmbr10 隔离靶场模拟 HIS 节点勒索应急处置",
            "target_ip": "172.16.10.11:22",
            "vlan_id": "纯盒内隔离无外接VLAN",
            "scenario_title": scn_ransom.title if scn_ransom else "勒索病毒感染爆发与快照恢复实战演练",
        }
        rendered_1 = doc_engine.render_solution_doc(s1.id, "v1.0-归档母版", vars_1, export_pdf=False)
        db.add(
            DocVersion(
                solution_id=s1.id,
                version_no="v1.0-归档母版",
                variables_json=vars_1,
                template_path=rendered_1["template_path"],
                docx_path=rendered_1["docx_path"],
                pdf_path=rendered_1["pdf_path"],
            )
        )

        s2 = DocSolution(
            customer_id=cust_gov.id if cust_gov else None,
            scenario_id=scn_web.id if scn_web else None,
            title="【政务行业标准母版】政务门户网页防篡改与 WAF 联动应急演练方案",
            summary="适用于政府委办局年度应急演练，含 ETH1 红口白名单受控告警触发授权条款。",
            status="archived",
            is_locked=True,
            created_by="admin",
        )
        db.add(s2)
        db.flush()

        vars_2 = {
            "customer_name": cust_gov.name if cust_gov else "某市政务大数据局",
            "industry": "政务",
            "version_no": "v1.0-归档母版",
            "drill_date": datetime.now().strftime("%Y-%m-%d"),
            "director_name": "网安处李处长 / 导调张工",
            "participants": "政务云运维中心、安全监测中心、门户研发组",
            "emergency_contact": "李处长 139-0013-9002",
            "ttl_minutes": "60",
            "drill_scope": "盒内门户靶机篡改处置 + 红口单向触发客户 WAF SQL注入告警",
            "target_ip": "10.20.30.80:80",
            "vlan_id": "VLAN 120",
            "scenario_title": scn_web.title if scn_web else "门户网站 SQL 注入入侵与网页防篡改应急演练",
        }
        rendered_2 = doc_engine.render_solution_doc(s2.id, "v1.0-归档母版", vars_2, export_pdf=False)
        db.add(
            DocVersion(
                solution_id=s2.id,
                version_no="v1.0-归档母版",
                variables_json=vars_2,
                template_path=rendered_2["template_path"],
                docx_path=rendered_2["docx_path"],
                pdf_path=rendered_2["pdf_path"],
            )
        )
        db.commit()
