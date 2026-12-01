import copy
from datetime import datetime
import mimetypes
from pathlib import Path
from typing import Any
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.adapters.proxmox_adapter import proxmox_adapter
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import decode_access_token, get_current_user
from app.models.entities import SysUser
from app.models.range_models import RangeCategoryMeta, RangeScenario, RangeWafConfig
from app.services.range_engine import range_engine

settings = get_settings()
router = APIRouter(prefix="/range", tags=["实战演练靶场核心接口"])


# ==============================================================================
# Pydantic Schemas
# ==============================================================================

class CategoryUpdateRequest(BaseModel):
    name: str
    en_tag: str = ""
    subtitle: str = ""
    cover_url: str = ""
    default_vmid: int | None = None


class ScenarioUpsert(BaseModel):
    code: str
    title: str
    category: str = "vulfocus"
    summary: str = ""
    scenario_intro: str = ""
    cover_url: str = ""
    attack_guide: str = ""
    tags: list[str] = Field(default_factory=list)
    nodes_config: list[dict[str, Any]] = Field(default_factory=list)


class ScenarioStartRequest(BaseModel):
    mode: str = "dhcp"  # dhcp (口3动态) / static (口2静态) / keep (保持快照原样)
    customer_bridge: str = ""
    static_ip: str = ""
    gateway: str = ""
    static_ips: dict[str, str] = Field(default_factory=dict)


class CaptureSnapshotRequest(BaseModel):
    vmid: int
    snapshot_name: str
    description: str = ""
    engine: str = "pve_qemu"


class TempInternetNicRequest(BaseModel):
    enable: bool


class DefaceToggleRequest(BaseModel):
    target_state: str = "tampered"


class CoverSetRequest(BaseModel):
    cover_url: str


class WafUpdateRequest(BaseModel):
    name: str = "内置 Web 应用防火墙 (WAF)"
    engine: str = "pve_qemu"
    pve_vmid: int | None = 102
    bridge: str = "vmbr1"
    net_mode: str = "dhcp"
    static_ip: str = ""
    gateway: str = ""
    mgmt_port: int = 9443
    mgmt_proto: str = "https"
    admin_username: str = "admin"
    admin_password: str = ""
    notes: str = ""


def _serialize_scenario(s: RangeScenario) -> dict[str, Any]:
    return {
        "id": s.id,
        "code": s.code,
        "title": s.title,
        "category": s.category,
        "summary": s.summary,
        "scenario_intro": getattr(s, "scenario_intro", "") or "",
        "cover_url": s.cover_url or "",
        "attack_guide": s.attack_guide,
        "tags": s.tags or [],
        "nodes_config": s.nodes_config or [],
        # 四大配套下载资料：配套资料(manual) / 演练脚本(script) / 演练方案(plan) / 工具包(toolkit)
        "manual_filename": getattr(s, "manual_filename", "") or "",
        "has_manual": bool(getattr(s, "manual_path", "") and Path(s.manual_path).exists()),
        "script_filename": s.script_filename or "",
        "has_script": bool(s.script_path and Path(s.script_path).exists()),
        "plan_filename": s.plan_filename or "",
        "has_plan": bool(s.plan_path and Path(s.plan_path).exists()),
        "toolkit_filename": getattr(s, "toolkit_filename", "") or "",
        "has_toolkit": bool(getattr(s, "toolkit_path", "") and Path(s.toolkit_path).exists()),
        # 网页篡改双页面
        "normal_html_filename": s.normal_html_filename or "",
        "has_normal_html": bool(s.normal_html_path and Path(s.normal_html_path).exists()),
        "tampered_html_filename": s.tampered_html_filename or "",
        "has_tampered_html": bool(s.tampered_html_path and Path(s.tampered_html_path).exists()),
        # 三阶段实录备播视频（攻击者视角 / 检测平台视频 / 应急处置视频）
        "video_attack_filename": getattr(s, "video_attack_filename", "") or "",
        "has_video_attack": bool(getattr(s, "video_attack_path", "") and Path(s.video_attack_path).exists()),
        "video_detect_filename": getattr(s, "video_detect_filename", "") or "",
        "has_video_detect": bool(getattr(s, "video_detect_path", "") and Path(s.video_detect_path).exists()),
        "video_response_filename": getattr(s, "video_response_filename", "") or "",
        "has_video_response": bool(getattr(s, "video_response_path", "") and Path(s.video_response_path).exists()),
        "status": s.status,
        "deface_state": s.deface_state,
        "runtime_json": s.runtime_json or {},
        "created_at": s.created_at.isoformat() if s.created_at else "",
        "updated_at": s.updated_at.isoformat() if s.updated_at else "",
    }


