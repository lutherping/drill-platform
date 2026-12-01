from concurrent.futures import ThreadPoolExecutor
import re
import threading
import time
from typing import Any
import paramiko
import urllib3
from proxmoxer import ProxmoxAPI

from app.adapters.base import BaseAdapter
from app.core.config import get_settings

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
settings = get_settings()


class ProxmoxAdapter(BaseAdapter):
    """
    基于 proxmoxer + SSH 封装 PVE 9.x KVM/LXC 秒级链接克隆（Linked Clone）、
    盒内隔离 SDN 网桥 (vmbr10+)、快照管理与宿主机遥测监控。
    保护铁律：绝不停止或销毁 VMID 100 (drill-platform 底座容器) 及 >=9000 的只读母版模板。
    """

    PROTECTED_VMIDS = {100}

    def __init__(self) -> None:
        self._api_lock = threading.Lock()
        self._cached_api: ProxmoxAPI | None = None
        self._cached_api_ts: float = 0.0
        self._overview_cache: dict[str, Any] | None = None
        self._overview_cache_ts: float = 0.0

    def invalidate_cache(self) -> None:
        self._overview_cache = None
        self._overview_cache_ts = 0.0

    def _get_api(self, force_new: bool = False) -> ProxmoxAPI:
        now = time.monotonic()
        if not force_new and self._cached_api is not None and (now - self._cached_api_ts) < 900:
            return self._cached_api
        with self._api_lock:
            now = time.monotonic()
            if not force_new and self._cached_api is not None and (now - self._cached_api_ts) < 900:
                return self._cached_api
            if settings.PVE_TOKEN_NAME and settings.PVE_TOKEN_VALUE:
                api = ProxmoxAPI(
                    settings.PVE_HOST,
                    port=settings.PVE_PORT,
                    user=settings.PVE_USER,
                    token_name=settings.PVE_TOKEN_NAME,
                    token_value=settings.PVE_TOKEN_VALUE,
                    verify_ssl=settings.PVE_VERIFY_SSL,
                    timeout=15,
                )
            else:
                api = ProxmoxAPI(
                    settings.PVE_HOST,
                    port=settings.PVE_PORT,
                    user=settings.PVE_USER,
                    password=settings.PVE_PASSWORD,
                    verify_ssl=settings.PVE_VERIFY_SSL,
                    timeout=15,
                )
            self._cached_api = api
            self._cached_api_ts = now
            return api

    def exec_host_ssh(self, command: str, timeout: int = 20) -> tuple[int, str, str]:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(
            settings.PVE_HOST,
            port=settings.PVE_SSH_PORT,
            username=settings.PVE_SSH_USER,
            password=settings.PVE_SSH_PASSWORD,
            timeout=8,
        )
        try:
            _, stdout, stderr = client.exec_command(command, timeout=timeout)
            rc = stdout.channel.recv_exit_status()
            return (
                rc,
                stdout.read().decode("utf-8", errors="replace").strip(),
                stderr.read().decode("utf-8", errors="replace").strip(),
            )
        finally:
            client.close()

    def ensure_isolated_bridge(self, bridge_name: str) -> bool:
        """动态创建纯盒内隔离交换机（如 vmbr10+），不绑定任何物理网卡，防止高危流量逃逸"""
        if not bridge_name.startswith("vmbr") or bridge_name in {"vmbr0", "vmbr1", "vmbr2", "vmbr3"}:
            return True
        cmd = (
            f"if ! ip link show {bridge_name} >/dev/null 2>&1; then "
            f"ip link add name {bridge_name} type bridge && ip link set {bridge_name} up; "
            f"else ip link set {bridge_name} up; fi"
        )
        rc, _, _ = self.exec_host_ssh(cmd)
        return rc == 0

    def _allocate_vmid(self, api: ProxmoxAPI) -> int:
        resources = api.cluster.resources.get(type="vm")
        used_ids = {int(r["vmid"]) for r in resources if "vmid" in r}
        for candidate in range(200, 8999):
            if candidate not in used_ids and candidate not in self.PROTECTED_VMIDS:
                return candidate
        raise RuntimeError("PVE 动态靶机池 VMID 已耗尽")

    def deploy(self, spec: dict[str, Any]) -> dict[str, Any]:
        """
        支持两种模式：
        1. Linked Clone (template_ref 为数字模板 VMID，如 '9001') -> 3秒 LVM-Thin 链接克隆
        2. LXC Archive 快速创建 (template_ref 为 vztmpl 路径，如 'local:vztmpl/debian-12-standard_12.12-1_amd64.tar.zst')
        """
        adapter_kind = spec.get("adapter", "pve_lxc")
        template_ref = str(spec.get("template_ref", "9001"))
        bridge = spec.get("bridge", "vmbr10")
        ip_cidr = spec.get("ip", "172.16.10.11/24")
        if ip_cidr and "/" not in ip_cidr:
            ip_cidr = f"{ip_cidr}/24"
        hostname = spec.get("hostname", f"drill-node-{int(time.time()) % 10000}")
        cores = int(spec.get("cpu", 2))
        memory = int(spec.get("memory_mb", 1024))

        self.ensure_isolated_bridge(bridge)
        api = self._get_api()
        node = api.nodes(settings.PVE_NODE)
        new_vmid = self._allocate_vmid(api)

        if template_ref.isdigit():
            src_vmid = int(template_ref)
            if adapter_kind == "pve_kvm":
                node.qemu(src_vmid).clone.post(
                    newid=new_vmid,
                    name=hostname,
                    full=0,  # Linked Clone on LVM-Thin!
                )
                time.sleep(2)
                node.qemu(new_vmid).config.put(
                    cores=cores,
                    memory=memory,
                    net0=f"virtio,bridge={bridge}",
                )
                node.qemu(new_vmid).snapshot.post(snapname="clean_init", description="Initial drill clean state")
                node.qemu(new_vmid).status.start.post()
                instance_ref = f"qemu:{new_vmid}"
            else:
                node.lxc(src_vmid).clone.post(
                    newid=new_vmid,
                    hostname=hostname,
                    full=0,  # Linked Clone on LVM-Thin!
                )
                time.sleep(2)
                node.lxc(new_vmid).config.put(
                    cores=cores,
                    memory=memory,
                    features="nesting=1",
                    net0=f"name=eth0,bridge={bridge},ip={ip_cidr},type=veth",
                )
                node.lxc(new_vmid).snapshot.post(snapname="clean_init", description="Initial drill clean state")
                node.lxc(new_vmid).status.start.post()
                instance_ref = f"lxc:{new_vmid}"
        else:
            # 直接从本地预置 vztmpl 创建 LXC 靶机
            password = spec.get("credentials", {}).get("password", "drill@123")
            node.lxc.post(
                vmid=new_vmid,
                ostemplate=template_ref,
                hostname=hostname,
                storage=settings.PVE_STORAGE_LVM,
                rootfs=f"{settings.PVE_STORAGE_LVM}:8",
                cores=cores,
                memory=memory,
                swap=512,
                password=password,
                unprivileged=1,
                net0=f"name=eth0,bridge={bridge},ip={ip_cidr},type=veth",
                start=1,
            )
            time.sleep(3)
            try:
                node.lxc(new_vmid).snapshot.post(snapname="clean_init", description="Initial drill clean state")
            except Exception:
                pass
            instance_ref = f"lxc:{new_vmid}"

        return {
            "instance_ref": instance_ref,
            "vmid": new_vmid,
            "internal_ip": ip_cidr.split("/")[0],
            "status": "running",
        }

    def _parse_ref(self, instance_ref: str) -> tuple[str, int]:
        if ":" in instance_ref:
            kind, raw = instance_ref.split(":", 1)
            return kind, int(raw)
        return "lxc", int(instance_ref)

    def _guard_vmid(self, vmid: int) -> None:
        if vmid in self.PROTECTED_VMIDS or vmid >= 9000:
            raise PermissionError(f"安全拦截：禁止修改受保护底座或只读母版模板 (VMID={vmid})")

    def start(self, instance_ref: str) -> bool:
        kind, vmid = self._parse_ref(instance_ref)
        self._guard_vmid(vmid)
        node = self._get_api().nodes(settings.PVE_NODE)
        target = node.qemu(vmid) if kind == "qemu" else node.lxc(vmid)
        target.status.start.post()
        return True

    def stop(self, instance_ref: str) -> bool:
        kind, vmid = self._parse_ref(instance_ref)
        self._guard_vmid(vmid)
        node = self._get_api().nodes(settings.PVE_NODE)
        target = node.qemu(vmid) if kind == "qemu" else node.lxc(vmid)
        target.status.stop.post()
        return True

    def reset(self, instance_ref: str, snapshot_name: str = "clean_init") -> bool:
        kind, vmid = self._parse_ref(instance_ref)
        self._guard_vmid(vmid)
        node = self._get_api().nodes(settings.PVE_NODE)
        target = node.qemu(vmid) if kind == "qemu" else node.lxc(vmid)
        target.snapshot(snapshot_name).rollback.post()
        time.sleep(1)
        target.status.start.post()
        return True

    def destroy(self, instance_ref: str) -> bool:
        kind, vmid = self._parse_ref(instance_ref)
        self._guard_vmid(vmid)
        node = self._get_api().nodes(settings.PVE_NODE)
        target = node.qemu(vmid) if kind == "qemu" else node.lxc(vmid)
        try:
            target.status.stop.post()
            time.sleep(2)
        except Exception:
            pass
        target.delete(purge=1, **{"destroy-unreferenced-disks": 1})
        return True

    def status(self, instance_ref: str) -> dict[str, Any]:
        kind, vmid = self._parse_ref(instance_ref)
        node = self._get_api().nodes(settings.PVE_NODE)
        target = node.qemu(vmid) if kind == "qemu" else node.lxc(vmid)
        return target.status.current.get()

    def wait_task(self, upid: str | None, timeout: int = 90) -> bool:
        """等待 PVE 异步任务 (rollback / start / stop 等 UPID) 执行结束，防止并发锁冲突"""
        if not upid or not isinstance(upid, str) or not upid.startswith("UPID:"):
            return True
        api = self._get_api()
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                st = api.nodes(settings.PVE_NODE).tasks(upid).status.get()
                if st.get("status") == "stopped":
                    return st.get("exitstatus") == "OK"
            except Exception:
                pass
            time.sleep(0.8)
        return False

    def get_host_overview(self, force_refresh: bool = False) -> dict[str, Any]:
        """获取 PVE 宿主机 CPU、内存、LVM-Thin 存储池及全部虚机/容器实时遥测（并发采集 + 秒级缓存）"""
        now = time.monotonic()
        if not force_refresh and self._overview_cache is not None and (now - self._overview_cache_ts) < 6.0:
            return self._overview_cache
        try:
            api = self._get_api()
            pnode = api.nodes(settings.PVE_NODE)
            node_status = pnode.status.get()
            storages = pnode.storage.get()
            vms = api.cluster.resources.get(type="vm")
            mem = node_status.get("memory", {})
            cpu_usage = round(float(node_status.get("cpu", 0.0)) * 100, 1)

            sorted_vms = sorted(vms, key=lambda x: x.get("vmid", 0))

            def fetch_one_vm(v: dict[str, Any]) -> dict[str, Any]:
                vid = int(v.get("vmid", 0))
                gtype = v.get("type", "qemu")
                desc = ""
                ostype = ""
                nics_list: list[dict[str, str]] = []
                snaps_list: list[dict[str, Any]] = []
                try:
                    guest_api = pnode.lxc(vid) if gtype == "lxc" else pnode.qemu(vid)
                    cfg = guest_api.config.get()
                    desc = str(cfg.get("description") or "").strip()
                    ostype = str(cfg.get("ostype") or "")
                    for nk in sorted((k for k in cfg.keys() if re.fullmatch(r"net\d+", k)), key=lambda s: int(s[3:])):
                        nv = str(cfg.get(nk, ""))
                        m_br = re.search(r"bridge=([^,\s]+)", nv)
                        nics_list.append({"iface": nk, "bridge": m_br.group(1) if m_br else "unknown"})
                    raw_snaps = guest_api.snapshot.get()
                    for sn in sorted(
                        (s for s in raw_snaps if s.get("name") and s.get("name") != "current"),
                        key=lambda x: int(x.get("snaptime") or 0),
                    ):
                        snaps_list.append(
                            {
                                "name": sn.get("name", ""),
                                "description": str(sn.get("description") or "").strip(),
                                "snaptime": int(sn.get("snaptime") or 0),
                                "has_vmstate": bool(sn.get("vmstate")),
                            }
                        )
                except Exception:
                    pass
                return {
                    "vmid": vid,
                    "name": v.get("name") or f"{gtype}-{vid}",
                    "type": gtype,
                    "ostype": ostype,
                    "status": v.get("status"),
                    "template": bool(v.get("template", 0)),
                    "mem_mb": round(v.get("maxmem", 0) / (1024**2)),
                    "cpus": v.get("maxcpu", 0),
                    "description": desc,
                    "nics": nics_list,
                    "snapshots": snaps_list,
                }

            with ThreadPoolExecutor(max_workers=6) as pool:
                enriched_instances = list(pool.map(fetch_one_vm, sorted_vms))

            res = {
                "online": True,
                "node": settings.PVE_NODE,
                "host": settings.PVE_HOST,
                "pve_version": node_status.get("pveversion", "PVE 9.x"),
                "kernel": node_status.get("kversion", ""),
                "uptime_seconds": node_status.get("uptime", 0),
                "cpu_percent": cpu_usage,
                "cpu_cores": node_status.get("cpuinfo", {}).get("cpus", 12),
                "cpu_model": node_status.get("cpuinfo", {}).get("model", "Intel Core i5-12450H"),
                "mem_total_gb": round(mem.get("total", 0) / (1024**3), 2),
                "mem_used_gb": round(mem.get("used", 0) / (1024**3), 2),
                "mem_free_gb": round(mem.get("free", 0) / (1024**3), 2),
                "ksm_shared_mb": round(node_status.get("ksm", {}).get("shared", 0) / (1024**2), 1),
                "storages": [
                    {
                        "storage": s.get("storage"),
                        "type": s.get("type"),
                        "total_gb": round(s.get("total", 0) / (1024**3), 2),
                        "used_gb": round(s.get("used", 0) / (1024**3), 2),
                        "avail_gb": round(s.get("avail", 0) / (1024**3), 2),
                    }
                    for s in storages
                ],
                "instances": enriched_instances,
            }
            self._overview_cache = res
            self._overview_cache_ts = time.monotonic()
            return res
        except Exception as exc:
            return {
                "online": False,
                "node": settings.PVE_NODE,
                "host": settings.PVE_HOST,
                "error": str(exc),
                "storages": [],
                "instances": [],
            }

    def safe_shutdown_host(self) -> dict[str, Any]:
        """一键安全关机：先优雅停止非保护运行靶机，断网红口，再向 PVE 下发关机指令"""
        rc, out, err = self.exec_host_ssh(
            f"ip link set {settings.NIC_RED_CONTROL} down 2>/dev/null || true ; "
            "nft delete table inet drill_eth1_guard 2>/dev/null || true ; "
            "nohup bash -c 'sleep 2 && shutdown -h now' >/dev/null 2>&1 &"
        )
        return {"ok": rc == 0, "stdout": out, "stderr": err}


proxmox_adapter = ProxmoxAdapter()
