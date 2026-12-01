from concurrent.futures import ThreadPoolExecutor
import copy
import ipaddress
import json
import re
import shlex
import time
from pathlib import Path
from typing import Any
import docker

from app.adapters.proxmox_adapter import proxmox_adapter
from app.core.config import get_settings

settings = get_settings()


class RangeEngine:
    """
    实战演练靶场核心控制器（一机多快照 + 4物理网口/仅主机内网口调度架构）：
    - 口1 (vmbr0): 管理口 (3.3.3.0/24)
    - 口2 (vmbr1): 演练静态地址口
    - 口3 (vmbr2): 演练动态地址口 (DHCP)
    - 口4 (vmbr3): 靶机临时上网配置口（支持一键热插拔第4块网卡）
    - 仅主机口 (vmbr10): 综合场景内网横向移动纯内部隔离交换网桥 (Host-Only)
    """

    PROTECTED_VMIDS = {100}

    def __init__(self) -> None:
        self._inv_cache: dict[str, Any] | None = None
        self._inv_cache_ts: float = 0.0

    def invalidate_inventory_cache(self) -> None:
        self._inv_cache = None
        self._inv_cache_ts = 0.0
        proxmox_adapter.invalidate_cache()

    def list_pve_and_docker_inventory(self, force_refresh: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        if not force_refresh and self._inv_cache is not None and (now - self._inv_cache_ts) < 8.0:
            return self._inv_cache

        with ThreadPoolExecutor(max_workers=4) as pool:
            f_host = pool.submit(proxmox_adapter.get_host_overview, force_refresh)
            f_bridges = pool.submit(self._list_pve_bridges)
            f_imgs = pool.submit(self._list_docker_images)
            f_cnts = pool.submit(self._list_docker_containers)
            host = copy.deepcopy(f_host.result())
            bridges = f_bridges.result()
            docker_images = f_imgs.result()
            docker_containers = f_cnts.result()

        instances = host.get("instances") or []
        host["connected"] = bool(host.get("online"))
        host["vms"] = [
            {**x, "name": x.get("name") or f"vm-{x.get('vmid')}"}
            for x in instances
            if x.get("type") == "qemu"
        ]
        host["containers"] = [
            {**x, "name": x.get("name") or f"ct-{x.get('vmid')}"}
            for x in instances
            if x.get("type") == "lxc"
        ]
        res = {
            "pve": host,
            "bridges": bridges,
            "docker_images": docker_images,
            "docker_containers": docker_containers,
        }
        self._inv_cache = res
        self._inv_cache_ts = time.monotonic()
        return res

    def _list_pve_bridges(self) -> list[dict[str, Any]]:
        role_desc = {
            "vmbr0": "第1口 · 平台管理口 (内部管控专网 3.3.3.0/24 · 保持不变)",
            "vmbr1": "第2口 · 客户网演练口 (接入客户网络 · 支持自动获取 DHCP 或手动设置静态 IP)",
            "vmbr2": "第3口 · 攻击人员专口 (内置 DHCP 10.10.30.0/24 · 攻击终端网线直连靶机)",
            "vmbr3": "第4口 · 应急处置专口 (内置 DHCP 10.10.40.0/24 · 靶机业务断网后仍可连入应急)",
            "vmbr10": "仅主机虚拟网桥 (Host-Only 172.16.10.0/24 · 综合场景横向隔离内网)",
        }
        try:
            nets = proxmox_adapter._get_api().nodes(settings.PVE_NODE).network.get()
            items = []
            for n in sorted(nets, key=lambda x: str(x.get("iface", ""))):
                bname = str(n.get("iface", ""))
                if not bname.startswith("vmbr") or bname in {"vmbr11", "vmbr12", "vmbr13"}:
                    continue
                cidr = str(n.get("cidr") or n.get("address") or "").strip()
                bips = [cidr] if cidr else []
                if bname == "vmbr10" and not bips:
                    bips = ["172.16.10.0/24 (纯内部仅主机通信)"]
                items.append(
                    {
                        "bridge": bname,
                        "state": "UP" if n.get("active") else "READY",
                        "ips": bips,
                        "description": role_desc.get(bname, "仅主机隔离虚拟网桥"),
                    }
                )
            if items:
                if not any(b["bridge"] == "vmbr10" for b in items):
                    items.append(
                        {
                            "bridge": "vmbr10",
                            "state": "HOST-ONLY",
                            "ips": ["172.16.10.0/24 (纯内部仅主机通信)"],
                            "description": role_desc["vmbr10"],
                        }
                    )
                return items
        except Exception:
            pass
        try:
            rc, out, _ = proxmox_adapter.exec_host_ssh("ip -br addr show type bridge", timeout=8)
            if rc != 0:
                raise RuntimeError()
            items = []
            for line in out.splitlines():
                parts = line.split()
                if not parts:
                    continue
                bname = parts[0]
                if not bname.startswith("vmbr") or bname in {"vmbr11", "vmbr12", "vmbr13"}:
                    continue
                bstate = parts[1] if len(parts) > 1 else "UNKNOWN"
                bips = [p for p in parts[2:] if not p.startswith("fe80")]
                items.append(
                    {
                        "bridge": bname,
                        "state": bstate,
                        "ips": bips,
                        "description": role_desc.get(bname, "仅主机隔离虚拟网桥"),
                    }
                )
            if not any(b["bridge"] == "vmbr10" for b in items):
                items.append(
                    {
                        "bridge": "vmbr10",
                        "state": "HOST-ONLY",
                        "ips": ["172.16.10.0/24 (纯内部仅主机通信)"],
                        "description": role_desc["vmbr10"],
                    }
                )
            return items
        except Exception:
            return [{"bridge": k, "state": "READY", "ips": [], "description": v} for k, v in role_desc.items()]

    def list_vm_info_and_snapshots(self, vmid: int, engine: str = "pve_qemu") -> dict[str, Any]:
        """实时查询指定 PVE 靶机的所有快照列表及第4口临时上网网卡挂载状态"""
        api = proxmox_adapter._get_api()
        pnode = api.nodes(settings.PVE_NODE)
        target = pnode.lxc(vmid) if engine == "pve_lxc" else pnode.qemu(vmid)
        cfg = target.config.get()
        st = target.status.current.get().get("status", "stopped")
        raw_snaps = target.snapshot.get()
        snaps = [
            {
                "name": s.get("name"),
                "description": s.get("description") or "",
                "snaptime": s.get("snaptime") or 0,
            }
            for s in raw_snaps
            if s.get("name") and s.get("name") != "current"
        ]
        snaps.sort(key=lambda x: x["snaptime"])
        has_net3 = "net3" in cfg and "vmbr3" in str(cfg.get("net3", ""))
        return {
            "vmid": vmid,
            "name": cfg.get("name") or cfg.get("hostname") or f"VM-{vmid}",
            "status": st,
            "ostype": cfg.get("ostype", ""),
            "has_temp_internet_nic": has_net3,
            "snapshots": snaps,
        }

    def capture_vm_snapshot(self, vmid: int, snap_name: str, description: str = "", engine: str = "pve_qemu") -> dict[str, Any]:
        """将靶机当前状态直接保存/更新为指定名称的 PVE 快照（一机多场景制作神器）"""
        if vmid in self.PROTECTED_VMIDS:
            raise PermissionError("禁止对平台容器执行此操作")
        safe_snap = re.sub(r"[^a-zA-Z0-9_-]", "_", snap_name.strip())
        if not safe_snap or safe_snap.lower() == "current":
            raise ValueError("快照名无效（请使用英文、数字、下划线，例如 snap_ransomware）")

        api = proxmox_adapter._get_api()
        pnode = api.nodes(settings.PVE_NODE)
        target = pnode.lxc(vmid) if engine == "pve_lxc" else pnode.qemu(vmid)
        existing = {s.get("name") for s in target.snapshot.get()}
        if safe_snap in existing:
            target.snapshot(safe_snap).delete()
            time.sleep(2)
        target.snapshot.post(snapname=safe_snap, description=description or f"Scenario snapshot {safe_snap}")
        time.sleep(2)
        self.invalidate_inventory_cache()
        return self.list_vm_info_and_snapshots(vmid, engine)

    def toggle_temp_internet_nic(self, vmid: int, enable: bool) -> dict[str, Any]:
        """一键为靶机挂载或卸载第4口(vmbr3)临时上网网卡，方便搭建环境联网下载组件"""
        if vmid in self.PROTECTED_VMIDS:
            raise PermissionError("禁止修改平台自身网卡")
        api = proxmox_adapter._get_api()
        qemu = api.nodes(settings.PVE_NODE).qemu(vmid)
        cfg = qemu.config.get()
        ostype = str(cfg.get("ostype", "l26"))
        model = "e1000" if ostype.startswith("w") else "virtio"
        if enable:
            qemu.config.put(net3=f"{model},bridge=vmbr3")
        else:
            if "net3" in cfg:
                qemu.config.put(delete="net3")
        self.invalidate_inventory_cache()
        return self.list_vm_info_and_snapshots(vmid, "pve_qemu")

    def _list_docker_images(self) -> list[str]:
        try:
            cli = docker.from_env()
            tags: list[str] = []
            for img in cli.images.list():
                tags.extend(img.tags)
            return sorted(set(tags))
        except Exception:
            return ["nginx:alpine"]

    def _list_docker_containers(self) -> list[dict[str, Any]]:
        try:
            cli = docker.from_env()
            res = []
            for c in cli.containers.list(all=True, filters={"label": "managed_by=zrxx-range"}):
                res.append({"id": c.short_id, "name": c.name, "status": c.status, "image": c.image.tags[0] if c.image.tags else ""})
            return res
        except Exception:
            return []

    def get_platform_reach_ip(self) -> str:
        try:
            rc, out, _ = proxmox_adapter.exec_host_ssh("pct exec 100 -- hostname -I", timeout=6)
            if rc == 0 and out.strip():
                ips = [ip for ip in out.split() if ":" not in ip and not ip.startswith("172.17.") and not ip.startswith("172.18.")]
                if ips:
                    return ips[0]
        except Exception:
            pass
        return "3.3.3.2"

    # ==========================================================================
    # 启动具体场景（自动回滚对应场景快照 + 4口/仅主机网络配置 + 输出连接地址）
    # ==========================================================================

    def start_scenario(
        self,
        scenario_id: int,
        nodes_config: list[dict[str, Any]],
        net_override: dict[str, Any] | None = None,
        normal_html_path: str = "",
        tampered_html_path: str = "",
    ) -> dict[str, Any]:
        net_override = net_override or {"mode": "dhcp"}
        raw_mode = net_override.get("mode", "dhcp")
        mode = "standalone" if raw_mode in ("standalone", "none") else raw_mode
        # 第2口(vmbr1)固定承载客户网络接入（支持 dhcp 自动获取 或 static 静态配置）；第3口攻击口(vmbr2)、第4口应急口(vmbr3)自动就绪
        cust_bridge = "vmbr1"

        started_nodes: list[dict[str, Any]] = []
        notices: list[str] = []

        for idx, node in enumerate(nodes_config):
            engine = node.get("engine", "pve_qemu")
            nkey = node.get("node_key") or f"node-{idx+1}"
            nname = node.get("node_name") or f"靶机-{idx+1}"

            node_static_ip = (net_override.get("static_ips") or {}).get(nkey) or (
                net_override.get("static_ip", "") if idx == 0 else ""
            )
            gateway = net_override.get("gateway", "")

            if engine in ("pve_qemu", "pve_lxc"):
                node_runtime = self._start_pve_node(
                    engine=engine,
                    node=node,
                    mode=mode,
                    cust_bridge=cust_bridge,
                    static_ip=node_static_ip,
                    gateway=gateway,
                )
                if node_runtime.get("snapshot_notice"):
                    notices.append(node_runtime["snapshot_notice"])
            else:
                node_runtime = self._start_docker_node(
                    scenario_id=scenario_id,
                    node=node,
                    normal_html_path=normal_html_path,
                    tampered_html_path=tampered_html_path,
                )

            if engine in ("pve_qemu", "pve_lxc") and (normal_html_path or tampered_html_path):
                web_root = node.get("deface_target_dir") or "/var/www/html"
                self._sync_deface_files_to_pve(
                    engine=engine,
                    vmid=int(node["pve_vmid"]),
                    web_root=web_root,
                    normal_html_path=normal_html_path,
                    tampered_html_path=tampered_html_path,
                )

            ip_for_access = (
                node_runtime.get("primary_ip")
                or node.get("fallback_ip")
                or "正在分配地址(点击刷新地址)"
            )
            acc_methods = node.get("access_methods", [])
            endpoints = self._build_endpoints(ip_for_access, acc_methods, node_runtime)
            port_channels = self._build_port_channels(node, node_runtime, mode)

            started_nodes.append(
                {
                    "node_key": nkey,
                    "node_name": nname,
                    "engine": engine,
                    "pve_vmid": node.get("pve_vmid"),
                    "active_snapshot": node_runtime.get("active_snapshot", ""),
                    "ref": node_runtime.get("ref", ""),
                    "primary_ip": ip_for_access,
                    "customer_ip": node_runtime.get("customer_ip", ""),
                    "attacker_ip": node_runtime.get("attacker_ip", ""),
                    "responder_ip": node_runtime.get("responder_ip", ""),
                    "internal_ip": node_runtime.get("internal_ip", ""),
                    "mgmt_ip": node_runtime.get("mgmt_ip", ""),
                    "bridge_ips": node_runtime.get("bridge_ips", {}),
                    "all_ips": node_runtime.get("all_ips", []),
                    "nics_summary": node_runtime.get("nics_summary", []),
                    "endpoints": endpoints,
                    "port_channels": port_channels,
                    "status": "running",
                }
            )

        self.invalidate_inventory_cache()
        return {
            "net_mode": mode,
            "customer_bridge": "vmbr1",
            "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "notices": notices,
            "nodes": started_nodes,
        }

    @staticmethod
    def _extract_net_map(cfg: dict[str, Any]) -> list[tuple[int, str, str]]:
        """从 PVE 配置提取 [(net_idx, mac_lower, bridge_name), ...]"""
        out: list[tuple[int, str, str]] = []
        for k in sorted(( key for key in cfg.keys() if re.fullmatch(r"net\d+", key) ), key=lambda s: int(s[3:])):
            idx = int(k[3:])
            val = str(cfg.get(k, ""))
            m_mac = re.search(r"([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5})", val)
            m_br = re.search(r"bridge=([^,\s]+)", val)
            mac = m_mac.group(1).lower() if m_mac else ""
            br = m_br.group(1) if m_br else ""
            out.append((idx, mac, br))
        return out

    def _start_pve_node(
        self,
        engine: str,
        node: dict[str, Any],
        mode: str,
        cust_bridge: str,
        static_ip: str,
        gateway: str,
    ) -> dict[str, Any]:
        vmid = int(node["pve_vmid"])
        if vmid in self.PROTECTED_VMIDS:
            raise PermissionError("安全保护：禁止将 CT-100 平台自身作为靶机操作")

        api = proxmox_adapter._get_api()
        pve_node = api.nodes(settings.PVE_NODE)
        target = pve_node.lxc(vmid) if engine == "pve_lxc" else pve_node.qemu(vmid)

        # 1. 确保任何仅主机虚拟网桥（如横向移动 vmbr10）已在宿主机拉起
        nics = node.get("nics") or []
        for nic_cfg in nics:
            br = nic_cfg.get("bridge", "")
            if br.startswith("vmbr") and br not in {"vmbr0", "vmbr1", "vmbr2", "vmbr3"}:
                proxmox_adapter.ensure_isolated_bridge(br)

        # 2. 核心逻辑：若指定了子场景专属快照名，自动回滚并等待异步任务结束（兼容带 RAM 状态的快照）
        desired_snap = (node.get("snapshot_name") or "").strip()
        active_snap = "current"
        snap_notice = ""
        if desired_snap:
            existing_snaps = {s.get("name") for s in target.snapshot.get() if s.get("name") != "current"}
            if desired_snap in existing_snaps:
                upid = target.snapshot(desired_snap).rollback.post()
                proxmox_adapter.wait_task(upid, timeout=90)
                active_snap = desired_snap
            else:
                snap_notice = f"靶机 #{vmid} 暂未拍摄快照「{desired_snap}」，已按当前状态开机（环境制作好后可一键保存为此快照）"

        cur_cfg = target.config.get()
        ostype = str(cur_cfg.get("ostype", "l26"))
        nic_model = "e1000" if ostype.startswith("w") else "virtio"
        has_vmstate = bool(cur_cfg.get("runningmachine") or cur_cfg.get("vmstate"))
        cur_status = target.status.current.get().get("status")
        only_internal = bool(nics) and all(n.get("role") == "internal_only" for n in nics)
        has_internal = any(n.get("role") == "internal_only" for n in nics)

        # 3. 针对 QEMU 靶机维护四口架构：
        #    - 普通演练靶机 / 边界跳板机：同时挂载 二口(vmbr1 客户网) + 三口(vmbr2 攻击专口) + 四口(vmbr3 应急专口) [+ vmbr10]
        #    - 纯内网横向靶机 (only_internal)：挂载 vmbr10(仅主机内网) + 四口(vmbr3 应急专口)，绝不暴露在二口/三口
        if engine == "pve_qemu":
            updates: dict[str, Any] = {}
            if "1" not in str(cur_cfg.get("agent", "")) and cur_status != "running":
                updates["agent"] = "enabled=1"

            # Win7 防卡“正在启动 Windows”徽标保护
            if ostype == "win7" and not has_vmstate and cur_status != "running":
                if str(cur_cfg.get("machine", "")).startswith("pc-i440fx-11"):
                    updates["machine"] = "pc-i440fx-8.0"
                if str(cur_cfg.get("cpu", "")) == "x86-64-v2-AES":
                    updates["cpu"] = "Nehalem"

            existing_nets = {k: str(v) for k, v in cur_cfg.items() if re.fullmatch(r"net\d+", k)}

            for idx_n, nic_cfg in enumerate(nics):
                iface_key = nic_cfg.get("iface") or f"net{idx_n}"
                role = nic_cfg.get("role", "customer_ext")
                if role == "internal_only":
                    br = nic_cfg.get("bridge") or "vmbr10"
                    proxmox_adapter.ensure_isolated_bridge(br)
                    cur_val = existing_nets.get(iface_key, "")
                    if f"bridge={br}" not in cur_val and not has_vmstate:
                        if cur_val:
                            updates[iface_key] = re.sub(r"bridge=[^,\s]+", f"bridge={br}", cur_val)
                        else:
                            updates[iface_key] = f"{nic_model},bridge={br}"

            if not has_vmstate and cur_status != "running":
                present_bridges = set()
                for v_str in list(existing_nets.values()) + list(updates.values()):
                    m_b = re.search(r"bridge=([^,\s]+)", str(v_str))
                    if m_b:
                        present_bridges.add(m_b.group(1))
                used_indices = {int(k[3:]) for k in list(existing_nets.keys()) + list(updates.keys()) if re.fullmatch(r"net\d+", k)}
                required_bridges = ("vmbr3",) if only_internal else ("vmbr1", "vmbr2", "vmbr3")
                for req_br in required_bridges:
                    if req_br not in present_bridges:
                        next_idx = next(i for i in range(0, 8) if i not in used_indices)
                        used_indices.add(next_idx)
                        present_bridges.add(req_br)
                        updates[f"net{next_idx}"] = f"{nic_model},bridge={req_br},firewall=1"

            if updates:
                target.config.put(**updates)

        # 4. 启动靶机（若为带内存状态快照恢复，执行虚拟网线热插拔信号促使客户机立即刷新 DHCP）
        was_vmstate_running = cur_status == "running" and has_vmstate
        st = target.status.current.get().get("status")
        if st != "running":
            upid_start = target.status.start.post()
            proxmox_adapter.wait_task(upid_start, timeout=60)
            time.sleep(4)
            if ostype == "win7":
                proxmox_adapter.exec_host_ssh(f"qm sendkey {vmid} ret >/dev/null 2>&1 || true", timeout=4)

        cur_cfg = target.config.get()
        net_map = self._extract_net_map(cur_cfg)

        if was_vmstate_running and engine == "pve_qemu":
            flap_idxs = [idx for idx, _, br_n in net_map if br_n in ("vmbr1", "vmbr2", "vmbr3")]
            if flap_idxs:
                off_cmds = "; ".join(f"echo 'set_link net{i} off' | qm monitor {vmid}" for i in flap_idxs)
                on_cmds = "; ".join(f"echo 'set_link net{i} on' | qm monitor {vmid}" for i in flap_idxs)
                proxmox_adapter.exec_host_ssh(f"({off_cmds}; sleep 1; {on_cmds}) >/dev/null 2>&1 || true", timeout=8)
                time.sleep(2)

        def mac_of_bridge(br_name: str) -> str:
            for _, mac_addr, b_name in net_map:
                if b_name == br_name and mac_addr:
                    return mac_addr
            return ""

        # 5. 在线通过 QGA 配置仅主机内网 IP(vmbr10) 及 第2口客户网静态/动态 IP(vmbr1)
        if engine == "pve_qemu":
            for nic_cfg in nics:
                if nic_cfg.get("role") == "internal_only" and nic_cfg.get("ip"):
                    int_br = nic_cfg.get("bridge") or "vmbr10"
                    self._try_qga_internal_ip(vmid, nic_cfg["ip"], mac_of_bridge(int_br))
            if not only_internal:
                if mode == "static" and static_ip:
                    self._try_qga_ip_config(vmid, "static", static_ip, gateway, mac_of_bridge("vmbr1"))
                    self._try_qga_ip_config(vmid, "dhcp", "", "", "")
                else:
                    self._try_qga_ip_config(vmid, "dhcp", "", "", "")

        # 6. 探测全部网口地址（二口 vmbr1 / 三口 vmbr2 / 四口 vmbr3 / 仅主机 vmbr10）
        bridge_ips = self.detect_pve_bridge_ips(engine, vmid)
        if engine == "pve_qemu":
            for _ in range(5):
                has_p3 = bool(bridge_ips.get("vmbr2"))
                has_p4 = bool(bridge_ips.get("vmbr3"))
                if (only_internal and has_p4) or (not only_internal and has_p3 and has_p4):
                    break
                time.sleep(2.5)
                bridge_ips = self.detect_pve_bridge_ips(engine, vmid)

        if mode == "static" and static_ip and not only_internal:
            st_clean = static_ip.split("/")[0]
            if st_clean not in bridge_ips.setdefault("vmbr1", []):
                bridge_ips["vmbr1"].insert(0, st_clean)

        customer_ip = (bridge_ips.get("vmbr1") or [""])[0] if mode != "standalone" else ""
        attacker_ip = (bridge_ips.get("vmbr2") or [""])[0]
        responder_ip = (bridge_ips.get("vmbr3") or [""])[0]
        int_cfg_ip = next(((n.get("ip") or "").split("/")[0] for n in nics if n.get("role") == "internal_only" and n.get("ip")), "")
        internal_ip = (bridge_ips.get("vmbr10") or [""])[0] or int_cfg_ip
        mgmt_ip = (bridge_ips.get("vmbr0") or [""])[0]

        all_ips: list[str] = []
        for b_key in ("vmbr1", "vmbr2", "vmbr3", "vmbr10", "vmbr0", "unknown"):
            for ip_v in bridge_ips.get(b_key, []):
                if ip_v not in all_ips:
                    all_ips.append(ip_v)

        if only_internal:
            primary_ip = internal_ip or responder_ip
        else:
            primary_ip = customer_ip or attacker_ip or responder_ip

        return {
            "ref": f"{'lxc' if engine == 'pve_lxc' else 'qemu'}:{vmid}",
            "active_snapshot": active_snap,
            "snapshot_notice": snap_notice,
            "primary_ip": primary_ip,
            "customer_ip": customer_ip,
            "attacker_ip": attacker_ip,
            "responder_ip": responder_ip,
            "internal_ip": internal_ip,
            "mgmt_ip": mgmt_ip,
            "bridge_ips": bridge_ips,
            "all_ips": all_ips,
            "only_internal": only_internal,
            "nics_summary": [f"net{idx} -> {br}" for idx, _, br in net_map],
        }

    def _try_qga_internal_ip(self, vmid: int, ip_cidr: str, target_mac: str = "") -> None:
        """为综合横向场景中的仅主机内网网卡(vmbr10)按 MAC 精准配置 172.16.10.x 地址"""
        try:
            iface_obj = ipaddress.ip_interface(ip_cidr if "/" in ip_cidr else f"{ip_cidr}/24")
            ip_with_prefix = f"{iface_obj.ip}/{iface_obj.network.prefixlen}"
            ip_str = str(iface_obj.ip)
            mask_str = str(iface_obj.netmask)
            if target_mac:
                lin_script = (
                    f"mac={shlex.quote(target_mac.lower())}; "
                    f"dev=$(ip -o link show | awk -F': ' -v m=\"$mac\" 'tolower($0) ~ m {{print $2; exit}}' | cut -d@ -f1); "
                    f"if [ -n \"$dev\" ]; then ip link set \"$dev\" up && ip addr replace {ip_with_prefix} dev \"$dev\"; fi"
                )
                win_mac_dash = target_mac.upper().replace(":", "-")
                win_ps = (
                    f"$m='{target_mac.upper()}'; $md='{win_mac_dash}'; "
                    f"$a=Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object {{$_.MacAddress -eq $m -or $_.MacAddress -eq $md}} | Select-Object -First 1; "
                    f"if($a){{ netsh interface ip set address name=\"$($a.Name)\" static {ip_str} {mask_str} }}"
                )
                proxmox_adapter.exec_host_ssh(
                    f"qm guest exec {vmid} -- sh -c {shlex.quote(lin_script)} >/dev/null 2>&1 || "
                    f"qm guest exec {vmid} -- powershell -NoProfile -Command {shlex.quote(win_ps)} >/dev/null 2>&1 || true",
                    timeout=8,
                )
            else:
                cmd = (
                    f"qm guest exec {vmid} -- sh -c "
                    f"'for dev in ens19 ens20 ens21 eth1 eth2; do ip link show $dev >/dev/null 2>&1 && ip link set $dev up; done' "
                    f">/dev/null 2>&1 || true"
                )
                proxmox_adapter.exec_host_ssh(cmd, timeout=6)
        except Exception:
            pass

    def _try_qga_ip_config(self, vmid: int, mode: str, static_ip: str, gateway: str, target_mac: str = "") -> None:
        try:
            if mode == "dhcp":
                proxmox_adapter.exec_host_ssh(
                    f"qm guest exec {vmid} -- sh -c 'networkctl reload 2>/dev/null || dhclient 2>/dev/null || true' >/dev/null 2>&1 || "
                    f"qm guest exec {vmid} -- cmd /c 'ipconfig /renew' >/dev/null 2>&1 || true",
                    timeout=10,
                )
            elif mode == "static" and static_ip:
                iface_obj = ipaddress.ip_interface(static_ip if "/" in static_ip else f"{static_ip}/24")
                ip_str = str(iface_obj.ip)
                mask_str = str(iface_obj.netmask)
                prefix = iface_obj.network.prefixlen
                gw_str = gateway or ""
                if target_mac:
                    lin_cmd = (
                        f"mac={shlex.quote(target_mac.lower())}; "
                        f"dev=$(ip -o link show | awk -F': ' -v m=\"$mac\" 'tolower($0) ~ m {{print $2; exit}}' | cut -d@ -f1); "
                        f"[ -z \"$dev\" ] && dev=eth0; "
                        f"ip link set \"$dev\" up && ip addr flush dev \"$dev\" && ip addr add {ip_str}/{prefix} dev \"$dev\""
                        + (f" && ip route replace default via {gw_str} dev \"$dev\"" if gw_str else "")
                    )
                    win_mac_dash = target_mac.upper().replace(":", "-")
                    gw_arg = f" {gw_str} 1" if gw_str else ""
                    win_ps = (
                        f"$m='{target_mac.upper()}'; $md='{win_mac_dash}'; "
                        f"$a=Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object {{$_.MacAddress -eq $m -or $_.MacAddress -eq $md}} | Select-Object -First 1; "
                        f"if($a){{ netsh interface ip set address name=\"$($a.Name)\" static {ip_str} {mask_str}{gw_arg} }}"
                    )
                    proxmox_adapter.exec_host_ssh(
                        f"qm guest exec {vmid} -- sh -c {shlex.quote(lin_cmd)} >/dev/null 2>&1 || "
                        f"qm guest exec {vmid} -- powershell -NoProfile -Command {shlex.quote(win_ps)} >/dev/null 2>&1 || true",
                        timeout=10,
                    )
                else:
                    lin_cmd = (
                        f"dev=$(ip -o link show | awk -F': ' '!/lo|eth0|docker/ {{print $2; exit}}'); "
                        f"[ -z \"$dev\" ] && dev=eth0; "
                        f"ip addr flush dev $dev && ip addr add {ip_str}/{prefix} dev $dev && ip link set $dev up"
                        + (f" && ip route replace default via {gw_str} dev $dev" if gw_str else "")
                    )
                    win_cmd = f'netsh interface ip set address name="Ethernet" static {ip_str} {mask_str} {gw_str}'.strip()
                    proxmox_adapter.exec_host_ssh(
                        f"qm guest exec {vmid} -- bash -c {shlex.quote(lin_cmd)} >/dev/null 2>&1 || "
                        f"qm guest exec {vmid} -- cmd /c {shlex.quote(win_cmd)} >/dev/null 2>&1 || true",
                        timeout=8,
                    )
        except Exception:
            pass

    def detect_pve_bridge_ips(self, engine: str, vmid: int) -> dict[str, list[str]]:
        """按 PVE 网桥 (vmbr1 客户口 / vmbr2 攻击口 / vmbr3 应急口 / vmbr10 仅主机) 精确探测靶机各网卡实时 IPv4"""
        by_bridge: dict[str, list[str]] = {}

        def record_ip(br: str, ip_val: str) -> None:
            if not ip_val or ":" in ip_val or "." not in ip_val:
                return
            if ip_val.startswith(("0.", "127.", "169.254.", "172.17.", "172.18.", "224.", "255.")):
                return
            arr = by_bridge.setdefault(br or "unknown", [])
            if ip_val not in arr:
                arr.append(ip_val)

        if engine == "pve_lxc":
            rc, out, _ = proxmox_adapter.exec_host_ssh(f"pct exec {vmid} -- hostname -I 2>/dev/null || true", timeout=6)
            if rc == 0 and out:
                for tok in out.split():
                    if "." in tok:
                        record_ip("vmbr1", tok)
            return by_bridge

        api = proxmox_adapter._get_api()
        pve_node = api.nodes(settings.PVE_NODE)
        net_map: list[tuple[int, str, str]] = []
        mac_to_bridge: dict[str, str] = {}
        try:
            cfg = pve_node.qemu(vmid).config.get()
            net_map = self._extract_net_map(cfg)
            mac_to_bridge = {mac: br for _, mac, br in net_map if mac}
        except Exception:
            pass

        # 1. QGA 客户机代理按硬件 MAC 映射网桥（自动过滤容器内部虚拟网卡）
        try:
            res = pve_node.qemu(vmid).agent("network-get-interfaces").get()
            for iface in res.get("result", []):
                iname = str(iface.get("name", "")).lower()
                imac = str(iface.get("hardware-address", "")).lower()
                if iname in ("lo", "loopback") or iname.startswith(("docker", "br-", "veth", "safeline", "virbr", "cni")):
                    continue
                if mac_to_bridge and imac not in mac_to_bridge:
                    continue
                br = mac_to_bridge.get(imac, "unknown")
                for ip_info in iface.get("ip-addresses", []):
                    if ip_info.get("ip-address-type") == "ipv4":
                        record_ip(br, str(ip_info.get("ip-address", "")))
        except Exception:
            pass

        # 2. PVE 宿主机内置三口/四口 dnsmasq 租约表 + ARP 邻居表（毫秒级命中未装 QGA 的 Win7/Win10/Win2008）
        if mac_to_bridge:
            try:
                rc, lease_out, _ = proxmox_adapter.exec_host_ssh(
                    "cat /var/lib/misc/dnsmasq.vmbr2.leases /var/lib/misc/dnsmasq.vmbr3.leases 2>/dev/null || true; "
                    "echo '===ARP==='; ip neigh show 2>/dev/null || true",
                    timeout=5,
                )
                if rc == 0 and lease_out:
                    in_arp = False
                    for line in lease_out.splitlines():
                        if line.strip() == "===ARP===":
                            in_arp = True
                            continue
                        parts = line.strip().split()
                        if not in_arp and len(parts) >= 3:
                            lmac = parts[1].lower()
                            lip = parts[2]
                            if lmac in mac_to_bridge:
                                record_ip(mac_to_bridge[lmac], lip)
                        elif in_arp and parts:
                            low = line.lower()
                            for mac, br in mac_to_bridge.items():
                                if mac in low:
                                    record_ip(br, parts[0])
            except Exception:
                pass

        # 3. 若仍有非管理网桥未探测到 IP（例如二口客户网未装 QGA 的 Windows），对缺失网桥执行 tap 二层组播探测
        missing_entries = [
            (idx, mac, br)
            for idx, mac, br in net_map
            if mac and br not in ("vmbr0", "vmbr10") and not by_bridge.get(br)
        ]
        if missing_entries:
            l2_map = self._detect_ip_via_tap_l2(vmid, missing_entries)
            for br, ips_l2 in l2_map.items():
                for ip_v in ips_l2:
                    record_ip(br, ip_v)

        return by_bridge

    def detect_pve_ips(self, engine: str, vmid: int, preferred_bridge: str = "") -> list[str]:
        by_bridge = self.detect_pve_bridge_ips(engine, vmid)
        ordered: list[str] = []
        prio_bridges: list[str] = []
        if preferred_bridge:
            prio_bridges.append(preferred_bridge)
        for b in ("vmbr1", "vmbr2", "vmbr3", "unknown", "vmbr10", "vmbr0"):
            if b not in prio_bridges:
                prio_bridges.append(b)
        for b in list(by_bridge.keys()):
            if b not in prio_bridges:
                prio_bridges.append(b)
        for b in prio_bridges:
            for ip_v in by_bridge.get(b, []):
                if ip_v not in ordered:
                    ordered.append(ip_v)
        return ordered

    def _detect_ip_via_tap_l2(self, vmid: int, net_map: list[tuple[int, str, str]]) -> dict[str, list[str]]:
        """
        针对未装 QGA 且宿主机无三层 IP 的网桥（如第2口客户网 vmbr1）：
        仅对当前物理链路已连通的 tap<vmid>i<N> 发送本地 IGMPv2 查询帧并采集各网桥源 IP。
        """
        entries = [(f"tap{int(vmid)}i{idx}", mac.lower(), br) for idx, mac, br in net_map if mac and br != "vmbr0"]
        if not entries:
            return {}
        probe_py = f"""
import json, os, socket, struct, time
entries = {entries!r}
cache_file = '/tmp/pve_tap_ip_cache.json'
try:
    cache = json.loads(open(cache_file).read())
except Exception:
    cache = {{}}
result = {{}}

def get_ifindex(t: str) -> str:
    try:
        return open(f'/sys/class/net/{{t}}/ifindex').read().strip()
    except Exception:
        return ''

def br_has_carrier(br: str) -> bool:
    # 若物理口 nic1 未插网线(carrier=0)，跳过漫长等待
    port_map = {{'vmbr1': 'nic1', 'vmbr2': 'nic2', 'vmbr3': 'nic3'}}
    p = port_map.get(br)
    if p and os.path.exists(f'/sys/class/net/{{p}}/carrier'):
        try:
            return open(f'/sys/class/net/{{p}}/carrier').read().strip() == '1'
        except Exception:
            return False
    return True

def checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b'\\x00'
    s = sum(struct.unpack('!' + 'H' * (len(data) // 2), data))
    s = (s >> 16) + (s & 0xffff)
    s += s >> 16
    return (~s) & 0xffff

igmp = struct.pack('!BBHI', 0x11, 5, 0, 0)
igmp = struct.pack('!BBHI', 0x11, 5, checksum(igmp), 0)
ip_hdr = struct.pack('!BBHHHBBH4s4s4s', 0x46, 0xc0, 32, 1, 0, 1, 2, 0, b'\\x00\\x00\\x00\\x00', b'\\xe0\\x00\\x00\\x01', b'\\x94\\x04\\x00\\x00')
ip_hdr = ip_hdr[:10] + struct.pack('!H', checksum(ip_hdr)) + ip_hdr[12:]
eth_frame = b'\\x01\\x00\\x5e\\x00\\x00\\x01\\x02\\x00\\x00\\x00\\x00\\x01\\x08\\x00' + ip_hdr + igmp

socks = []
for tap_name, mac_addr, br_name in entries:
    if not os.path.exists(f'/sys/class/net/{{tap_name}}') or not br_has_carrier(br_name):
        continue
    try:
        s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(0x0003))
        s.bind((tap_name, 0))
        s.setblocking(False)
        s.send(eth_frame)
        socks.append((tap_name, get_ifindex(tap_name), mac_addr, br_name, s))
    except Exception:
        pass

deadline = time.time() + 1.6
while time.time() < deadline and socks:
    for tap_name, ifidx, mac_addr, br_name, s in socks:
        try:
            pkt = s.recv(2048)
        except BlockingIOError:
            continue
        except Exception:
            continue
        if len(pkt) < 34:
            continue
        src_mac = ':'.join(f'{{b:02x}}' for b in pkt[6:12])
        eth_type = struct.unpack('!H', pkt[12:14])[0]
        ip_str = ''
        if eth_type == 0x0800 and src_mac == mac_addr:
            ip_str = socket.inet_ntoa(pkt[26:30])
        elif eth_type == 0x0806 and len(pkt) >= 42:
            arp_smac = ':'.join(f'{{b:02x}}' for b in pkt[22:28])
            if arp_smac == mac_addr:
                ip_str = socket.inet_ntoa(pkt[28:32])
        if ip_str and not ip_str.startswith(('0.', '127.', '169.254.', '224.', '255.')):
            cache[f'{{tap_name}}:{{ifidx}}'] = ip_str
            arr = result.setdefault(br_name, [])
            if ip_str not in arr:
                arr.append(ip_str)
    if len(result) >= len(socks):
        break
    time.sleep(0.05)

for tap_name, ifidx, _, br_name, _ in socks:
    if not result.get(br_name):
        cached_ip = cache.get(f'{{tap_name}}:{{ifidx}}')
        if cached_ip:
            result.setdefault(br_name, []).append(cached_ip)

for *_, s in socks:
    s.close()
try:
    open(cache_file, 'w').write(json.dumps(cache))
except Exception:
    pass
print(json.dumps(result))
"""
        rc, out, _ = proxmox_adapter.exec_host_ssh(f"python3 -c {shlex.quote(probe_py)}", timeout=7)
        if rc == 0 and out.strip():
            try:
                return json.loads(out.strip().splitlines()[-1])
            except Exception:
                return {}
        return {}

    def _start_docker_node(
        self,
        scenario_id: int,
        node: dict[str, Any],
        normal_html_path: str = "",
        tampered_html_path: str = "",
    ) -> dict[str, Any]:
        cli = docker.from_env()
        cname = f"range-scn-{scenario_id}-{node.get('node_key', 'web')}"
        image = node.get("docker_image") or "nginx:alpine"
        ports_cfg = node.get("docker_ports") or [{"container": 80, "host": 8080 + scenario_id}]

        try:
            cli.containers.get(cname).remove(force=True)
        except Exception:
            pass

        port_bindings: dict[str, int] = {}
        host_ports_map: dict[int, int] = {}
        for p in ports_cfg:
            cport = int(p.get("container", 80))
            hport = int(p.get("host", 8080 + scenario_id))
            port_bindings[f"{cport}/tcp"] = hport
            host_ports_map[cport] = hport

        volumes = None
        if normal_html_path or tampered_html_path:
            web_dir = Path(settings.STORAGE_DIR) / "live_sites" / cname
            web_dir.mkdir(parents=True, exist_ok=True)
            norm_text = (
                Path(normal_html_path).read_text(encoding="utf-8", errors="replace")
                if normal_html_path and Path(normal_html_path).exists()
                else "<html><meta charset='utf-8'><body><h1>门户网站正常首页</h1></body></html>"
            )
            tamp_text = (
                Path(tampered_html_path).read_text(encoding="utf-8", errors="replace")
                if tampered_html_path and Path(tampered_html_path).exists()
                else "<html><meta charset='utf-8'><body style='background:#111;color:#ef4444;text-align:center;padding-top:100px'><h1>网页已被篡改演示</h1></body></html>"
            )
            (web_dir / "index.normal.html").write_text(norm_text, encoding="utf-8")
            (web_dir / "index.tampered.html").write_text(tamp_text, encoding="utf-8")
            (web_dir / "index.html").write_text(norm_text, encoding="utf-8")
            host_web_dir = f"/opt/drill-platform/storage/live_sites/{cname}"
            volumes = {host_web_dir: {"bind": node.get("deface_target_dir") or "/usr/share/nginx/html", "mode": "rw"}}

        cli.containers.run(
            image=image,
            name=cname,
            detach=True,
            ports=port_bindings,
            volumes=volumes,
            labels={"managed_by": "zrxx-range", "scenario_id": str(scenario_id)},
        )
        reach_ip = self.get_platform_reach_ip()
        return {
            "ref": f"docker:{cname}",
            "active_snapshot": "container",
            "primary_ip": reach_ip,
            "mgmt_ip": reach_ip,
            "all_ips": [reach_ip],
            "host_ports_map": host_ports_map,
            "nics_summary": [f"Docker映射 -> {reach_ip}:{list(host_ports_map.values())}"],
        }

    def _sync_deface_files_to_pve(
        self,
        engine: str,
        vmid: int,
        web_root: str,
        normal_html_path: str,
        tampered_html_path: str,
    ) -> None:
        norm_content = (
            Path(normal_html_path).read_text(encoding="utf-8", errors="replace")
            if normal_html_path and Path(normal_html_path).exists()
            else ""
        )
        tamp_content = (
            Path(tampered_html_path).read_text(encoding="utf-8", errors="replace")
            if tampered_html_path and Path(tampered_html_path).exists()
            else ""
        )
        if not norm_content and not tamp_content:
            return
        script = f"mkdir -p {shlex.quote(web_root)}\n"
        if norm_content:
            script += f"cat <<'EOF_NORM' > {shlex.quote(web_root)}/index.normal.html\n{norm_content}\nEOF_NORM\n"
            script += f"cp -f {shlex.quote(web_root)}/index.normal.html {shlex.quote(web_root)}/index.html\n"
        if tamp_content:
            script += f"cat <<'EOF_TAMP' > {shlex.quote(web_root)}/index.tampered.html\n{tamp_content}\nEOF_TAMP\n"

        if engine == "pve_lxc":
            proxmox_adapter.exec_host_ssh(f"pct exec {vmid} -- bash -c {shlex.quote(script)} || true", timeout=12)
        else:
            proxmox_adapter.exec_host_ssh(f"qm guest exec {vmid} -- bash -c {shlex.quote(script)} >/dev/null 2>&1 || true", timeout=12)

    def toggle_deface_html(
        self,
        scenario_id: int,
        nodes_config: list[dict[str, Any]],
        target_state: str,
    ) -> dict[str, Any]:
        src_file = "index.tampered.html" if target_state == "tampered" else "index.normal.html"
        for node in nodes_config:
            engine = node.get("engine", "pve_qemu")
            if engine == "docker":
                cname = f"range-scn-{scenario_id}-{node.get('node_key', 'web')}"
                web_dir = Path(settings.STORAGE_DIR) / "live_sites" / cname
                src_p = web_dir / src_file
                if src_p.exists():
                    (web_dir / "index.html").write_text(src_p.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
            elif engine == "pve_lxc" and node.get("pve_vmid"):
                wroot = node.get("deface_target_dir") or "/var/www/html"
                cmd = f"cp -f {shlex.quote(wroot)}/{src_file} {shlex.quote(wroot)}/index.html"
                proxmox_adapter.exec_host_ssh(f"pct exec {int(node['pve_vmid'])} -- bash -c {shlex.quote(cmd)} || true", timeout=8)
            elif engine == "pve_qemu" and node.get("pve_vmid"):
                wroot = node.get("deface_target_dir") or "/var/www/html"
                cmd = f"cp -f {shlex.quote(wroot)}/{src_file} {shlex.quote(wroot)}/index.html"
                proxmox_adapter.exec_host_ssh(f"qm guest exec {int(node['pve_vmid'])} -- bash -c {shlex.quote(cmd)} >/dev/null 2>&1 || true", timeout=8)
        return {"ok": True, "deface_state": target_state}

    def stop_scenario(self, scenario_id: int, nodes_config: list[dict[str, Any]]) -> None:
        api = None
        for node in nodes_config:
            engine = node.get("engine", "pve_qemu")
            if engine in ("pve_qemu", "pve_lxc") and node.get("pve_vmid"):
                vmid = int(node["pve_vmid"])
                if vmid in self.PROTECTED_VMIDS:
                    continue
                try:
                    api = api or proxmox_adapter._get_api()
                    pnode = api.nodes(settings.PVE_NODE)
                    target = pnode.qemu(vmid) if engine == "pve_qemu" else pnode.lxc(vmid)
                    target.status.stop.post()
                except Exception:
                    pass
            elif engine == "docker":
                cname = f"range-scn-{scenario_id}-{node.get('node_key', 'web')}"
                try:
                    docker.from_env().containers.get(cname).remove(force=True)
                except Exception:
                    pass
        self.invalidate_inventory_cache()

    def reset_scenario_snapshots(self, nodes_config: list[dict[str, Any]]) -> list[str]:
        api = proxmox_adapter._get_api()
        pnode = api.nodes(settings.PVE_NODE)
        restored: list[str] = []
        for node in nodes_config:
            engine = node.get("engine", "pve_qemu")
            vmid = node.get("pve_vmid")
            snap = (node.get("snapshot_name") or "").strip()
            if engine in ("pve_qemu", "pve_lxc") and vmid:
                vid = int(vmid)
                if vid in self.PROTECTED_VMIDS:
                    continue
                target = pnode.qemu(vid) if engine == "pve_qemu" else pnode.lxc(vid)
                available = [s["name"] for s in target.snapshot.get() if s.get("name") != "current"]
                chosen = snap if snap in available else (available[-1] if available else "")
                if chosen:
                    upid_rb = target.snapshot(chosen).rollback.post()
                    proxmox_adapter.wait_task(upid_rb, timeout=90)
                    st = target.status.current.get().get("status")
                    if st != "running":
                        upid_st = target.status.start.post()
                        proxmox_adapter.wait_task(upid_st, timeout=60)
                    restored.append(f"#{vid} -> {chosen}")
        self.invalidate_inventory_cache()
        return restored

    def refresh_runtime_ips(self, runtime_json: dict[str, Any], nodes_config: list[dict[str, Any]]) -> dict[str, Any]:
        runtime_json = copy.deepcopy(runtime_json or {})
        nodes_rt = runtime_json.get("nodes", [])
        mode = runtime_json.get("net_mode") or "dhcp"
        cfg_map = {(n.get("node_key") or f"node-{i+1}"): n for i, n in enumerate(nodes_config)}
        for nrt in nodes_rt:
            ncfg = cfg_map.get(nrt.get("node_key"), {})
            eng = nrt.get("engine")
            nics = ncfg.get("nics") or []
            only_int = bool(nics) and all(n.get("role") == "internal_only" for n in nics)
            if eng in ("pve_qemu", "pve_lxc") and ncfg.get("pve_vmid"):
                bridge_ips = self.detect_pve_bridge_ips(eng, int(ncfg["pve_vmid"]))
                prev_cust = nrt.get("customer_ip", "") if mode == "static" else ""
                customer_ip = ((bridge_ips.get("vmbr1") or [""])[0] or prev_cust) if mode != "standalone" else ""
                attacker_ip = (bridge_ips.get("vmbr2") or [""])[0]
                responder_ip = (bridge_ips.get("vmbr3") or [""])[0]
                int_cfg_ip = next(((n.get("ip") or "").split("/")[0] for n in nics if n.get("role") == "internal_only" and n.get("ip")), "")
                internal_ip = (bridge_ips.get("vmbr10") or [""])[0] or int_cfg_ip or nrt.get("internal_ip", "")
                mgmt_ip = (bridge_ips.get("vmbr0") or [""])[0]

                all_ips: list[str] = []
                for b_key in ("vmbr1", "vmbr2", "vmbr3", "vmbr10", "vmbr0", "unknown"):
                    for ip_v in bridge_ips.get(b_key, []):
                        if ip_v not in all_ips:
                            all_ips.append(ip_v)

                best_ip = (internal_ip or responder_ip) if only_int else (customer_ip or attacker_ip or responder_ip)
                nrt["customer_ip"] = customer_ip
                nrt["attacker_ip"] = attacker_ip
                nrt["responder_ip"] = responder_ip
                nrt["internal_ip"] = internal_ip
                nrt["mgmt_ip"] = mgmt_ip
                nrt["bridge_ips"] = bridge_ips
                nrt["all_ips"] = all_ips
                nrt["only_internal"] = only_int
                if best_ip:
                    nrt["primary_ip"] = best_ip
                    nrt["endpoints"] = self._build_endpoints(best_ip, ncfg.get("access_methods", []), nrt)
                nrt["port_channels"] = self._build_port_channels(ncfg, nrt, mode)
        return runtime_json

    def _build_port_channels(
        self,
        node_cfg: dict[str, Any],
        node_runtime: dict[str, Any],
        mode: str,
    ) -> list[dict[str, Any]]:
        """构建二口(客户网) / 三口(攻击专口) / 四口(应急专口) [+ 仅主机横向内网] 分通道连接清单"""
        acc_methods = node_cfg.get("access_methods", [])
        nics = node_cfg.get("nics") or []
        only_int = bool(nics) and all(n.get("role") == "internal_only" for n in nics)
        has_int = any(n.get("role") == "internal_only" for n in nics)

        cust_ip = node_runtime.get("customer_ip") or ""
        atk_ip = node_runtime.get("attacker_ip") or ""
        rsp_ip = node_runtime.get("responder_ip") or ""
        int_ip = node_runtime.get("internal_ip") or ""

        channels: list[dict[str, Any]] = []

        if not only_int:
            if mode == "standalone":
                cust_hint = "当前为独立演练模式（未启用二口客户网，如需接入客户交换机请切换二口模式）"
            elif cust_ip:
                cust_hint = "二口已接入客户网络 · 参演终端可在客户网内直接访问以下地址"
            else:
                cust_hint = "二口暂未检测到客户网地址（将二口插入客户交换机后点击「刷新地址」即可获取）"
            channels.append(
                {
                    "key": "port2_customer",
                    "port_badge": "第2口 · vmbr1",
                    "title": "客户网络演练接入地址",
                    "theme": "blue",
                    "ip": cust_ip,
                    "ready": bool(cust_ip),
                    "hint": cust_hint,
                    "endpoints": self._build_endpoints(cust_ip, acc_methods, node_runtime) if cust_ip else [],
                }
            )

            channels.append(
                {
                    "key": "port3_attacker",
                    "port_badge": "第3口 · vmbr2",
                    "title": "攻击人员直连专口地址",
                    "theme": "rose",
                    "ip": atk_ip,
                    "ready": bool(atk_ip),
                    "hint": "攻击人员网线插入三口自动获取 10.10.30.x 地址，直连靶机发起漏洞测试",
                    "endpoints": self._build_endpoints(atk_ip, acc_methods, node_runtime) if atk_ip else [],
                }
            )

        if has_int:
            channels.append(
                {
                    "key": "internal_lateral",
                    "port_badge": "仅主机 · vmbr10",
                    "title": "横向移动隔离内网地址",
                    "theme": "violet",
                    "ip": int_ip,
                    "ready": bool(int_ip),
                    "hint": (
                        "纯内部隔离网段 (172.16.10.0/24)，二口/三口物理不可达，需经边界跳板机横向访问"
                        if only_int
                        else "边界主机对内网卡地址，用于向内网二阶段目标靶机发起横向通信"
                    ),
                    "endpoints": self._build_endpoints(int_ip, acc_methods, node_runtime) if int_ip else [],
                }
            )

        channels.append(
            {
                "key": "port4_responder",
                "port_badge": "第4口 · vmbr3",
                "title": "应急处置直连专口地址（断网不断连）",
                "theme": "emerald",
                "ip": rsp_ip,
                "ready": bool(rsp_ip),
                "hint": "应急人员网线插入四口自动获取 10.10.40.x 地址；在靶机内禁用二口/三口断网隔离后仍保持连通",
                "endpoints": self._build_endpoints(rsp_ip, acc_methods, node_runtime) if rsp_ip else [],
            }
        )

        return channels

    def _build_endpoints(
        self,
        ip_addr: str,
        access_methods: list[dict[str, Any]],
        node_runtime: dict[str, Any],
    ) -> list[dict[str, Any]]:
        host_ports_map: dict[int, int] = node_runtime.get("host_ports_map") or {}
        endpoints: list[dict[str, Any]] = []
        for m in access_methods:
            mtype = m.get("type", "web").lower()
            raw_port = int(m.get("port", 80))
            port = host_ports_map.get(raw_port, raw_port)
            label = m.get("label") or mtype.upper()
            user = m.get("username", "")
            pwd = m.get("password", "")
            path = m.get("path", "/")
            proto = m.get("proto", "http")

            if mtype == "web":
                url = f"{proto}://{ip_addr}:{port}{path}" if port not in (80, 443) else f"{proto}://{ip_addr}{path}"
                endpoints.append({"type": "web", "label": label, "address": url, "ip": ip_addr, "port": port, "username": user, "password": pwd})
            elif mtype == "rdp":
                endpoints.append(
                    {
                        "type": "rdp",
                        "label": label,
                        "address": f"{ip_addr}:{port}",
                        "ip": ip_addr,
                        "port": port,
                        "username": user or "Administrator",
                        "password": pwd,
                    }
                )
            elif mtype == "ssh":
                endpoints.append(
                    {
                        "type": "ssh",
                        "label": label,
                        "address": f"ssh {user or 'root'}@{ip_addr}" + (f" -p {port}" if port != 22 else ""),
                        "ip": ip_addr,
                        "port": port,
                        "username": user or "root",
                        "password": pwd,
                    }
                )
        return endpoints


range_engine = RangeEngine()