# ==============================================================================
# 1. 六大场景类别管理 & 封面图片上传服务
# ==============================================================================

@router.get("/categories")
def list_scenario_categories(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    cats = db.query(RangeCategoryMeta).order_by(RangeCategoryMeta.sort_order.asc(), RangeCategoryMeta.id.asc()).all()
    all_scns = db.query(RangeScenario).all()
    out = []
    for c in cats:
        matched = [s for s in all_scns if s.category == c.key]
        running = [s for s in matched if s.status == "running"]
        out.append(
            {
                "id": c.id,
                "key": c.key,
                "name": c.name,
                "en_tag": c.en_tag,
                "subtitle": c.subtitle,
                "cover_url": c.cover_url,
                "default_vmid": c.default_vmid,
                "sort_order": c.sort_order,
                "scenario_count": len(matched),
                "running_count": len(running),
                "sample_titles": [s.title for s in matched[:4]],
            }
        )
    return out


@router.put("/categories/{cat_key}")
def update_scenario_category(
    cat_key: str,
    payload: CategoryUpdateRequest,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    cat = db.query(RangeCategoryMeta).filter(RangeCategoryMeta.key == cat_key).first()
    if not cat:
        raise HTTPException(status_code=404, detail="场景类别不存在")
    cat.name = payload.name
    cat.en_tag = payload.en_tag
    cat.subtitle = payload.subtitle
    cat.cover_url = payload.cover_url
    cat.default_vmid = payload.default_vmid
    db.commit()
    db.refresh(cat)
    return {"ok": True, "key": cat.key, "cover_url": cat.cover_url}


@router.post("/covers/upload")
async def upload_scenario_cover_file(
    file: UploadFile = File(...),
    _: SysUser = Depends(get_current_user),
):
    covers_dir = Path(settings.STORAGE_DIR) / "covers"
    covers_dir.mkdir(parents=True, exist_ok=True)
    orig = Path(file.filename or "cover.png").name
    ext = Path(orig).suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}:
        ext = ".png"
    safe_stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in Path(orig).stem)[:40] or "cover"
    saved_name = f"{datetime.now().strftime('%Y%m%d%H%M%S_%f')}_{safe_stem}{ext}"
    dest = covers_dir / saved_name
    dest.write_bytes(await file.read())
    return {"cover_url": f"/api/v1/range/covers/{saved_name}", "filename": saved_name}


@router.get("/covers/{filename}")
def get_scenario_cover_file(filename: str):
    safe_name = Path(filename).name
    fpath = Path(settings.STORAGE_DIR) / "covers" / safe_name
    if not fpath.exists() or not fpath.is_file():
        raise HTTPException(status_code=404, detail="插图文件不存在")
    return FileResponse(path=fpath, headers={"Cache-Control": "public, max-age=86400"})


# ==============================================================================
# 2. PVE 靶机盘点、快照实时读取、一键打快照、第4口临时上网网卡开关
# ==============================================================================

@router.get("/badges")
def get_topbar_badges(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    """超轻量导航栏状态角标接口（纯数据库毫秒级读取，避免定时轮询阻塞 PVE 接口）"""
    run_cnt = db.query(RangeScenario).filter(RangeScenario.status == "running").count()
    waf = db.query(RangeWafConfig).first()
    waf_on = bool(waf and (waf.runtime_json or {}).get("status") == "running")
    return {"running_count": run_cnt, "waf_running": waf_on}


@router.get("/inventory")
def get_infrastructure_inventory(
    refresh: bool = False,
    _: SysUser = Depends(get_current_user),
):
    return range_engine.list_pve_and_docker_inventory(force_refresh=refresh)


@router.get("/pve-snapshots/{vmid}")
def get_vm_snapshots(
    vmid: int,
    engine: str = "pve_qemu",
    _: SysUser = Depends(get_current_user),
):
    try:
        return range_engine.list_vm_info_and_snapshots(vmid, engine)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"读取靶机 #{vmid} 快照失败: {exc}") from exc


