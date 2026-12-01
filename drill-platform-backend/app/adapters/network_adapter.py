import ipaddress
from typing import Any

from app.core.config import get_settings
from app.adapters.proxmox_adapter import proxmox_adapter

settings = get_settings()


class NetworkAdapter:
    """
    客户网络受控接入与三级硬熔断控制器（ETH1 / nic1 红口管控）：
    1. 静默物理检测：ethtool 检测物理 Carrier，无 IP、禁 IPv6、禁无关广播
    2. 内核白名单先行：先下发 nftables (table inet drill_eth1_guard, policy drop) + tc 限流，再置 UP
    3. 毫秒级硬熔断 (Kill Switch) + TTL 看门狗自动断网
    """

    NFT_TABLE = "drill_eth1_guard"

    def get_four_ports_status(self) -> list[dict[str, Any]]:
        """获取红绿黄蓝四色物理网口实时链路、网桥与 IP 状态"""
        ports_meta = [
            {
                "nic": settings.NIC_GREEN_MGMT,
                "bridge": "vmbr0",
                "color": "green",
                "label": "[绿口] 现场参演与管理专口",
                "role": "外接无线AP / 本地管理面隔离",
            },
            {
                "nic": settings.NIC_RED_CONTROL,
                "bridge": "vmbr1",
                "color": "red",
                "label": "[红口] 客户演练受控口",
                "role": "三级硬熔断 / 白名单受控刺入",
            },
            {
                "nic": settings.NIC_YELLOW_SPAN,
                "bridge": "vmbr2",
                "color": "yellow",
                "label": "[黄口] 镜像监听 / 第二演练口",
                "role": "SPAN 抓包验证 / 跨网段演练",
            },
            {
                "nic": settings.NIC_BLUE_SYNC,
                "bridge": "vmbr3",
                "color": "blue",
                "label": "[蓝口] 公司维护与同步口",
                "role": "回公司母库同步（现场拔线贴封条）",
            },
        ]
        try:
            cmd = (
                "for n in nic0 nic1 nic2 nic3; do "
                "mac=$(cat /sys/class/net/$n/address 2>/dev/null || echo '-'); "
                "oper=$(cat /sys/class/net/$n/operstate 2>/dev/null || echo 'down'); "
                "carrier=$(cat /sys/class/net/$n/carrier 2>/dev/null || echo '0'); "
                "echo \"$n|$mac|$oper|$carrier\"; "
                "done ; echo '===BR===' ; ip -br addr show type bridge"
            )
            rc, out, _ = proxmox_adapter.exec_host_ssh(cmd, timeout=8)
            if rc != 0:
                raise RuntimeError("SSH 查询网口失败")

            nic_part, _, br_part = out.partition("===BR===")
            nic_map: dict[str, dict[str, Any]] = {}
            for line in nic_part.splitlines():
                parts = line.strip().split("|")
                if len(parts) == 4:
                    nic_map[parts[0]] = {
                        "mac": parts[1],
                        "operstate": parts[2],
                        "carrier": parts[3] == "1",
                    }
            br_ips: dict[str, str] = {}
            for line in br_part.splitlines():
                cols = line.split()
                if len(cols) >= 3:
                    br_ips[cols[0]] = ", ".join(cols[2:])
                elif len(cols) >= 1:
                    br_ips[cols[0]] = ""

            result = []
            for p in ports_meta:
                info = nic_map.get(p["nic"], {"mac": "-", "operstate": "unknown", "carrier": False})
                result.append(
                    {
                        **p,
                        "mac": info["mac"],
                        "operstate": info["operstate"],
                        "carrier_plugged": info["carrier"],
                        "ip_addrs": br_ips.get(p["bridge"], ""),
                    }
                )
            return result
        except Exception as exc:
            return [{**p, "mac": "-", "operstate": "offline", "carrier_plugged": False, "ip_addrs": "", "error": str(exc)} for p in ports_meta]

    def apply_eth1_whitelist_and_unlock(
        self,
        src_ip_cidr: str,
        whitelist_targets: list[dict[str, Any]],
        rate_limit_mbps: int = 10,
        vlan_id: int | None = None,
    ) -> dict[str, Any]:
        """严格顺序：校验 IP -> 禁 IPv6 -> 下发 nftables 默认丢弃与白名单 -> 下发 tc 限速 -> 拉起红口"""
        # 严格校验 IP/CIDR 防止命令注入
        iface_net = ipaddress.ip_interface(src_ip_cidr)
        validated_rules: list[str] = []
        for item in whitelist_targets:
            dst_ip = str(ipaddress.ip_address(item["ip"]))
            proto = item.get("proto", "tcp").lower()
            port = int(item.get("port", 80))
            if proto in ("tcp", "udp"):
                validated_rules.append(f"ip daddr {dst_ip} {proto} dport {port} accept")
            elif proto == "icmp":
                validated_rules.append(f"ip daddr {dst_ip} icmp type echo-request accept")

        if not validated_rules:
            raise ValueError("白名单目标不能为空")

        nic = settings.NIC_RED_CONTROL
        br = settings.BRIDGE_RED
        rate_mbit = max(1, min(int(rate_limit_mbps), 100))

        nft_rules_str = "\n            ".join(validated_rules)
        nft_script = f"""table inet {self.NFT_TABLE} {{
    chain forward_guard {{
        type filter hook forward priority 0; policy accept;
        oifname "{br}" ct state established,related accept
        oifname "{br}" {nft_rules_str.replace(chr(10) + '            ', chr(10) + f'        oifname "{br}" ')}
        oifname "{br}" counter drop
    }}
    chain output_guard {{
        type filter hook output priority 0; policy accept;
        oifname "{br}" ct state established,related accept
        oifname "{br}" arp operation {{ request, reply }} accept
        oifname "{br}" {nft_rules_str.replace(chr(10) + '            ', chr(10) + f'        oifname "{br}" ')}
        oifname "{br}" counter drop
    }}
}}
"""
        target_dev = br if not vlan_id else f"{br}.{int(vlan_id)}"
        vlan_setup = ""
        if vlan_id:
            vid = int(vlan_id)
            vlan_setup = (
                f"ip link show {target_dev} >/dev/null 2>&1 || "
                f"ip link add link {br} name {target_dev} type vlan id {vid} ; "
                f"sysctl -w net.ipv6.conf.{target_dev}.disable_ipv6=1 >/dev/null 2>&1 || true ; "
            )

        cmd = f"""set -e
sysctl -w net.ipv6.conf.{nic}.disable_ipv6=1 >/dev/null 2>&1 || true
sysctl -w net.ipv6.conf.{br}.disable_ipv6=1 >/dev/null 2>&1 || true
nft delete table inet {self.NFT_TABLE} 2>/dev/null || true
cat <<'EOF' | nft -f -
{nft_script}
EOF
tc qdisc del dev {nic} root 2>/dev/null || true
tc qdisc add dev {nic} root tbf rate {rate_mbit}mbit burst 32kbit latency 400ms
{vlan_setup}
ip addr flush dev {target_dev} 2>/dev/null || true
ip addr add {iface_net.with_prefixlen} dev {target_dev}
ip link set {nic} up
ip link set {br} up
ip link set {target_dev} up
"""
        rc, out, err = proxmox_adapter.exec_host_ssh(cmd, timeout=15)
        if rc != 0:
            self.emergency_cutoff()
            raise RuntimeError(f"下发红口内核白名单失败，已自动回滚断口: {err or out}")
        return {
            "ok": True,
            "nic": nic,
            "interface": target_dev,
            "src_ip": iface_net.with_prefixlen,
            "rate_limit_mbps": rate_mbit,
            "rules_count": len(validated_rules),
        }

    def emergency_cutoff(self) -> dict[str, Any]:
        """毫秒级紧急硬熔断（Kill Switch）：直接物理断口 + 清空 IP + 移除转发规则与限速"""
        nic = settings.NIC_RED_CONTROL
        br = settings.BRIDGE_RED
        cmd = (
            f"ip link set {nic} down 2>/dev/null || true ; "
            f"ip addr flush dev {br} 2>/dev/null || true ; "
            f"for v in $(ip -o link show | awk -F': ' '{{print $2}}' | grep '^{br}\\.' | cut -d'@' -f1); do "
            f"ip link delete $v 2>/dev/null || true; done ; "
            f"tc qdisc del dev {nic} root 2>/dev/null || true ; "
            f"nft delete table inet {self.NFT_TABLE} 2>/dev/null || true ; "
            f"echo 'CUTOFF_OK'"
        )
        try:
            rc, out, err = proxmox_adapter.exec_host_ssh(cmd, timeout=10)
            return {"ok": rc == 0, "nic": nic, "state": "DOWN", "detail": out or err}
        except Exception as exc:
            return {"ok": False, "nic": nic, "state": "UNKNOWN", "detail": str(exc)}


network_adapter = NetworkAdapter()
