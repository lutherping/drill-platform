from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


# ==============================================================================
# Auth & User Schemas
# ==============================================================================

class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileUpdateRequest(BaseModel):
    current_password: str = Field(..., min_length=1, description="当前登录密码")
    username: str = Field(..., min_length=2, max_length=64, description="登录账号名")
    full_name: str = Field(default="", max_length=64, description="显示姓名")
    new_password: str = Field(default="", max_length=128, description="新密码（留空则不修改密码）")


class AdminUserCreateRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    full_name: str = Field(default="", max_length=64)
    role: Literal["admin", "director", "operator", "customer"] = "operator"
    password: str = Field(..., min_length=6, max_length=128)
    is_active: bool = True


class AdminUserUpdateRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    full_name: str = Field(default="", max_length=64)
    role: Literal["admin", "director", "operator", "customer"] = "operator"
    new_password: str = Field(default="", max_length=128)
    is_active: bool = True


# ==============================================================================
# Customer Schemas
# ==============================================================================

class CustomerCreate(BaseModel):
    name: str
    industry: str = "企业"
    contact_info: dict[str, Any] = Field(default_factory=dict)
    notes: str = ""


class CustomerOut(CustomerCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


# ==============================================================================
# Scenario Manifest & Library Schemas (声明式场景编排引擎)
# ==============================================================================

class ManifestNetwork(BaseModel):
    name: str
    bridge: str = "vmbr10"
    cidr: str = "172.16.10.0/24"
    isolated: bool = True
    requires_eth1_unlock: bool = False


class ManifestNode(BaseModel):
    key: str
    name: str
    role: Literal["victim", "attacker", "pivot", "sensor", "static_site"] = "victim"
    adapter: Literal["pve_kvm", "pve_lxc", "docker", "static_site"] = "pve_lxc"
    template_ref: str
    cpu: int = 2
    memory_mb: int = 2048
    bridge: str = "vmbr10"
    ip: str = ""
    protocol: Literal["ssh", "rdp", "vnc", "http"] = "ssh"
    port: int = 22
    credentials: dict[str, str] = Field(default_factory=dict)


class ManifestInjection(BaseModel):
    stage: int = 1
    trigger: Literal["on_boot", "manual_stage"] = "on_boot"
    target_node: str
    title: str
    action_type: Literal[
        "webshell_drop",
        "fake_attack_logs",
        "harmless_ransom_sim",
        "site_deface_overlay",
        "skin_apply",
        "safe_alert_probe",
    ]
    params: dict[str, Any] = Field(default_factory=dict)


class ScenarioManifest(BaseModel):
    version: str = "1.0"
    supported_skins: list[str] = Field(default_factory=lambda: ["通用", "政务", "医疗", "金融"])
    networks: list[ManifestNetwork] = Field(default_factory=list)
    nodes: list[ManifestNode] = Field(default_factory=list)
    injections: list[ManifestInjection] = Field(default_factory=list)


class ScenarioCreate(BaseModel):
    code: str
    title: str
    description: str = ""
    category: Literal["basic", "composite"] = "basic"
    difficulty: str = "medium"
    estimated_minutes: int = 45
    industry_tags: list[str] = Field(default_factory=list)
    manifest_json: dict[str, Any] = Field(default_factory=dict)
    steps_json: list[dict[str, Any]] = Field(default_factory=list)


class ScenarioOut(ScenarioCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class ComponentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    comp_type: str
    name: str
    industry: str
    payload_json: dict[str, Any]
    minio_path: str
    created_at: datetime


class EnvTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    adapter_type: str
    ref_id: str
    default_spec_json: dict[str, Any]
    os_type: str
    description: str
    created_at: datetime


# ==============================================================================
# Historical Solutions & docxtpl Derivation Schemas (历史方案保护与智能派生)
# ==============================================================================

class SolutionVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    solution_id: int
    version_no: str
    variables_json: dict[str, Any]
    template_path: str
    docx_path: str
    pdf_path: str
    created_at: datetime


class SolutionCreate(BaseModel):
    customer_id: int | None = None
    scenario_id: int | None = None
    title: str
    summary: str = ""
    variables_json: dict[str, Any] = Field(default_factory=dict)


class SolutionDeriveRequest(BaseModel):
    customer_id: int | None = None
    customer_name: str
    version_suffix: str = ""
    variables_json: dict[str, Any] = Field(default_factory=dict)


class SolutionRenderRequest(BaseModel):
    version_no: str = ""
    variables_json: dict[str, Any]
    export_pdf: bool = True


class SolutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    customer_id: int | None
    scenario_id: int | None
    title: str
    summary: str
    status: str
    is_locked: bool
    parent_id: int | None
    created_by: str
    created_at: datetime
    versions: list[SolutionVersionOut] = Field(default_factory=list)


# ==============================================================================
# Run Tasks, Workbench & ETH1 Red-Port Control Schemas
# ==============================================================================

class DeployTaskCreate(BaseModel):
    task_name: str
    customer_id: int | None = None
    scenario_id: int
    industry_skin: str = "通用"
    ttl_minutes: int = Field(default=120, ge=10, le=480)


class RunNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_id: int
    node_key: str
    node_name: str
    role: str
    adapter_type: str
    instance_ref: str
    bridge_name: str
    internal_ip: str
    protocol: str
    port: int
    credentials_json: dict[str, Any]
    guac_token: str
    status: str
    created_at: datetime


class RunTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_name: str
    customer_id: int | None
    scenario_id: int
    industry_skin: str
    status: str
    progress: int
    current_stage: int
    status_message: str
    expire_at: datetime | None
    created_by: str
    created_at: datetime
    nodes: list[RunNodeOut] = Field(default_factory=list)


class WhitelistTarget(BaseModel):
    ip: str
    port: int = Field(ge=1, le=65535)
    proto: Literal["tcp", "udp", "icmp"] = "tcp"
    remark: str = ""


class Eth1UnlockRequest(BaseModel):
    task_id: int | None = None
    auth_doc_no: str = Field(..., min_length=2, description="客户书面演练授权单编号")
    vlan_id: int | None = Field(default=None, ge=2, le=4094)
    src_ip: str = Field(..., description="演练受控源 IP/CIDR，如 10.10.20.250/24")
    whitelist_targets: list[WhitelistTarget] = Field(..., min_length=1)
    rate_limit_mbps: int = Field(default=10, ge=1, le=100)
    ttl_minutes: int = Field(default=60, ge=5, le=240, description="最大不超过240分钟")


class DrillRecordCreate(BaseModel):
    task_id: int
    stage_no: int = 1
    step_no: int = 1
    action_type: str = "response"
    action_note: str
    attachment_imgs: list[str] = Field(default_factory=list)


class DrillRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    task_id: int
    operator_id: int | None
    operator_name: str
    stage_no: int
    step_no: int
    action_type: str
    action_note: str
    attachment_imgs: list[str]
    guac_recording_path: str
    created_at: datetime
