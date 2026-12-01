import base64
import hashlib
import hmac
import json
import time
from typing import Any

from app.core.config import get_settings

settings = get_settings()


class GuacAdapter:
    """
    Apache Guacamole 零客户端远程接入令牌签发与录屏路径映射器：
    自动为每个靶机节点生成包含免密凭据、会话录屏路径 (/recordings/task_{id}/node_{id}.guac)
    与 SSH 命令审计日志路径的签名连接载荷。
    """

    def issue_node_token(
        self,
        task_id: int,
        node_id: int,
        hostname: str,
        protocol: str = "ssh",
        port: int = 22,
        username: str = "root",
        password: str = "drill@123",
    ) -> dict[str, Any]:
        recording_dir = f"/recordings/task_{task_id}"
        recording_name = f"node_{node_id}_{int(time.time())}"
        recording_full_path = f"{recording_dir}/{recording_name}.guac"

        params: dict[str, str] = {
            "hostname": hostname,
            "port": str(port),
            "username": username,
            "password": password,
            "recording-path": recording_dir,
            "recording-name": recording_name,
            "create-recording-path": "true",
        }
        if protocol == "rdp":
            params["ignore-cert"] = "true"
            params["security"] = "any"
            params["resize-method"] = "display-update"
        elif protocol == "ssh":
            params["typescript-path"] = recording_dir
            params["typescript-name"] = f"{recording_name}_ssh_audit"
            params["create-typescript-path"] = "true"

        payload = {
            "username": f"drill_op_{task_id}",
            "expires": int((time.time() + 3600 * 6) * 1000),
            "connections": {
                f"target-{node_id}": {
                    "protocol": protocol,
                    "parameters": params,
                }
            },
        }
        raw_json = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        sig = hmac.new(settings.GUAC_SECRET_KEY.encode("utf-8"), raw_json, hashlib.sha256).digest()
        signed_blob = base64.urlsafe_b64encode(sig + raw_json).decode("utf-8")

        return {
            "token": signed_blob,
            "guacd_endpoint": f"{settings.GUACD_HOST}:{settings.GUACD_PORT}",
            "web_url": f"{settings.GUAC_WEB_BASE_URL}/#/?token={signed_blob}",
            "recording_path": recording_full_path,
            "protocol": protocol,
            "target": f"{hostname}:{port}",
        }


guac_adapter = GuacAdapter()
