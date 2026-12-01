from abc import ABC, abstractmethod
from typing import Any


class BaseAdapter(ABC):
    """插件式底层资源适配器抽象基类（统一定义 deploy/start/stop/reset/destroy）"""

    @abstractmethod
    def deploy(self, spec: dict[str, Any]) -> dict[str, Any]:
        """根据节点声明拉起靶机/容器/静态站，返回 instance_ref 与 IP 信息"""

    @abstractmethod
    def start(self, instance_ref: str) -> bool:
        """启动实例"""

    @abstractmethod
    def stop(self, instance_ref: str) -> bool:
        """停止实例"""

    @abstractmethod
    def reset(self, instance_ref: str, snapshot_name: str = "clean_init") -> bool:
        """秒级回滚快照还原现场"""

    @abstractmethod
    def destroy(self, instance_ref: str) -> bool:
        """彻底销毁实例并回收差分存储"""

    @abstractmethod
    def status(self, instance_ref: str) -> dict[str, Any]:
        """获取实时运行状态"""
