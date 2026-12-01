import io
import json
import zipfile
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.adapters.proxmox_adapter import proxmox_adapter
from app.core.boot_check import LAST_BOOT_CHECK, run_boot_self_check
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.entities import (
    DocSolution,
    LibScenario,
    LogDrillRecord,
    LogSysAudit,
    RunTask,
    SysUser,
)

router = APIRouter(prefix="/sync", tags=["系统态势、离线归档包与母库同步"])


@router.get("/dashboard")
def get_dashboard_overview(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    host = proxmox_adapter.get_host_overview()
    return {
        "counts": {
            "scenarios": db.query(LibScenario).count(),
            "solutions": db.query(DocSolution).count(),
            "running_tasks": db.query(RunTask).filter(RunTask.status == "running").count(),
            "total_tasks": db.query(RunTask).count(),
            "audits": db.query(LogSysAudit).count(),
        },
        "boot_check": LAST_BOOT_CHECK,
        "pve_host": host,
    }


@router.post("/recheck-boot")
def trigger_boot_check(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    return run_boot_self_check(db)


@router.get("/audits")
def list_sys_audits(
    limit: int = 50,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    rows = db.query(LogSysAudit).order_by(LogSysAudit.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "username": r.username,
            "module": r.module,
            "operation": r.operation,
            "risk_level": r.risk_level,
            "detail_json": r.detail_json,
            "ip_addr": r.ip_addr,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/tasks/{task_id}/archive-bundle")
def export_offline_archive_bundle(
    task_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    """导出单场演练完整离线复盘归档包 (.zip)，便于回公司插 ETH3 蓝口同步归档"""
    task = db.query(RunTask).filter(RunTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="演练任务不存在")
    records = db.query(LogDrillRecord).filter(LogDrillRecord.task_id == task.id).all()

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        manifest_data = {
            "exported_at": datetime.now().isoformat(),
            "task_id": task.id,
            "task_name": task.task_name,
            "industry_skin": task.industry_skin,
            "status": task.status,
            "nodes": [
                {"name": n.node_name, "ref": n.instance_ref, "ip": n.internal_ip}
                for n in task.nodes
            ],
            "records": [
                {
                    "time": r.created_at.isoformat(),
                    "operator": r.operator_name,
                    "type": r.action_type,
                    "note": r.action_note,
                }
                for r in records
            ],
        }
        zf.writestr("drill_archive_manifest.json", json.dumps(manifest_data, ensure_ascii=False, indent=2))
    buf.seek(0)
    filename = f"drill_archive_task_{task.id}_{datetime.now().strftime('%Y%m%d')}.zip"
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/safe-shutdown")
def safe_shutdown_appliance(
    request: Request,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(require_roles("admin", "director")),
):
    """右上角“一键安全关机”：先物理断红口、清空转发规则，再安全关停 PVE 工控机"""
    db.add(
        LogSysAudit(
            user_id=current_user.id,
            username=current_user.username,
            module="SystemPower",
            operation="执行便携演练一体机一键安全关机",
            risk_level="critical",
            ip_addr=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    res = proxmox_adapter.safe_shutdown_host()
    return {"ok": True, "message": "已断开外接红口并向 PVE 工控机下发安全关机指令，请等待面板指示灯熄灭后拔电。", "detail": res}
