import shlex
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.adapters.guac_adapter import guac_adapter
from app.adapters.proxmox_adapter import proxmox_adapter
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import BizCustomer, LibScenario, LogDrillRecord, RunNode, RunTask, SysUser
from app.schemas.dto import DrillRecordCreate, DrillRecordOut
from app.services.doc_engine import doc_engine

router = APIRouter(prefix="/workbench", tags=["零客户端演练工作台与复盘记录"])


class NodeExecRequest(BaseModel):
    command: str


@router.get("/nodes/{node_id}/connect")
def get_node_remote_connection(
    node_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    node = db.query(RunNode).filter(RunNode.id == node_id).first()
    if not node:
        raise HTTPException(status_code=404, detail="靶机节点不存在")

    creds = node.credentials_json or {}
    token_data = guac_adapter.issue_node_token(
        task_id=node.task_id,
        node_id=node.id,
        hostname=node.internal_ip or "127.0.0.1",
        protocol=node.protocol,
        port=node.port,
        username=creds.get("username", "root"),
        password=creds.get("password", "drill@123"),
    )
    node.guac_token = token_data["token"]
    db.commit()
    return {
        "node_id": node.id,
        "node_name": node.node_name,
        "instance_ref": node.instance_ref,
        "internal_ip": node.internal_ip,
        **token_data,
    }


@router.post("/nodes/{node_id}/exec")
def exec_node_console_command(
    node_id: int,
    payload: NodeExecRequest,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """浏览器内嵌轻量应急排查终端（通过 PVE pct/qm exec 免密直通盒内隔离靶机，自动审计记录）"""
    node = db.query(RunNode).filter(RunNode.id == node_id).first()
    if not node or not node.instance_ref:
        raise HTTPException(status_code=404, detail="靶机实例未就绪")

    kind, raw_id = node.instance_ref.split(":", 1) if ":" in node.instance_ref else ("lxc", node.instance_ref)
    if kind == "lxc":
        host_cmd = f"pct exec {int(raw_id)} -- timeout 10 bash -c {shlex.quote(payload.command)}"
    elif kind == "qemu":
        host_cmd = f"qm guest exec {int(raw_id)} -- bash -c {shlex.quote(payload.command)}"
    else:
        host_cmd = f"pct exec 100 -- docker exec {shlex.quote(raw_id)} sh -c {shlex.quote(payload.command)}"

    rc, out, err = proxmox_adapter.exec_host_ssh(host_cmd, timeout=15)
    db.add(
        LogDrillRecord(
            task_id=node.task_id,
            operator_id=current_user.id,
            operator_name=current_user.full_name or current_user.username,
            stage_no=1,
            step_no=1,
            action_type="terminal_cmd",
            action_note=f"[{node.node_name}] 执行排查命令: {payload.command}",
        )
    )
    db.commit()
    return {"exit_code": rc, "stdout": out, "stderr": err}


@router.get("/tasks/{task_id}/records", response_model=list[DrillRecordOut])
def list_drill_records(
    task_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    rows = (
        db.query(LogDrillRecord)
        .filter(LogDrillRecord.task_id == task_id)
        .order_by(LogDrillRecord.id.asc())
        .all()
    )
    return [DrillRecordOut.model_validate(r) for r in rows]


@router.post("/records", response_model=DrillRecordOut)
def add_drill_record(
    payload: DrillRecordCreate,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    rec = LogDrillRecord(
        task_id=payload.task_id,
        operator_id=current_user.id,
        operator_name=current_user.full_name or current_user.username,
        stage_no=payload.stage_no,
        step_no=payload.step_no,
        action_type=payload.action_type,
        action_note=payload.action_note,
        attachment_imgs=payload.attachment_imgs,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return DrillRecordOut.model_validate(rec)


@router.get("/tasks/{task_id}/export-report")
def export_task_summary_report(
    task_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    """一键生成《客户应急演练总结复盘报告 (.docx)》"""
    task = db.query(RunTask).filter(RunTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="演练任务不存在")
    scn = db.query(LibScenario).filter(LibScenario.id == task.scenario_id).first()
    cust = db.query(BizCustomer).filter(BizCustomer.id == task.customer_id).first() if task.customer_id else None
    records = (
        db.query(LogDrillRecord)
        .filter(LogDrillRecord.task_id == task.id)
        .order_by(LogDrillRecord.id.asc())
        .all()
    )

    timeline_lines = [
        f"[{r.created_at.strftime('%H:%M:%S')}] ({r.operator_name}) {r.action_note}" for r in records
    ] or ["暂无手工录入处置步骤"]

    rendered = doc_engine.render_task_report(
        task.id,
        {
            "customer_name": cust.name if cust else "参演客户单位",
            "task_name": task.task_name,
            "scenario_title": scn.title if scn else "",
            "drill_date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "status": task.status,
            "timeline_summary": "\n".join(timeline_lines),
        },
    )
    docx_file = Path(rendered["docx_path"])
    return FileResponse(
        path=str(docx_file),
        filename=docx_file.name,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
