from datetime import datetime
from typing import Any
from sqlalchemy.orm import Session

from app.adapters.network_adapter import network_adapter
from app.adapters.proxmox_adapter import proxmox_adapter
from app.models.entities import LogSysAudit, RunNetPolicy, RunTask

# 全局缓存最近一次开机自检结果，供前端态势大盘展示
LAST_BOOT_CHECK: dict[str, Any] = {
    "checked_at": None,
    "eth1_safe_reset": False,
    "interrupted_tasks": [],
    "pve_online": False,
}


def run_boot_self_check(db: Session) -> dict[str, Any]:
    """
    便携防断电自愈（BootCheck）：
    1. 开机自动重置 ETH1 (nic1) 为安全物理断开状态，清空残留防火墙转发规则与失效策略。
    2. 扫描数据库中因意外拔电卡在 deploying / running 的实例，比对 PVE 实际运行态并标记提醒。
    """
    cutoff_res = network_adapter.emergency_cutoff()

    # 将数据库中残留激活的红口策略全部置为失效
    active_policies = db.query(RunNetPolicy).filter(RunNetPolicy.is_active.is_(True)).all()
    for pol in active_policies:
        pol.is_active = False

    host_overview = proxmox_adapter.get_host_overview()
    pve_online = bool(host_overview.get("online"))
    running_vmids = {
        f"{inst['type']}:{inst['vmid']}"
        for inst in host_overview.get("instances", [])
        if inst.get("status") == "running"
    }

    interrupted: list[dict[str, Any]] = []
    active_tasks = db.query(RunTask).filter(RunTask.status.in_(["deploying", "running"])).all()
    for task in active_tasks:
        if task.status == "deploying":
            task.status = "interrupted"
            task.status_message = "检测到异常断电或服务重启，部署中断，请一键恢复或清理残留实例"
            interrupted.append({"task_id": task.id, "task_name": task.task_name, "reason": "deploying_interrupted"})
        elif pve_online:
            missing_nodes = [
                n.node_name
                for n in task.nodes
                if n.instance_ref.startswith(("lxc:", "qemu:")) and n.instance_ref not in running_vmids
            ]
            if missing_nodes:
                task.status = "interrupted"
                task.status_message = f"靶机节点未运行 ({', '.join(missing_nodes)})，可一键拉起恢复或销毁"
                interrupted.append({"task_id": task.id, "task_name": task.task_name, "reason": "nodes_stopped"})

    db.add(
        LogSysAudit(
            username="system",
            module="BootCheck",
            operation="开机防断电安全自检与红口重置",
            risk_level="high",
            detail_json={
                "eth1_cutoff": cutoff_res,
                "pve_online": pve_online,
                "interrupted_count": len(interrupted),
            },
        )
    )
    db.commit()

    LAST_BOOT_CHECK.update(
        {
            "checked_at": datetime.now().isoformat(),
            "eth1_safe_reset": bool(cutoff_res.get("ok")),
            "interrupted_tasks": interrupted,
            "pve_online": pve_online,
        }
    )
    return LAST_BOOT_CHECK
