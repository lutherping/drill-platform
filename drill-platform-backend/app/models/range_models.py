from datetime import datetime
from typing import Any
from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class RangeCategoryMeta(Base):
    """
    6 大演练场景类别元数据表（支持自定义类别封面插图、默认承载靶机 VMID 与简介）：
    1. vulfocus      - Web漏洞攻击场景 (SQL注入、RCE、文件上传等)
    2. virus_malware - 病毒与恶意软件场景 (勒索、挖矿、木马、蠕虫等 - 一机多快照)
    3. data_breach   - 数据泄露场景 (数据窃取、违规外传等)
    4. web_deface    - 网页篡改场景 (首页篡改、恶意跳转等 - 展示页 + SSH处置)
    5. phishing      - 邮件钓鱼场景 (钓鱼邮件、恶意附件等)
    6. combo_lateral - 综合攻击场景 (多靶机配合、双网卡+仅主机内网横向移动)
    """

    __tablename__ = "range_category_metas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    en_tag: Mapped[str] = mapped_column(String(80), default="")
    subtitle: Mapped[str] = mapped_column(String(300), default="")
    cover_url: Mapped[str] = mapped_column(String(500), default="")
    default_vmid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=10)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class RangeScenario(Base):
    """
    具体演练子场景表（归属于某一场景类别，通过不同 PVE 快照区分不同内容）：
    例如【病毒与恶意软件】类别下挂载同一台 VM 104，通过不同 snapshot_name 分别对应：
    勒索病毒快照 / 挖矿病毒快照 / 木马快照 / 蠕虫快照。
    每个具体场景均配备 4 类可下载资产：配套资料(manual)、演练脚本(script)、演练方案(plan)、工具包(toolkit)。
    """

    __tablename__ = "range_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="vulfocus", index=True)
    summary: Mapped[str] = mapped_column(String(500), default="")
    scenario_intro: Mapped[str] = mapped_column(Text, default="")
    cover_url: Mapped[str] = mapped_column(String(500), default="")
    attack_guide: Mapped[str] = mapped_column(Text, default="")
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)

    # 场景绑定的靶机与快照编组（单靶机指定快照，或综合场景多靶机各自指定快照+仅主机网卡）
    nodes_config: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)

    # 四大标准配套下载资料：配套资料(manual) / 演练脚本(script) / 演练方案(plan) / 工具包(toolkit)
    manual_filename: Mapped[str] = mapped_column(String(255), default="")
    manual_path: Mapped[str] = mapped_column(String(500), default="")
    script_filename: Mapped[str] = mapped_column(String(255), default="")
    script_path: Mapped[str] = mapped_column(String(500), default="")
    plan_filename: Mapped[str] = mapped_column(String(255), default="")
    plan_path: Mapped[str] = mapped_column(String(500), default="")
    toolkit_filename: Mapped[str] = mapped_column(String(255), default="")
    toolkit_path: Mapped[str] = mapped_column(String(500), default="")

    # 网页篡改场景专属：正常展示页面 index.html 与 预置篡改页 index.html
    normal_html_filename: Mapped[str] = mapped_column(String(255), default="")
    normal_html_path: Mapped[str] = mapped_column(String(500), default="")
    tampered_html_filename: Mapped[str] = mapped_column(String(255), default="")
    tampered_html_path: Mapped[str] = mapped_column(String(500), default="")

    # 演练三阶段实录备播视频：攻击者视角 / 检测平台视频 / 应急处置视频
    video_attack_filename: Mapped[str] = mapped_column(String(255), default="")
    video_attack_path: Mapped[str] = mapped_column(String(500), default="")
    video_detect_filename: Mapped[str] = mapped_column(String(255), default="")
    video_detect_path: Mapped[str] = mapped_column(String(500), default="")
    video_response_filename: Mapped[str] = mapped_column(String(255), default="")
    video_response_path: Mapped[str] = mapped_column(String(500), default="")

    status: Mapped[str] = mapped_column(String(32), default="stopped", index=True)
    deface_state: Mapped[str] = mapped_column(String(32), default="normal")
    runtime_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class RangeWafConfig(Base):
    """内置 Web 应用防火墙 (WAF) 虚拟机配置表"""

    __tablename__ = "range_waf_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), default="内置 Web 应用防火墙 (WAF)")
    engine: Mapped[str] = mapped_column(String(32), default="pve_qemu")
    pve_vmid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bridge: Mapped[str] = mapped_column(String(32), default="vmbr2")
    net_mode: Mapped[str] = mapped_column(String(16), default="dhcp")
    static_ip: Mapped[str] = mapped_column(String(64), default="")
    gateway: Mapped[str] = mapped_column(String(64), default="")
    mgmt_port: Mapped[int] = mapped_column(Integer, default=9443)
    mgmt_proto: Mapped[str] = mapped_column(String(16), default="https")
    admin_username: Mapped[str] = mapped_column(String(64), default="admin")
    admin_password: Mapped[str] = mapped_column(String(128), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    is_configured: Mapped[bool] = mapped_column(Boolean, default=False)
    runtime_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
