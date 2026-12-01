import os
import sys
import paramiko

sys.stdout.reconfigure(encoding="utf-8")

PVE_HOST = "3.3.3.1"
PVE_USER = "root"
PVE_PASS = os.environ.get("PVE_PASS", "")

if not PVE_PASS:
    sys.exit("请先设置环境变量 PVE_PASS（PVE 宿主机 root 密码）再运行本脚本。")

SCRIPT = r"""set -e
mkdir -p /var/lib/vz/template/iso
cd /var/lib/vz/template/iso

echo "[ISO-1/2] Downloading VirtIO-Win ISO (stable)..."
if [ ! -s virtio-win.iso ] || [ $(stat -c%s virtio-win.iso) -lt 500000000 ]; then
    aria2c -x 16 -s 16 -k 1M --file-allocation=none --allow-overwrite=true \
        -o virtio-win.iso \
        "https://fedorapeople.org/groups/virt/virtio-win/direct-downloads/stable-virtio/virtio-win.iso"
fi
ls -lh virtio-win.iso

echo "[ISO-2/2] Downloading Windows Server 2022 Evaluation (zh-CN) Official ISO..."
if [ ! -s WinServer2022_zh-cn.iso ] || [ $(stat -c%s WinServer2022_zh-cn.iso) -lt 5000000000 ]; then
    aria2c -x 16 -s 16 -k 1M --file-allocation=none --allow-overwrite=true \
        -o WinServer2022_zh-cn.iso \
        "https://go.microsoft.com/fwlink/p/?LinkID=2195280&clcid=0x804&culture=zh-cn&country=CN"
fi
ls -lh WinServer2022_zh-cn.iso

echo "=== Inspecting Windows WIM Image Indexes ==="
mkdir -p /mnt/winiso /mnt/virtioiso
mount -o loop,ro /var/lib/vz/template/iso/WinServer2022_zh-cn.iso /mnt/winiso
wimlib-imagex info /mnt/winiso/sources/install.wim | grep -E "Index:|Name:|Display Name:|Description:" || true
umount /mnt/winiso

mount -o loop,ro /var/lib/vz/template/iso/virtio-win.iso /mnt/virtioiso
ls -d /mnt/virtioiso/*/2k22/amd64 /mnt/virtioiso/guest-agent/* /mnt/virtioiso/*.msi 2>/dev/null || true
umount /mnt/virtioiso
echo "=== WINDOWS ISOS READY ==="
"""


def main() -> None:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PVE_HOST, 22, PVE_USER, PVE_PASS, timeout=10)
    try:
        _, stdout, stderr = c.exec_command(SCRIPT, timeout=3600)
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
