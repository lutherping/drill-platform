from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "便携式网络安全应急演练一体机平台"
    APP_VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = False

    # JWT Security
    SECRET_KEY: str = "CHANGE_ME_JWT_SECRET"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12

    # Database (MySQL 8 in CT-100, with SQLite fallback for local standalone test)
    DATABASE_URL: str = "mysql+pymysql://drill:CHANGE_ME@127.0.0.1:3306/drill_platform?charset=utf8mb4"

    # Redis & Celery
    REDIS_URL: str = "redis://127.0.0.1:6379/0"

    # MinIO Object Storage
    MINIO_ENDPOINT: str = "127.0.0.1:9000"
    MINIO_ACCESS_KEY: str = "CHANGE_ME"
    MINIO_SECRET_KEY: str = "CHANGE_ME"
    MINIO_SECURE: bool = False
    MINIO_BUCKET_DOCS: str = "drill-docs"
    MINIO_BUCKET_ASSETS: str = "drill-assets"
    MINIO_BUCKET_RECORDINGS: str = "drill-recordings"

    # Local storage fallback/workspace for generated docs & templates
    STORAGE_DIR: str = str(Path(__file__).resolve().parents[2] / "storage")

    # Proxmox VE 9.x Host Configuration
    PVE_HOST: str = "3.3.3.1"
    PVE_PORT: int = 8006
    PVE_NODE: str = "zrxx"
    PVE_USER: str = "root@pam"
    PVE_PASSWORD: str = "CHANGE_ME"
    PVE_TOKEN_NAME: str = ""
    PVE_TOKEN_VALUE: str = ""
    PVE_VERIFY_SSL: bool = False
    PVE_SSH_PORT: int = 22
    PVE_SSH_USER: str = "root"
    PVE_SSH_PASSWORD: str = "CHANGE_ME"
    PVE_STORAGE_LVM: str = "local-lvm"
    PVE_STORAGE_ISO: str = "local"

    # Four-NIC Physical Mapping (aligned with PVE nic0~nic3)
    NIC_GREEN_MGMT: str = "nic0"     # vmbr0 - 现场参演与管理专口
    NIC_RED_CONTROL: str = "nic1"    # vmbr1 - 客户演练受控口 (三级硬熔断目标)
    NIC_YELLOW_SPAN: str = "nic2"    # vmbr2 - 镜像监听 / 第二演练口
    NIC_BLUE_SYNC: str = "nic3"      # vmbr3 - 公司维护与同步口
    BRIDGE_RED: str = "vmbr1"

    # Apache Guacamole Gateway
    GUACD_HOST: str = "127.0.0.1"
    GUACD_PORT: int = 4822
    GUAC_WEB_BASE_URL: str = "/guacamole"
    GUAC_SECRET_KEY: str = "CHANGE_ME_GUAC_SECRET"  # 128-bit hex key

    # LibreOffice binary path (auto-detected if empty)
    LIBREOFFICE_BIN: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
