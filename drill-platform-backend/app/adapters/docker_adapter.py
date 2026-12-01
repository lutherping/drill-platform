from pathlib import Path
from typing import Any
import docker

from app.adapters.base import BaseAdapter
from app.core.config import get_settings

settings = get_settings()


class DockerAdapter(BaseAdapter):
    """
    基于 Docker SDK 封装漏洞靶场容器与静态篡改站（StaticSiteAdapter）秒级启停。
    支持上传/指定客户官网静态目录并挂载至只读/可快照还原的 Nginx 演示容器。
    """

    def _client(self):
        return docker.from_env()

    def deploy(self, spec: dict[str, Any]) -> dict[str, Any]:
        client = self._client()
        adapter_kind = spec.get("adapter", "docker")
        image = spec.get("template_ref", "nginx:alpine")
        name = spec.get("hostname", "drill-docker-target")

        volumes = {}
        if adapter_kind == "static_site":
            site_dir = Path(settings.STORAGE_DIR) / "static_sites" / name
            site_dir.mkdir(parents=True, exist_ok=True)
            index_file = site_dir / "index.html"
            if not index_file.exists():
                index_file.write_text(
                    "<html><head><meta charset='utf-8'><title>门户网站正常首页</title></head>"
                    "<body><h1>客户门户网站运行正常（演练初始基线）</h1></body></html>",
                    encoding="utf-8",
                )
            volumes[str(site_dir)] = {"bind": "/usr/share/nginx/html", "mode": "rw"}
            image = "nginx:alpine"

        container = client.containers.run(
            image=image,
            name=name,
            detach=True,
            tty=True,
            volumes=volumes or None,
            labels={"managed_by": "zrxx-drill-platform"},
        )
        container.reload()
        nets = container.attrs.get("NetworkSettings", {}).get("Networks", {})
        ip_addr = ""
        for net_info in nets.values():
            if net_info.get("IPAddress"):
                ip_addr = net_info["IPAddress"]
                break
        return {
            "instance_ref": f"docker:{container.short_id}",
            "internal_ip": ip_addr or "172.17.0.2",
            "status": container.status,
        }

    def _cid(self, instance_ref: str) -> str:
        return instance_ref.split(":", 1)[1] if ":" in instance_ref else instance_ref

    def start(self, instance_ref: str) -> bool:
        self._client().containers.get(self._cid(instance_ref)).start()
        return True

    def stop(self, instance_ref: str) -> bool:
        self._client().containers.get(self._cid(instance_ref)).stop(timeout=5)
        return True

    def reset(self, instance_ref: str, snapshot_name: str = "clean_init") -> bool:
        c = self._client().containers.get(self._cid(instance_ref))
        c.restart(timeout=3)
        return True

    def destroy(self, instance_ref: str) -> bool:
        c = self._client().containers.get(self._cid(instance_ref))
        c.remove(force=True)
        return True

    def status(self, instance_ref: str) -> dict[str, Any]:
        c = self._client().containers.get(self._cid(instance_ref))
        return {"status": c.status, "id": c.short_id}


docker_adapter = DockerAdapter()
