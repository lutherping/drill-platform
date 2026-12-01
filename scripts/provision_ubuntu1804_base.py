import sys
import os
import paramiko

PVE_PASS = os.environ.get("PVE_PASS", "")

if not PVE_PASS:
    sys.exit("请先设置环境变量 PVE_PASS（PVE 宿主机 root 密码）再运行本脚本。")

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT = r"""set -e

echo "[Ubuntu18-1/6] Ensuring VM 201 fast-boot (no wait-online 120s hang on unplugged vmbr1) & downloading Ubuntu 18.04 image..."
mkdir -p /var/lib/vz/template/cache

if ! qm status 201 | grep -q "running"; then
    qm start 201
fi

for i in $(seq 1 70); do
    if qm agent 201 ping >/dev/null 2>&1; then
        break
    fi
    sleep 2
done

# Fix systemd-networkd-wait-online 120s boot delay on VM 201 when vmbr1 has no DHCP server!
qm guest exec 201 -- timeout 30 bash -c '
cat << "NET_EOF" > /etc/systemd/network/80-extra-nics-dhcp.network
[Match]
Name=ens* enp* eth1* eth2* eth3*

[Link]
RequiredForOnline=no

[Network]
DHCP=yes
IPv6AcceptRA=yes

[DHCPv4]
ClientIdentifier=mac
UseDNS=yes
UseRoutes=yes
RouteMetric=100
NET_EOF
systemctl mask systemd-networkd-wait-online.service >/dev/null 2>&1 || true
systemctl restart systemd-networkd
' >/dev/null

if [ ! -s /var/lib/vz/template/cache/bionic-server-cloudimg-amd64.img ] || [ $(stat -c%s /var/lib/vz/template/cache/bionic-server-cloudimg-amd64.img) -lt 300000000 ]; then
    echo "[Ubuntu18-2/6] Downloading bionic-server-cloudimg-amd64.img via VM 201..."
    qm guest exec 201 -- timeout 600 bash -c '
set -e
export DEBIAN_FRONTEND=noninteractive
if ! command -v aria2c >/dev/null 2>&1; then
    apt-get update -qq && apt-get install -y -qq aria2
fi

MIRRORS=(
    "https://mirrors.tuna.tsinghua.edu.cn/ubuntu-cloud-images/bionic/current/bionic-server-cloudimg-amd64.img"
    "https://mirrors.nju.edu.cn/ubuntu-cloud-images/bionic/current/bionic-server-cloudimg-amd64.img"
    "https://mirrors.bfsu.edu.cn/ubuntu-cloud-images/bionic/current/bionic-server-cloudimg-amd64.img"
    "https://cloud-images.ubuntu.com/bionic/current/bionic-server-cloudimg-amd64.img"
)

CHOSEN=""
for u in "${MIRRORS[@]}"; do
    code=$(curl -sIL -m 6 -o /dev/null -w "%{http_code}" "$u" || true)
    if [ "$code" = "200" ]; then
        CHOSEN="$u"
        break
    fi
done
if [ -z "$CHOSEN" ]; then
    CHOSEN="https://cloud-images.ubuntu.com/bionic/current/bionic-server-cloudimg-amd64.img"
fi
echo "Downloading from: $CHOSEN"
aria2c -U "Mozilla/5.0" -x 8 -s 8 -k 1M --file-allocation=none --allow-overwrite=true -d /tmp -o bionic-server-cloudimg-amd64.img "$CHOSEN" || \
curl -fL --retry 3 -o /tmp/bionic-server-cloudimg-amd64.img "$CHOSEN" || \
aria2c -U "Mozilla/5.0" -x 16 -s 16 -k 1M --file-allocation=none --allow-overwrite=true -d /tmp -o bionic-server-cloudimg-amd64.img "https://cloud-images.ubuntu.com/bionic/current/bionic-server-cloudimg-amd64.img"
'
    scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null root@3.3.3.101:/tmp/bionic-server-cloudimg-amd64.img /var/lib/vz/template/cache/bionic-server-cloudimg-amd64.img
    qm guest exec 201 -- rm -f /tmp/bionic-server-cloudimg-amd64.img >/dev/null || true
fi

# Refresh VM 201 snapshot with fast-boot fix and shut VM 201 back down cleanly
qm delsnapshot 201 init >/dev/null 2>&1 || true
qm snapshot 201 init --description "Clean Debian 12 Base (fast-boot, eth0=3.3.3.101 + auto-DHCP)"
qm shutdown 201 --timeout 20 || qm stop 201 || true

ls -lh /var/lib/vz/template/cache/bionic-server-cloudimg-amd64.img

echo "[Ubuntu18-3/6] Rebuilding VM 205 (base-ubuntu18.04) on local-lvm..."
if qm status 205 >/dev/null 2>&1; then
    qm stop 205 --skiplock 1 >/dev/null 2>&1 || true
    qm destroy 205 --purge 1 --destroy-unreferenced-disks 1
fi

qm create 205 \
    --name base-ubuntu18.04 \
    --description "基础 Ubuntu 18.04 LTS 靶机母版 (root:drill@123 / 3.3.3.105 / 预装SSH+Docker+QGA+多网卡DHCP)" \
    --ostype l26 \
    --cpu host \
    --sockets 1 \
    --cores 4 \
    --memory 4096 \
    --scsihw virtio-scsi-single \
    --net0 virtio,bridge=vmbr0 \
    --net1 virtio,bridge=vmbr1,firewall=1 \
    --net2 virtio,bridge=vmbr2,firewall=1 \
    --agent enabled=1 \
    --serial0 socket

qm importdisk 205 /var/lib/vz/template/cache/bionic-server-cloudimg-amd64.img local-lvm >/dev/null
qm set 205 --scsi0 local-lvm:vm-205-disk-0,discard=on,ssd=1
qm resize 205 scsi0 40G
qm set 205 --ide2 local-lvm:cloudinit
qm set 205 --boot order=scsi0
qm set 205 --ciuser root --cipassword 'drill@123' --ipconfig0 ip=3.3.3.105/24 --nameserver "223.5.5.5 114.114.114.114"
qm set 205 --sshkeys /root/.ssh/id_ed25519.pub

echo "[Ubuntu18-4/6] Starting VM 205 and waiting for SSH on 3.3.3.105..."
qm start 205

for i in $(seq 1 90); do
    if ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=2 root@3.3.3.105 "echo up" >/dev/null 2>&1; then
        break
    fi
    sleep 2
done

echo "[Ubuntu18-5/6] Configuring multi-NIC fast-boot DHCP, root SSH, USTC bionic mirrors, QGA & Docker..."
ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null root@3.3.3.105 'bash -s' << 'UBU_EOF'
set -e
export DEBIAN_FRONTEND=noninteractive

cloud-init status --wait >/dev/null 2>&1 || true

# 1. Enable auto-DHCP on extra NICs WITHOUT blocking boot when vmbr1 is unplugged!
mkdir -p /etc/systemd/network
cat << 'NET_EOF' > /etc/systemd/network/80-extra-nics-dhcp.network
[Match]
Name=ens* enp* eth1* eth2* eth3*

[Link]
RequiredForOnline=no

[Network]
DHCP=yes
IPv6AcceptRA=yes

[DHCPv4]
ClientIdentifier=mac
UseDNS=yes
UseRoutes=yes
RouteMetric=100
NET_EOF

systemctl mask systemd-networkd-wait-online.service >/dev/null 2>&1 || true
netplan generate || true
systemctl restart systemd-networkd
systemctl restart systemd-resolved || true
sleep 5

# 2. Enable root password login over SSH
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
rm -f /etc/ssh/sshd_config.d/*.conf 2>/dev/null || true
sed -i 's/^.*ssh-ed25519/ssh-ed25519/' /root/.ssh/authorized_keys 2>/dev/null || true
echo "root:drill@123" | chpasswd
systemctl restart ssh

# 3. Switch Ubuntu 18.04 (bionic) APT sources to fast USTC HTTP/HTTPS mirrors
cat << 'APT_EOF' > /etc/apt/sources.list
deb http://mirrors.ustc.edu.cn/ubuntu/ bionic main restricted universe multiverse
deb http://mirrors.ustc.edu.cn/ubuntu/ bionic-updates main restricted universe multiverse
deb http://mirrors.ustc.edu.cn/ubuntu/ bionic-backports main restricted universe multiverse
deb http://mirrors.ustc.edu.cn/ubuntu/ bionic-security main restricted universe multiverse
APT_EOF

while fuser /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock /var/lib/apt/lists/lock >/dev/null 2>&1; do
    sleep 2
done

apt-get -o DPkg::Lock::Timeout=120 update -qq
apt-get -o DPkg::Lock::Timeout=120 install -y -qq \
    apt-transport-https ca-certificates \
    qemu-guest-agent \
    docker.io \
    docker-compose \
    curl wget vim git unzip zip net-tools iproute2 iputils-ping dnsutils tcpdump \
    python3 python3-pip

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

echo "--- Ubuntu 18.04 Internal Verification ---"
lsb_release -ds
ip -4 -br addr show
ip -4 route show
ping -c 2 -W 2 3.3.3.1
ping -c 2 -W 2 223.5.5.5
UBU_EOF

echo "[Ubuntu18-6/6] Verifying QGA & creating clean snapshot 'init' on VM 205..."
sleep 3
qm agent 205 ping
qm snapshot 205 init --description "Clean Ubuntu 18.04 LTS Base (root/drill@123, 3.3.3.105, SSH, Docker, QGA)"
echo "=== UBUNTU 18.04 BASE VM 205 COMPLETE (3.3.3.105) ==="
"""


def main() -> None:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect("3.3.3.1", 22, "root", PVE_PASS, timeout=10)
    try:
        _, stdout, stderr = c.exec_command(SCRIPT, timeout=1200)
        for line in iter(stdout.readline, ""):
            print(line.rstrip(), flush=True)
        rc = stdout.channel.recv_exit_status()
        if rc != 0:
            print(f"[ERROR rc={rc}]\n" + stderr.read().decode("utf-8", "replace"), flush=True)
            sys.exit(rc)
    finally:
        c.close()


if __name__ == "__main__":
    main()
