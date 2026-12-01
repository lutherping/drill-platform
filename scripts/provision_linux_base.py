import os
import sys
import time
import paramiko

sys.stdout.reconfigure(encoding="utf-8")

PVE_HOST = "3.3.3.1"
PVE_USER = "root"
PVE_PASS = os.environ.get("PVE_PASS", "")

if not PVE_PASS:
    sys.exit("请先设置环境变量 PVE_PASS（PVE 宿主机 root 密码）再运行本脚本。")

SCRIPT = r"""set -e

echo "[Linux-1/5] Configuring IPv4 forwarding & NAT (3.3.3.0/24 -> vmbr3) on PVE..."
echo "net.ipv4.ip_forward=1" > /etc/sysctl.d/99-zrxx-forward.conf
sysctl -p /etc/sysctl.d/99-zrxx-forward.conf >/dev/null
iptables -t nat -C POSTROUTING -s 3.3.3.0/24 -o vmbr3 -j MASQUERADE 2>/dev/null || \
    iptables -t nat -A POSTROUTING -s 3.3.3.0/24 -o vmbr3 -j MASQUERADE

if ! grep -q "MASQUERADE" /etc/network/interfaces; then
    cat << 'EOF' >> /etc/network/interfaces

# NAT for vmbr0 lab/base VMs to access internet via vmbr3
post-up echo 1 > /proc/sys/net/ipv4/ip_forward
post-up iptables -t nat -C POSTROUTING -s 3.3.3.0/24 -o vmbr3 -j MASQUERADE 2>/dev/null || iptables -t nat -A POSTROUTING -s 3.3.3.0/24 -o vmbr3 -j MASQUERADE
EOF
fi

echo "[Linux-2/5] Downloading Debian 12 Generic Cloud Image (full kernel)..."
mkdir -p /var/lib/vz/template/cache
cd /var/lib/vz/template/cache
if [ ! -s debian-12-generic-amd64.qcow2 ]; then
    aria2c -x 16 -s 16 -k 1M --file-allocation=none --allow-overwrite=true \
        -o debian-12-generic-amd64.qcow2 \
        "https://cloud.debian.org/images/cloud/bookworm/latest/debian-12-generic-amd64.qcow2"
fi
ls -lh /var/lib/vz/template/cache/debian-12-generic-amd64.qcow2

echo "[Linux-3/5] Creating VM 201 (base-debian12) on local-lvm..."
if qm status 201 >/dev/null 2>&1; then
    qm stop 201 --skiplock 1 >/dev/null 2>&1 || true
    qm destroy 201 --purge 1 --destroy-unreferenced-disks 1
fi

qm create 201 \
    --name base-debian12 \
    --description "基础 Linux 靶机母版 (Debian 12 KVM / root:drill@123 / 预装SSH+Docker+QGA)" \
    --ostype l26 \
    --cpu host \
    --cores 2 \
    --memory 4096 \
    --scsihw virtio-scsi-single \
    --net0 virtio,bridge=vmbr0 \
    --agent enabled=1 \
    --serial0 socket

qm importdisk 201 /var/lib/vz/template/cache/debian-12-generic-amd64.qcow2 local-lvm >/dev/null
qm set 201 --scsi0 local-lvm:vm-201-disk-0,discard=on,ssd=1
qm resize 201 scsi0 40G
qm set 201 --ide2 local-lvm:cloudinit
qm set 201 --boot order=scsi0
qm set 201 --ciuser root --cipassword 'drill@123' --ipconfig0 ip=3.3.3.101/24,gw=3.3.3.1 --nameserver "223.5.5.5 114.114.114.114"

# Enable root password SSH login via temporary ssh key so we can provision cleanly
mkdir -p /root/.ssh
if [ ! -f /root/.ssh/id_ed25519 ]; then
    ssh-keygen -t ed25519 -N "" -f /root/.ssh/id_ed25519 >/dev/null
fi
qm set 201 --sshkeys /root/.ssh/id_ed25519.pub

echo "[Linux-4/5] Booting VM 201 and installing QGA, SSH, Docker & build tools..."
qm start 201

for i in $(seq 1 45); do
    if ssh -o StrictHostKeyChecking=no -o ConnectTimeout=2 root@3.3.3.101 "echo up" >/dev/null 2>&1; then
        break
    fi
    sleep 2
done

ssh -o StrictHostKeyChecking=no root@3.3.3.101 'bash -s' << 'REMOTE_EOF'
set -e
export DEBIAN_FRONTEND=noninteractive

# Switch to fast USTC Debian 12 mirrors
if [ -f /etc/apt/sources.list.d/debian.sources ]; then
    sed -i 's|http://deb.debian.org|https://mirrors.ustc.edu.cn|g; s|http://security.debian.org|https://mirrors.ustc.edu.cn|g' /etc/apt/sources.list.d/debian.sources
elif [ -f /etc/apt/sources.list ]; then
    sed -i 's|http://deb.debian.org|https://mirrors.ustc.edu.cn|g; s|http://security.debian.org|https://mirrors.ustc.edu.cn|g' /etc/apt/sources.list
fi

# Enable root password SSH login
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
rm -f /etc/ssh/sshd_config.d/*.conf
echo "PermitRootLogin yes" > /etc/ssh/sshd_config.d/99-root-login.conf
echo "PasswordAuthentication yes" >> /etc/ssh/sshd_config.d/99-root-login.conf
echo "root:drill@123" | chpasswd
systemctl restart ssh

# Install QEMU Guest Agent, Docker, and common environment building tools
apt-get update -qq
apt-get install -y -qq \
    qemu-guest-agent \
    docker.io \
    docker-compose \
    curl wget vim git unzip zip net-tools iproute2 iputils-ping dnsutils tcpdump nmap \
    python3 python3-pip python3-venv

mkdir -p /etc/docker
cat << 'DOCKER_EOF' > /etc/docker/daemon.json
{
  "registry-mirrors": ["https://docker.1ms.run"],
  "log-driver": "json-file",
  "log-opts": {"max-size": "20m", "max-file": "3"}
}
DOCKER_EOF

systemctl enable --now qemu-guest-agent
systemctl enable --now docker
apt-get clean
REMOTE_EOF

echo "[Linux-5/5] Verifying QEMU Guest Agent & creating clean snapshot 'init'..."
sleep 3
qm agent 201 ping
qm snapshot 201 init --description "Clean Debian 12 Base (root/drill@123, SSH, Docker, QGA)"
echo "=== LINUX BASE VM 201 READY (3.3.3.101) ==="
"""


def main() -> None:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PVE_HOST, 22, PVE_USER, PVE_PASS, timeout=10)
    try:
        _, stdout, stderr = c.exec_command(SCRIPT, timeout=900)
        for line in iter(stdout.readline, ""):
            print(line.rstrip(), flush=True)
        rc = stdout.channel.recv_exit_status()
        err = stderr.read().decode("utf-8", errors="replace").strip()
        if rc != 0:
            print(f"[ERROR rc={rc}]\n{err}", flush=True)
            sys.exit(rc)
    finally:
        c.close()


if __name__ == "__main__":
    main()
