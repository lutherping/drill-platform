import io
import os
import sys
import tarfile
import time
from pathlib import Path
import paramiko

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
PVE_HOST = "3.3.3.1"
PVE_USER = "root"
PVE_PASS = os.environ.get("PVE_PASS", "")

if not PVE_PASS:
    sys.exit("请先设置环境变量 PVE_PASS（PVE 宿主机 root 密码）再运行本脚本。")

EXCLUDE_DIRS = {"node_modules", ".git", ".venv", "venv", "__pycache__", "storage", "recordings", "dist_ready"}


def build_project_tarball() -> bytes:
    candidates = [
        Path(r"C:\Users\lyp16\.gemini\antigravity-cli\brain\f0c216cf-3e9c-4061-93c2-8645e4949529\scratch\frontend_dist_bs"),
        ROOT / "drill-platform-frontend" / "dist_ready",
        Path(r"C:\Users\lyp16\.gemini\antigravity-cli\brain\f0c216cf-3e9c-4061-93c2-8645e4949529\scratch\frontend_dist"),
    ]
    dist_ready = next((p for p in candidates if p.is_dir() and (p / "index.html").exists()), None)
    use_dist_ready = dist_ready is not None

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for item in ["docker-compose.yml", "deploy", "drill-platform-backend", "drill-platform-frontend"]:
            src = ROOT / item
            if not src.exists():
                continue
            if src.is_file():
                tf.add(str(src), arcname=item)
            else:
                for sub in src.rglob("*"):
                    rel = sub.relative_to(ROOT)
                    rel_parts = set(rel.parts)
                    if rel_parts & EXCLUDE_DIRS:
                        continue
                    if use_dist_ready and len(rel.parts) >= 2 and rel.parts[0] == "drill-platform-frontend" and rel.parts[1] == "dist":
                        continue
                    if sub.is_file():
                        tf.add(str(sub), arcname=rel.as_posix())
        if use_dist_ready:
            for f in dist_ready.rglob("*"):
                if f.is_file():
                    arc = f"drill-platform-frontend/dist/{f.relative_to(dist_ready).as_posix()}"
                    tf.add(str(f), arcname=arc)
    return buf.getvalue()


def main() -> None:
    print("[1/4] Packaging project source tarball...", flush=True)
    tar_bytes = build_project_tarball()
    print(f"      Tarball size: {len(tar_bytes) / 1024:.1f} KB", flush=True)

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(PVE_HOST, port=22, username=PVE_USER, password=PVE_PASS, timeout=15, banner_timeout=20)
    try:
        print("[2/4] Uploading tarball to PVE -> CT-100:/opt/drill-platform...", flush=True)
        sftp = client.open_sftp()
        with sftp.file("/tmp/drill_platform_src.tar.gz", "wb") as f:
            f.write(tar_bytes)
        sftp.close()

        deploy_cmd = r"""set -e
pct push 100 /tmp/drill_platform_src.tar.gz /tmp/drill_platform_src.tar.gz
rm -f /tmp/drill_platform_src.tar.gz

pct exec 100 -- bash -c '
set -e
mkdir -p /opt/drill-platform/storage /opt/drill-platform/recordings
rm -rf /opt/drill-platform/drill-platform-frontend/dist /opt/drill-platform/drill-platform-frontend/src
tar -xzf /tmp/drill_platform_src.tar.gz -C /opt/drill-platform
rm -f /tmp/drill_platform_src.tar.gz
cd /opt/drill-platform
if [ -d drill-platform-frontend/dist ]; then
    cp -f drill-platform-frontend/Dockerfile.ct100 drill-platform-frontend/Dockerfile
fi
if docker image inspect drill-platform-backend:latest >/dev/null 2>&1; then
    cat <<EOF_FAST > drill-platform-backend/Dockerfile
FROM drill-platform-backend:latest
WORKDIR /app
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
EOF_FAST
fi
docker compose -f docker-compose.infra.yml down 2>/dev/null || true
DOCKER_BUILDKIT=0 docker compose build --no-cache frontend backend
DOCKER_BUILDKIT=0 docker compose up -d --force-recreate frontend backend
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
'
"""
        print("[3/4] Building & starting full stack in CT-100 via Docker Compose...", flush=True)
        _, stdout, stderr = client.exec_command(deploy_cmd, timeout=900)
        while True:
            line = stdout.readline()
            if not line:
                break
            print(line.rstrip(), flush=True)
        rc = stdout.channel.recv_exit_status()
        err = stderr.read().decode("utf-8", errors="replace").strip()
        if rc != 0:
            print(f"[ERROR rc={rc}]\n{err}", flush=True)
            sys.exit(rc)

        print("[4/4] Verifying live HTTP & API endpoints on CT-100 (https://3.3.3.2)...", flush=True)
        verify_cmd = r"""
for i in $(seq 1 20); do
    if curl -fsS http://3.3.3.2:8000/health >/dev/null 2>&1; then
        break
    fi
    sleep 2
done
echo "=== Backend /health ==="
curl -fsS http://3.3.3.2:8000/health ; echo ""
echo "=== Frontend HTTPS 443 ==="
curl -kfsSI https://3.3.3.2/ | head -n 5
"""
        _, v_out, _ = client.exec_command(verify_cmd, timeout=60)
        print(v_out.read().decode("utf-8", errors="replace"), flush=True)
    finally:
        client.close()


if __name__ == "__main__":
    main()
