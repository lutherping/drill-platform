from datetime import datetime, timedelta
from typing import Any

from app.adapters.docker_adapter import docker_adapter
from app.adapters.guac_adapter import guac_adapter
from app.adapters.injector_adapter import injector_adapter
from app.adapters.proxmox_adapter import proxmox_adapter
from app.core.database import SessionLocal
from app.core.ws_manager import ws_manager
from app.models.entities import LibScenario, LogDrillRecord, RunNode, RunTask


def execute_scenario_deployment(task_id: int, ttl_minutes: int = 120) -> None:
    """
    多节点拓扑按序异步拉起引擎（支持 Celery Worker 或 FastAPI BackgroundTasks 双模执行）：
    1. 解析 Scenario Manifest JSON 中的 networks、nodes、on_boot injections
    2. 创建盒内隔离 SDN 网桥 (vmbr10+)
    3. 调用 ProxmoxAdapter (LVM-Thin Linked Clone) / DockerAdapter 秒级拉起靶机
    4. 签发 Guacamole 零客户端免密令牌与录屏路径
    5. 自动执行 on_boot 阶段无害化场景注入与行业换皮
    6. 通过 WebSocket 实时广播部署进度百分比
    """
    db = SessionLocal()
    try:
        task = db.query(RunTask).filter(RunTask.id == task_id).first()
        if not task:
            return
        scenario = db.query(LibScenario).filter(LibScenario.id == task.scenario_id).first()
        if not scenario:
            task.status = "error"
            task.status_message = "关联场景不存在"
            db.commit()
            return

        manifest: dict[str, Any] = scenario.manifest_json or {}
        networks = manifest.get("networks", [])
        nodes_spec = manifest.get("nodes", [])
        injections = manifest.get("injections", [])

        task.status = "deploying"
        task.progress = 10
        task.status_message = "正在初始化盒内 SDN 隔离交换机..."
        db.commit()
        ws_manager.broadcast_sync("deploy_progress", {"task_id": task.id, "progress": 10, "msg": task.status_message})

        # Step 1: 创建隔离网桥
        for net in networks:
            br = net.get("bridge", "vmbr10")
            if net.get("isolated", True):
                proxmox_adapter.ensure_isolated_bridge(br)

        # Step 2: 按序拉起靶机节点
        total_nodes = max(len(nodes_spec), 1)
        node_key_map: dict[str, RunNode] = {}

        for idx, nspec in enumerate(nodes_spec):
            node_name = nspec.get("name", f"靶机节点-{idx+1}")
            adapter_type = nspec.get("adapter", "pve_lxc")
            task.progress = 20 + int((idx / total_nodes) * 50)
            task.status_message = f"正在秒级克隆拉起节点 [{node_name}]..."
            db.commit()
            ws_manager.broadcast_sync(
                "deploy_progress",
                {"task_id": task.id, "progress": task.progress, "msg": task.status_message},
            )

            hostname = f"t{task.id}-{nspec.get('key', f'n{idx+1}')}"
            deploy_payload = {**nspec, "hostname": hostname}

            if adapter_type in ("pve_lxc", "pve_kvm"):
                res = proxmox_adapter.deploy(deploy_payload)
            else:
                res = docker_adapter.deploy(deploy_payload)

            creds = nspec.get("credentials", {"username": "root", "password": "drill@123"})
            protocol = nspec.get("protocol", "ssh")
            port = int(nspec.get("port", 22))
            ip_addr = res.get("internal_ip", nspec.get("ip", "").split("/")[0])

            run_node = RunNode(
                task_id=task.id,
                node_key=nspec.get("key", f"node-{idx+1}"),
                node_name=node_name,
                role=nspec.get("role", "victim"),
                adapter_type=adapter_type,
                instance_ref=res.get("instance_ref", ""),
                bridge_name=nspec.get("bridge", "vmbr10"),
                internal_ip=ip_addr,
                protocol=protocol,
                port=port,
                credentials_json=creds,
                status=res.get("status", "running"),
            )
            db.add(run_node)
            db.flush()

            token_info = guac_adapter.issue_node_token(
                task_id=task.id,
                node_id=run_node.id,
                hostname=ip_addr or "127.0.0.1",
                protocol=protocol,
                port=port,
                username=creds.get("username", "root"),
                password=creds.get("password", "drill@123"),
            )
            run_node.guac_token = token_info["token"]
            node_key_map[run_node.node_key] = run_node
            db.commit()

        # Step 3: 执行 on_boot 开机自动现场布置与行业皮肤替换
        task.progress = 80
        task.status_message = f"正在布置初始案发现场并注入 [{task.industry_skin}] 行业皮肤..."
        db.commit()
        ws_manager.broadcast_sync("deploy_progress", {"task_id": task.id, "progress": 80, "msg": task.status_message})

        for inj in injections:
            if inj.get("trigger") == "on_boot":
                target_node = node_key_map.get(inj.get("target_node", ""))
                if target_node:
                    injector_adapter.execute_injection(
                        instance_ref=target_node.instance_ref,
                        action_type=inj.get("action_type", "skin_apply"),
                        params=inj.get("params", {}),
                        industry_skin=task.industry_skin,
                    )

        task.status = "running"
        task.progress = 100
        task.current_stage = 1
        task.expire_at = datetime.now() + timedelta(minutes=ttl_minutes)
        task.status_message = "演练靶场环境就绪，零客户端工作台已激活"
        db.add(
            LogDrillRecord(
                task_id=task.id,
                operator_name="系统编排引擎",
                stage_no=1,
                step_no=0,
                action_type="deploy",
                action_note=f"成功拉起场景《{scenario.title}》（皮肤：{task.industry_skin}），共 {len(node_key_map)} 个隔离靶机节点。",
            )
        )
        db.commit()
        ws_manager.broadcast_sync("deploy_progress", {"task_id": task.id, "progress": 100, "msg": task.status_message, "status": "running"})
    except Exception as exc:
        db.rollback()
        err_task = db.query(RunTask).filter(RunTask.id == task_id).first()
        if err_task:
            err_task.status = "error"
            err_task.status_message = f"部署异常: {exc}"
            db.commit()
        ws_manager.broadcast_sync("deploy_progress", {"task_id": task_id, "progress": 0, "msg": str(exc), "status": "error"})
    finally:
        db.close()
