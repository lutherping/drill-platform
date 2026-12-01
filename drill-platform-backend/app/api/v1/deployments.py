from datetime import datetime, timedelta
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.adapters.docker_adapter import docker_adapter
from app.adapters.injector_adapter import injector_adapter
from app.adapters.network_adapter import network_adapter
from app.adapters.proxmox_adapter import proxmox_adapter
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.ws_manager import ws_manager
from app.models.entities import LibScenario, LogDrillRecord, LogSysAudit, RunNetPolicy, RunTask, SysUser
from app.schemas.dto import DeployTaskCreate, Eth1UnlockRequest, RunTaskOut
from app.tasks.deploy_worker import execute_scenario_deployment

router = APIRouter(prefix="/deployments", tags=["靶场编排部署与红口熔断"])


@router.get("", response_model=list[RunTaskOut])
def list_tasks(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    tasks = db.query(RunTask).order_by(RunTask.id.desc()).all()
    return [RunTaskOut.model_validate(t) for t in tasks]


@router.post("", response_model=RunTaskOut)
def create_and_deploy_task(
    payload: DeployTaskCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    scn = db.query(LibScenario).filter(LibScenario.id == payload.scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="所选演练场景不存在")

    task = RunTask(
        task_name=payload.task_name,
        customer_id=payload.customer_id,
        scenario_id=scn.id,
        industry_skin=payload.industry_skin,
        status="deploying",
        progress=5,
        status_message="已加入异步编排队列，准备克隆靶机...",
        created_by=current_user.username,
    )
    db.add(task)
    db.add(
        LogSysAudit(
            user_id=current_user.id,
            username=current_user.username,
            module="Deployments",
            operation=f"发起演练环境部署: {payload.task_name}",
            detail_json=payload.model_dump(),
            ip_addr=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    db.refresh(task)

    background_tasks.add_task(execute_scenario_deployment, task.id, payload.ttl_minutes)
    return RunTaskOut.model_validate(task)


@router.post("/{task_id}/advance-stage", response_model=RunTaskOut)
def advance_scenario_stage(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """综合场景导调分幕推进：触发下一阶段 manual_stage 无害化攻击/告警注入"""
    task = db.query(RunTask).filter(RunTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="演练任务不存在")
    scn = db.query(LibScenario).filter(LibScenario.id == task.scenario_id).first()
    manifest = (scn.manifest_json if scn else {}) or {}

    next_stage = task.current_stage + 1
    stage_injections = [
        inj
        for inj in manifest.get("injections", [])
        if inj.get("stage") == next_stage and inj.get("trigger") == "manual_stage"
    ]
    if not stage_injections:
        raise HTTPException(status_code=400, detail=f"当前已是最后一幕（第 {task.current_stage} 幕），无后续分幕注入动作")

    node_map = {n.node_key: n for n in task.nodes}
    executed_titles = []
    for inj in stage_injections:
        target = node_map.get(inj.get("target_node", ""))
        if target:
            injector_adapter.execute_injection(
                instance_ref=target.instance_ref,
                action_type=inj.get("action_type", ""),
                params=inj.get("params", {}),
                industry_skin=task.industry_skin,
            )
            executed_titles.append(inj.get("title", inj.get("action_type")))

    task.current_stage = next_stage
    task.status_message = f"已推进至第 {next_stage} 幕：{', '.join(executed_titles)}"
    db.add(
        LogDrillRecord(
            task_id=task.id,
            operator_id=current_user.id,
            operator_name=current_user.full_name or current_user.username,
            stage_no=next_stage,
            step_no=1,
            action_type="director_inject",
            action_note=f"导调推进至第 {next_stage} 幕，触发事件：{', '.join(executed_titles)}",
        )
    )
    db.commit()
    db.refresh(task)
    ws_manager.broadcast_sync("stage_advanced", {"task_id": task.id, "stage": next_stage, "msg": task.status_message})
    return RunTaskOut.model_validate(task)


@router.post("/{task_id}/reset", response_model=RunTaskOut)
def reset_task_snapshots(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """一键秒级回滚所有靶机至 clean_init 干净初始快照"""
    task = db.query(RunTask).filter(RunTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="演练任务不存在")

    for node in task.nodes:
        if node.adapter_type in ("pve_lxc", "pve_kvm") and node.instance_ref:
            proxmox_adapter.reset(node.instance_ref, "clean_init")
        elif node.instance_ref:
            docker_adapter.reset(node.instance_ref)
        node.status = "running"

    task.current_stage = 1
    task.status = "running"
    task.status_message = "全部靶机已回滚至初始干净快照"
    db.add(
        LogDrillRecord(
            task_id=task.id,
            operator_id=current_user.id,
            operator_name=current_user.full_name or current_user.username,
            stage_no=1,
            step_no=99,
            action_type="snapshot_reset",
            action_note="执行靶机快照秒级还原，恢复干净初始基线",
        )
    )
    db.commit()
    db.refresh(task)
    return RunTaskOut.model_validate(task)


@router.post("/{task_id}/recover", response_model=RunTaskOut)
def recover_interrupted_task(
    task_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    """断电自愈一键恢复现场：重新拉起异常停止的靶机节点"""
    task = db.query(RunTask).filter(RunTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    for node in task.nodes:
        try:
            if node.adapter_type in ("pve_lxc", "pve_kvm") and node.instance_ref:
                proxmox_adapter.start(node.instance_ref)
            elif node.instance_ref:
                docker_adapter.start(node.instance_ref)
            node.status = "running"
        except Exception:
            pass
    task.status = "running"
    task.status_message = "现场节点已恢复运行"
    db.commit()
    db.refresh(task)
    return RunTaskOut.model_validate(task)


@router.delete("/{task_id}")
def destroy_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """一键销毁演练实例并释放 LVM-Thin 差分空间"""
    task = db.query(RunTask).filter(RunTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="演练任务不存在")

    for node in task.nodes:
        try:
            if node.adapter_type in ("pve_lxc", "pve_kvm") and node.instance_ref:
                proxmox_adapter.destroy(node.instance_ref)
            elif node.instance_ref:
                docker_adapter.destroy(node.instance_ref)
            node.status = "destroyed"
        except Exception:
            pass

    task.status = "finished"
    task.status_message = "环境已销毁回收"
    db.add(
        LogSysAudit(
            user_id=current_user.id,
            username=current_user.username,
            module="Deployments",
            operation=f"销毁回收演练实例 #{task.id} ({task.task_name})",
        )
    )
    db.commit()
    return {"ok": True, "task_id": task_id}


# ==============================================================================
# ETH1 红口客户网络受控接入与三级硬熔断接口
# ==============================================================================

@router.get("/eth1/status")
def get_eth1_and_ports_status(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    ports = network_adapter.get_four_ports_status()
    active_pol = (
        db.query(RunNetPolicy)
        .filter(RunNetPolicy.is_active.is_(True))
        .order_by(RunNetPolicy.id.desc())
        .first()
    )
    remaining_seconds = 0
    if active_pol and active_pol.ttl_expire_at:
        remaining_seconds = max(0, int((active_pol.ttl_expire_at - datetime.now()).total_seconds()))

    return {
        "ports": ports,
        "eth1_unlocked": bool(active_pol and remaining_seconds > 0),
        "remaining_seconds": remaining_seconds,
        "active_policy": {
            "id": active_pol.id,
            "auth_doc_no": active_pol.auth_doc_no,
            "vlan_id": active_pol.vlan_id,
            "src_ip": active_pol.src_ip,
            "whitelist_targets": active_pol.whitelist_targets_json,
            "rate_limit_mbps": active_pol.rate_limit_mbps,
            "ttl_expire_at": active_pol.ttl_expire_at.isoformat() if active_pol.ttl_expire_at else None,
        }
        if active_pol
        else None,
    }


@router.post("/eth1/unlock")
def unlock_eth1_with_whitelist(
    payload: Eth1UnlockRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """先下发宿主机 nftables 白名单 + tc 端口限流，再启用 ETH1 (nic1) 受控口"""
    targets_dump = [t.model_dump() for t in payload.whitelist_targets]
    hw_res = network_adapter.apply_eth1_whitelist_and_unlock(
        src_ip_cidr=payload.src_ip,
        whitelist_targets=targets_dump,
        rate_limit_mbps=payload.rate_limit_mbps,
        vlan_id=payload.vlan_id,
    )

    # 先将旧策略失效
    for old in db.query(RunNetPolicy).filter(RunNetPolicy.is_active.is_(True)).all():
        old.is_active = False

    expire_at = datetime.now() + timedelta(minutes=payload.ttl_minutes)
    pol = RunNetPolicy(
        task_id=payload.task_id,
        nic_name=hw_res["nic"],
        auth_doc_no=payload.auth_doc_no,
        vlan_id=payload.vlan_id,
        src_ip=hw_res["src_ip"],
        whitelist_targets_json=targets_dump,
        rate_limit_mbps=payload.rate_limit_mbps,
        ttl_minutes=payload.ttl_minutes,
        ttl_expire_at=expire_at,
        is_active=True,
    )
    db.add(pol)
    db.add(
        LogSysAudit(
            user_id=current_user.id,
            username=current_user.username,
            module="NetworkGuard",
            operation="授权解锁ETH1红口并下发内核白名单",
            risk_level="critical",
            detail_json={**payload.model_dump(), "hw_result": hw_res},
            ip_addr=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    ws_manager.broadcast_sync(
        "eth1_unlocked",
        {"src_ip": hw_res["src_ip"], "ttl_minutes": payload.ttl_minutes, "targets": len(targets_dump)},
    )
    return {"ok": True, "policy_id": pol.id, "expire_at": expire_at.isoformat(), "hardware": hw_res}


@router.post("/eth1/kill-switch")
def emergency_kill_switch(
    request: Request,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """顶部常驻红色“紧急熔断断网”高优接口：不走队列，毫秒级物理关闭 nic1 并清空转发规则"""
    cutoff = network_adapter.emergency_cutoff()
    for pol in db.query(RunNetPolicy).filter(RunNetPolicy.is_active.is_(True)).all():
        pol.is_active = False

    db.add(
        LogSysAudit(
            user_id=current_user.id,
            username=current_user.username,
            module="NetworkGuard",
            operation="手动触发ETH1紧急物理硬熔断(Kill Switch)",
            risk_level="critical",
            detail_json=cutoff,
            ip_addr=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    ws_manager.broadcast_sync(
        "eth1_cutoff",
        {"reason": "manual_kill_switch", "operator": current_user.username, "message": "已执行毫秒级物理断口熔断！"},
    )
    return {"ok": True, "cutoff": cutoff}
