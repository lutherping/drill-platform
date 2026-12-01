import asyncio
from datetime import datetime

from app.adapters.docker_adapter import docker_adapter
from app.adapters.network_adapter import network_adapter
from app.adapters.proxmox_adapter import proxmox_adapter
from app.core.database import SessionLocal
from app.core.ws_manager import ws_manager
from app.models.entities import LogSysAudit, RunNetPolicy, RunTask


def run_watchdog_tick() -> None:
    """
    守护巡检心跳（每 10 秒执行一次）：
    1. 巡检 ETH1 红口授权 TTL 倒计时，一旦到期未续期立即物理关闭 nic1 并清空 nftables 白名单！
    2. 巡检演练任务实例 expire_at，超时自动销毁回收 LVM-Thin 差分空间。
    """
    now = datetime.now()
    db = SessionLocal()
    try:
        # 1. 红口 TTL 到期强制断网看门狗
        active_policies = db.query(RunNetPolicy).filter(RunNetPolicy.is_active.is_(True)).all()
        for pol in active_policies:
            if pol.ttl_expire_at and pol.ttl_expire_at <= now:
                cutoff_res = network_adapter.emergency_cutoff()
                pol.is_active = False
                db.add(
                    LogSysAudit(
                        username="watchdog",
                        module="NetworkGuard",
                        operation="ETH1红口倒计时到期自动物理熔断",
                        risk_level="critical",
                        detail_json={"policy_id": pol.id, "cutoff": cutoff_res},
                    )
                )
                db.commit()
                ws_manager.broadcast_sync(
                    "eth1_cutoff",
                    {"reason": "ttl_expired", "policy_id": pol.id, "message": "ETH1 受控口授权倒计时已到，已自动物理断网！"},
                )

        # 2. 演练实例超时回收 (GC)
        expired_tasks = (
            db.query(RunTask)
            .filter(RunTask.status == "running", RunTask.expire_at.isnot(None), RunTask.expire_at <= now)
            .all()
        )
        for task in expired_tasks:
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
            task.status_message = "演练时长到期，看门狗已自动回收靶机资源"
            db.commit()
            ws_manager.broadcast_sync(
                "task_gc",
                {"task_id": task.id, "message": f"任务 [{task.task_name}] 已到期自动销毁回收"},
            )
    except Exception:
        db.rollback()
    finally:
        db.close()


async def watchdog_background_loop() -> None:
    """内置异步 10 秒巡检协程（确保单容器部署不额外起 Celery Beat 时看门狗依然 100% 生效）"""
    while True:
        await asyncio.sleep(10)
        await asyncio.to_thread(run_watchdog_tick)
