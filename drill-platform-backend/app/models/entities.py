from datetime import datetime
from typing import Any
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


# ==============================================================================
# 1. 系统与客户 (sys_users, biz_customers)
# ==============================================================================

class SysUser(Base):
    __tablename__ = "sys_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(64), default="")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    # admin / director / operator / customer
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="operator")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class BizCustomer(Base):
    __tablename__ = "biz_customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    # 医疗 / 政务 / 金融 / 企业 / 教育 / 能源
    industry: Mapped[str] = mapped_column(String(32), nullable=False, default="企业")
    contact_info: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ==============================================================================
# 2. 场景与模板库 (lib_scenarios, lib_components, lib_env_templates)
# ==============================================================================

class LibScenario(Base):
    __tablename__ = "lib_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    # basic / composite
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="basic")
    difficulty: Mapped[str] = mapped_column(String(32), default="medium")
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=45)
    industry_tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Scenario Manifest JSON: networks, nodes, injections
    manifest_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # 标准应急响应流程与角色分工
    steps_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class LibComponent(Base):
    __tablename__ = "lib_components"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # attack_inject / log_signature / skin_overlay / remediation_item
    comp_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    industry: Mapped[str] = mapped_column(String(32), default="通用")
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    minio_path: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class LibEnvTemplate(Base):
    __tablename__ = "lib_env_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    # pve_kvm / pve_lxc / docker
    adapter_type: Mapped[str] = mapped_column(String(32), nullable=False)
    # PVE VMID (如 9001) 或 vztmpl 路径 或 Docker 镜像名
    ref_id: Mapped[str] = mapped_column(String(255), nullable=False)
    default_spec_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    os_type: Mapped[str] = mapped_column(String(32), default="linux")
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ==============================================================================
# 3. 历史方案库 (doc_solutions, doc_versions)
# ==============================================================================

class DocSolution(Base):
    __tablename__ = "doc_solutions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("biz_customers.id"), nullable=True)
    scenario_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("lib_scenarios.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="")
    # draft / archived
    status: Mapped[str] = mapped_column(String(32), default="draft")
    # 不可变归档铁律：一旦归档锁定为 True，禁止修改原始记录与附件
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    parent_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("doc_solutions.id"), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), default="admin")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    versions: Mapped[list["DocVersion"]] = relationship(
        "DocVersion",
        back_populates="solution",
        cascade="all, delete-orphan",
        order_by="DocVersion.id.desc()",
    )


class DocVersion(Base):
    __tablename__ = "doc_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    solution_id: Mapped[int] = mapped_column(Integer, ForeignKey("doc_solutions.id"), nullable=False, index=True)
    version_no: Mapped[str] = mapped_column(String(64), nullable=False, default="v1.0")
    variables_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    template_path: Mapped[str] = mapped_column(String(255), default="")
    docx_path: Mapped[str] = mapped_column(String(255), default="")
    pdf_path: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    solution: Mapped["DocSolution"] = relationship("DocSolution", back_populates="versions")


# ==============================================================================
# 4. 演练运行实例 (run_tasks, run_nodes, run_net_policies)
# ==============================================================================

class RunTask(Base):
    __tablename__ = "run_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_name: Mapped[str] = mapped_column(String(128), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("biz_customers.id"), nullable=True)
    scenario_id: Mapped[int] = mapped_column(Integer, ForeignKey("lib_scenarios.id"), nullable=False)
    industry_skin: Mapped[str] = mapped_column(String(32), default="通用")
    # pending / deploying / running / interrupted / finished / error
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    current_stage: Mapped[int] = mapped_column(Integer, default=1)
    status_message: Mapped[str] = mapped_column(String(255), default="")
    expire_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), default="admin")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    nodes: Mapped[list["RunNode"]] = relationship(
        "RunNode", back_populates="task", cascade="all, delete-orphan"
    )
    net_policies: Mapped[list["RunNetPolicy"]] = relationship(
        "RunNetPolicy", back_populates="task", cascade="all, delete-orphan"
    )


class RunNode(Base):
    __tablename__ = "run_nodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("run_tasks.id"), nullable=False, index=True)
    node_key: Mapped[str] = mapped_column(String(64), default="")
    node_name: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(64), default="target")
    adapter_type: Mapped[str] = mapped_column(String(32), nullable=False)
    instance_ref: Mapped[str] = mapped_column(String(128), default="")
    bridge_name: Mapped[str] = mapped_column(String(32), default="vmbr10")
    internal_ip: Mapped[str] = mapped_column(String(64), default="")
    protocol: Mapped[str] = mapped_column(String(16), default="ssh")
    port: Mapped[int] = mapped_column(Integer, default=22)
    credentials_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    guac_token: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    task: Mapped["RunTask"] = relationship("RunTask", back_populates="nodes")


class RunNetPolicy(Base):
    __tablename__ = "run_net_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("run_tasks.id"), nullable=True, index=True)
    nic_name: Mapped[str] = mapped_column(String(32), default="nic1")
    auth_doc_no: Mapped[str] = mapped_column(String(128), default="")
    vlan_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    src_ip: Mapped[str] = mapped_column(String(64), nullable=False)
    whitelist_targets_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    rate_limit_mbps: Mapped[int] = mapped_column(Integer, default=10)
    ttl_minutes: Mapped[int] = mapped_column(Integer, default=60)
    ttl_expire_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    task: Mapped["RunTask | None"] = relationship("RunTask", back_populates="net_policies")


# ==============================================================================
# 5. 审计与复盘 (log_drill_records, log_sys_audits)
# ==============================================================================

class LogDrillRecord(Base):
    __tablename__ = "log_drill_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("run_tasks.id"), nullable=False, index=True)
    operator_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("sys_users.id"), nullable=True)
    operator_name: Mapped[str] = mapped_column(String(64), default="")
    stage_no: Mapped[int] = mapped_column(Integer, default=1)
    step_no: Mapped[int] = mapped_column(Integer, default=1)
    action_type: Mapped[str] = mapped_column(String(64), default="response")
    action_note: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_imgs: Mapped[list[str]] = mapped_column(JSON, default=list)
    guac_recording_path: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class LogSysAudit(Base):
    __tablename__ = "log_sys_audits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    username: Mapped[str] = mapped_column(String(64), default="system")
    module: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(128), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="normal")
    detail_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    ip_addr: Mapped[str] = mapped_column(String(64), default="127.0.0.1")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