@router.post("/pve-snapshots/capture")
def capture_new_vm_snapshot(
    payload: CaptureSnapshotRequest,
    _: SysUser = Depends(get_current_user),
):
    try:
        return range_engine.capture_vm_snapshot(
            vmid=payload.vmid,
            snap_name=payload.snapshot_name,
            description=payload.description,
            engine=payload.engine,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"保存靶机快照失败: {exc}") from exc


@router.post("/vms/{vmid}/internet-nic")
def toggle_vm_fourth_internet_nic(
    vmid: int,
    payload: TempInternetNicRequest,
    _: SysUser = Depends(get_current_user),
):
    """为靶机临时分配或移除第4口(vmbr3)上网网卡（用于靶机内部拉取软件配环境）"""
    try:
        return range_engine.toggle_temp_internet_nic(vmid, payload.enable)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"切换第4口上网网卡失败: {exc}") from exc


# ==============================================================================
# 3. 具体子场景 CRUD + 四大配套资料(资料/脚本/方案/工具包)与篡改HTML上传下载
# ==============================================================================

@router.get("/scenarios")
def list_range_scenarios(
    category: str | None = None,
    keyword: str | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    rows = db.query(RangeScenario).order_by(RangeScenario.id.asc()).all()
    out = []
    for r in rows:
        if category and r.category != category:
            continue
        if status_filter and r.status != status_filter:
            continue
        if keyword and keyword.lower() not in f"{r.code} {r.title} {r.summary}".lower():
            continue
        out.append(_serialize_scenario(r))
    return out


@router.get("/scenarios/{scenario_id}")
def get_range_scenario(
    scenario_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    return _serialize_scenario(scn)


@router.post("/scenarios")
def create_range_scenario(
    payload: ScenarioUpsert,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    if db.query(RangeScenario).filter(RangeScenario.code == payload.code).first():
        raise HTTPException(status_code=400, detail=f"场景编码 {payload.code} 已存在")
    scn = RangeScenario(**payload.model_dump())
    db.add(scn)
    db.commit()
    db.refresh(scn)
    return _serialize_scenario(scn)


@router.put("/scenarios/{scenario_id}")
def update_range_scenario(
    scenario_id: int,
    payload: ScenarioUpsert,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    for k, v in payload.model_dump().items():
        setattr(scn, k, v)
    db.commit()
    db.refresh(scn)
    return _serialize_scenario(scn)


@router.put("/scenarios/{scenario_id}/cover")
def update_scenario_cover(
    scenario_id: int,
    payload: CoverSetRequest,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    scn.cover_url = payload.cover_url.strip()
    db.commit()
    db.refresh(scn)
    return _serialize_scenario(scn)


@router.delete("/scenarios/{scenario_id}")
def delete_range_scenario(
    scenario_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    if scn.status == "running":
        range_engine.stop_scenario(scn.id, scn.nodes_config or [])
    db.delete(scn)
    db.commit()
    return {"ok": True}


VALID_SLOTS = {
    "manual",
    "script",
    "plan",
    "toolkit",
    "normal_html",
    "tampered_html",
    "video_attack",
    "video_detect",
    "video_response",
}


@router.post("/scenarios/{scenario_id}/files/{slot}")
async def upload_scenario_asset(
    scenario_id: int,
    slot: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    if slot not in VALID_SLOTS:
        raise HTTPException(status_code=400, detail="不支持的资料槽位类型")

    folder = Path(settings.STORAGE_DIR) / "scenario_assets" / f"scn_{scn.id}"
    folder.mkdir(parents=True, exist_ok=True)
    orig_name = Path(file.filename or f"{slot}_{datetime.now().strftime('%H%M%S')}").name
    dest = folder / f"{slot}_{orig_name}"

    # 若之前该槽位存在专属旧文件，替换时清理旧文件以释放磁盘空间
    old_path = getattr(scn, f"{slot}_path", "") or ""
    if old_path and old_path != str(dest):
        old_p = Path(old_path)
        if old_p.exists() and f"scn_{scn.id}" in str(old_p):
            try:
                old_p.unlink()
            except Exception:
                pass

    with dest.open("wb") as out_f:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            out_f.write(chunk)

    setattr(scn, f"{slot}_filename", orig_name)
    setattr(scn, f"{slot}_path", str(dest))

    db.commit()
    db.refresh(scn)
    return _serialize_scenario(scn)


@router.get("/scenarios/{scenario_id}/stream/{slot}")
def stream_scenario_video(
    scenario_id: int,
    slot: str,
    token: str = Query(default="", description="用于 HTML5 video 标签鉴权的访问令牌"),
    db: Session = Depends(get_db),
):
    if not token:
        raise HTTPException(status_code=401, detail="缺少视频流访问凭证")
    payload = decode_access_token(token)
    uid = payload.get("sub")
    if not uid or not db.query(SysUser).filter(SysUser.id == int(uid), SysUser.is_active == True).first():  # noqa: E712
        raise HTTPException(status_code=401, detail="访问凭证无效")

    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    if slot not in {"video_attack", "video_detect", "video_response"}:
        raise HTTPException(status_code=400, detail="不支持的视频阶段类型")

    fpath = getattr(scn, f"{slot}_path", "") or ""
    if not fpath or not Path(fpath).exists():
        raise HTTPException(status_code=404, detail="该阶段尚未上传实录视频")

    mime, _ = mimetypes.guess_type(fpath)
    return FileResponse(
        path=fpath,
        media_type=mime or "video/mp4",
        headers={"Cache-Control": "no-cache"},
    )


@router.delete("/scenarios/{scenario_id}/files/{slot}")
def delete_scenario_asset(
    scenario_id: int,
    slot: str,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    if slot not in VALID_SLOTS:
        raise HTTPException(status_code=400, detail="无效资料类型")

    old_path = getattr(scn, f"{slot}_path", "") or ""
    if old_path:
        old_p = Path(old_path)
        if old_p.exists() and f"scn_{scn.id}" in str(old_p):
            try:
                old_p.unlink()
            except Exception:
                pass

    setattr(scn, f"{slot}_filename", "")
    setattr(scn, f"{slot}_path", "")
    db.commit()
    db.refresh(scn)
    return _serialize_scenario(scn)


@router.get("/scenarios/{scenario_id}/files/{slot}")
def download_scenario_asset(
    scenario_id: int,
    slot: str,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    if slot not in VALID_SLOTS:
        raise HTTPException(status_code=400, detail="无效资料类型")

    fpath = getattr(scn, f"{slot}_path", "") or ""
    fname = getattr(scn, f"{slot}_filename", "") or ""
    if not fpath or not Path(fpath).exists():
        raise HTTPException(status_code=404, detail="尚未上传该配套文件")
    return FileResponse(path=fpath, filename=fname or Path(fpath).name)


# ==============================================================================
# 4. 场景快照一键启动、停机、刷新IP、回滚快照、篡改改名、RDP下载
# ==============================================================================

@router.post("/scenarios/{scenario_id}/start")
def start_range_scenario(
    scenario_id: int,
    payload: ScenarioStartRequest,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    if not scn.nodes_config:
        raise HTTPException(status_code=400, detail="该场景尚未绑定靶机")

    # 同一台单机靶机如果正跑着别的子场景快照，自动将旧子场景状态置为 stopped
    cur_vmids = {int(n["pve_vmid"]) for n in (scn.nodes_config or []) if n.get("pve_vmid")}
    if cur_vmids:
        others = db.query(RangeScenario).filter(RangeScenario.id != scn.id, RangeScenario.status == "running").all()
        for oth in others:
            oth_vmids = {int(n["pve_vmid"]) for n in (oth.nodes_config or []) if n.get("pve_vmid")}
            if cur_vmids & oth_vmids:
                oth.status = "stopped"
                oth.runtime_json = {}

    try:
        rt = range_engine.start_scenario(
            scenario_id=scn.id,
            nodes_config=scn.nodes_config,
            net_override=payload.model_dump(),
            normal_html_path=scn.normal_html_path,
            tampered_html_path=scn.tampered_html_path,
        )
        scn.status = "running"
        scn.deface_state = "normal"
        scn.runtime_json = rt
        db.commit()
        db.refresh(scn)
        return _serialize_scenario(scn)
    except Exception as exc:
        scn.status = "error"
        scn.runtime_json = {"error": str(exc)}
        db.commit()
        raise HTTPException(status_code=500, detail=f"启动场景失败: {exc}") from exc


@router.post("/scenarios/{scenario_id}/stop")
def stop_range_scenario(
    scenario_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    range_engine.stop_scenario(scn.id, scn.nodes_config or [])
    scn.status = "stopped"
    scn.runtime_json = {}
    db.commit()
    db.refresh(scn)
    return _serialize_scenario(scn)


@router.post("/scenarios/{scenario_id}/refresh-ip")
def refresh_scenario_ips(
    scenario_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    scn.runtime_json = range_engine.refresh_runtime_ips(copy.deepcopy(scn.runtime_json or {}), scn.nodes_config or [])
    flag_modified(scn, "runtime_json")
    db.commit()
    db.refresh(scn)
    return _serialize_scenario(scn)


@router.post("/scenarios/{scenario_id}/reset-snapshot")
def reset_scenario_snapshot(
    scenario_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    restored = range_engine.reset_scenario_snapshots(scn.nodes_config or [])
    return {"ok": True, "restored": restored, "message": f"已恢复快照: {', '.join(restored) if restored else '当前靶机尚未创建快照'}"}


@router.post("/scenarios/{scenario_id}/deface-toggle")
def toggle_scenario_defacement(
    scenario_id: int,
    payload: DefaceToggleRequest,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(RangeScenario).filter(RangeScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="场景不存在")
    res = range_engine.toggle_deface_html(scn.id, scn.nodes_config or [], payload.target_state)
    scn.deface_state = res["deface_state"]
    db.commit()
    db.refresh(scn)
    return _serialize_scenario(scn)


@router.get("/rdp-shortcut")
def download_rdp_shortcut(
    ip: str,
    port: int = 3389,
    username: str = "Administrator",
    title: str = "target",
):
    content = (
        f"full address:s:{ip}:{port}\r\n"
        f"username:s:{username}\r\n"
        "prompt for credentials:i:1\r\n"
        "administrative session:i:1\r\n"
        "screen mode id:i:2\r\n"
        "desktopwidth:i:1920\r\n"
        "desktopheight:i:1080\r\n"
    )
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in title)
    return Response(
        content=content.encode("utf-8"),
        media_type="application/x-rdp",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_{ip}.rdp"'},
    )


# ==============================================================================
# 5. 内置 Web 应用防火墙 (WAF) 虚拟机接口
# ==============================================================================

def _serialize_waf(w: RangeWafConfig) -> dict[str, Any]:
    return {
        "id": w.id,
        "name": w.name,
        "engine": w.engine,
        "pve_vmid": w.pve_vmid,
        "bridge": w.bridge,
        "net_mode": w.net_mode,
        "static_ip": w.static_ip,
        "gateway": w.gateway,
        "mgmt_port": w.mgmt_port,
        "mgmt_proto": w.mgmt_proto,
        "admin_username": w.admin_username,
        "admin_password": w.admin_password,
        "notes": w.notes,
        "is_configured": bool(w.pve_vmid),
        "runtime_json": w.runtime_json or {},
    }


@router.get("/waf")
def get_waf_appliance(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    waf = db.query(RangeWafConfig).first()
    if not waf:
        waf = RangeWafConfig(pve_vmid=102, is_configured=True)
        db.add(waf)
        db.commit()
        db.refresh(waf)
    if waf.pve_vmid:
        try:
            st = proxmox_adapter.status(f"{'lxc' if waf.engine == 'pve_lxc' else 'qemu'}:{waf.pve_vmid}")
            cur_status = st.get("status", "stopped")
            b_ips = range_engine.detect_pve_bridge_ips(waf.engine, waf.pve_vmid) if cur_status == "running" else {}
            cust_ip = (b_ips.get("vmbr1") or [""])[0] or (waf.static_ip.split("/")[0] if waf.net_mode == "static" and waf.static_ip else "")
            atk_ip = (b_ips.get("vmbr2") or [""])[0]
            rsp_ip = (b_ips.get("vmbr3") or [""])[0]
            live_ip = cust_ip or atk_ip or rsp_ip
            console_url = f"{waf.mgmt_proto}://{live_ip}:{waf.mgmt_port}" if live_ip else ""
            waf.runtime_json = {
                "status": cur_status,
                "ip": live_ip,
                "customer_ip": cust_ip,
                "attacker_ip": atk_ip,
                "responder_ip": rsp_ip,
                "console_url": console_url,
                "attacker_console_url": f"{waf.mgmt_proto}://{atk_ip}:{waf.mgmt_port}" if atk_ip else "",
                "responder_console_url": f"{waf.mgmt_proto}://{rsp_ip}:{waf.mgmt_port}" if rsp_ip else "",
            }
            flag_modified(waf, "runtime_json")
            db.commit()
        except Exception as exc:
            waf.runtime_json = {"status": "not_found", "error": str(exc)}
    return _serialize_waf(waf)


@router.put("/waf")
def update_waf_appliance(
    payload: WafUpdateRequest,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    waf = db.query(RangeWafConfig).first()
    if not waf:
        waf = RangeWafConfig()
        db.add(waf)
    for k, v in payload.model_dump().items():
        setattr(waf, k, v)
    waf.is_configured = bool(payload.pve_vmid)
    db.commit()
    db.refresh(waf)
    return _serialize_waf(waf)


@router.post("/waf/start")
def start_waf_appliance(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    waf = db.query(RangeWafConfig).first()
    if not waf or not waf.pve_vmid:
        raise HTTPException(status_code=400, detail="请先绑定 WAF 虚拟机 VMID")

    node_spec = {
        "node_key": "builtin-waf",
        "node_name": waf.name,
        "engine": waf.engine,
        "pve_vmid": waf.pve_vmid,
        "nics": [{"iface": "net0", "role": "customer_ext", "bridge": waf.bridge, "label": "WAF演练接入网口"}],
        "access_methods": [
            {"type": "web", "proto": waf.mgmt_proto, "port": waf.mgmt_port, "path": "/", "label": "WAF 安全管理控制台"}
        ],
    }
    try:
        rt = range_engine.start_scenario(
            scenario_id=9999,
            nodes_config=[node_spec],
            net_override={
                "mode": waf.net_mode,
                "customer_bridge": waf.bridge,
                "static_ip": waf.static_ip,
                "gateway": waf.gateway,
            },
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"启动 WAF 虚拟机失败: {exc}") from exc

    n0 = rt["nodes"][0]
    cust_ip = n0.get("customer_ip", "")
    atk_ip = n0.get("attacker_ip", "")
    rsp_ip = n0.get("responder_ip", "")
    live_ip = cust_ip or atk_ip or rsp_ip or n0.get("primary_ip", "")
    waf.runtime_json = {
        "status": "running",
        "ip": live_ip,
        "customer_ip": cust_ip,
        "attacker_ip": atk_ip,
        "responder_ip": rsp_ip,
        "console_url": f"{waf.mgmt_proto}://{live_ip}:{waf.mgmt_port}" if live_ip and "." in live_ip else "",
        "attacker_console_url": f"{waf.mgmt_proto}://{atk_ip}:{waf.mgmt_port}" if atk_ip else "",
        "responder_console_url": f"{waf.mgmt_proto}://{rsp_ip}:{waf.mgmt_port}" if rsp_ip else "",
    }
    flag_modified(waf, "runtime_json")
    db.commit()
    db.refresh(waf)
    return _serialize_waf(waf)


@router.post("/waf/stop")
def stop_waf_appliance(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    waf = db.query(RangeWafConfig).first()
    if not waf or not waf.pve_vmid:
        raise HTTPException(status_code=400, detail="尚未绑定 WAF 虚拟机")
    range_engine.stop_scenario(9999, [{"engine": waf.engine, "pve_vmid": waf.pve_vmid}])
    waf.runtime_json = {"status": "stopped", "ip": "", "console_url": ""}
    flag_modified(waf, "runtime_json")
    db.commit()
    db.refresh(waf)
    return _serialize_waf(waf)
