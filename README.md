# 便携式网络安全应急演练一体机（离线驻场演练箱）

本项目严格依据 [开发手册.md](./开发手册.md) 落地实现，面向 **4 网口迷你工控机 + Proxmox VE 9.x 虚拟化底座**，提供 **100% 离线驻场自治**、**LVM-Thin 3 秒链接克隆靶场**、**历史方案只读保护与专属派生（Word/PDF）** 以及 **ETH1 客户生产网三级内核硬熔断** 全闭环能力。

---

## 界面预览

![演练场景库](docs/screenshots/scenario-library.jpg)

演练场景库按攻击类型组织场景快照（Web 漏洞 / 病毒木马 / 数据泄露等），每个场景可查看承载靶机、具体快照列表与访问方式，并一键选择快照拉起靶场。

## 一、 工程目录结构

```text
zrxx/
├── docker-compose.yml              # CT-100 底座全栈统一编排（MySQL 8 / Redis 7 / MinIO / guacd / Backend / Frontend）
├── scripts/
│   └── deploy_to_ct100.py          # 一键将本地前后端源码同步构建部署至 PVE CT-100 (3.3.3.2)
├── drill-platform-backend/         # Python 3.12 + FastAPI + SQLAlchemy 2.0 核心业务后端
│   ├── app/
│   │   ├── api/v1/                 # auth / customers / scenarios / solutions / deployments / workbench / sync
│   │   ├── core/                   # 配置、JWT 鉴权、WebSocket 广播、开机防断电自愈 (BootCheck)
│   │   ├── models/                 # MVP 12 张核心数据表 ORM 定义
│   │   ├── schemas/                # Pydantic 校验与声明式 Scenario Manifest JSON Schema
│   │   ├── adapters/               # ProxmoxAdapter / DockerAdapter / InjectorAdapter / NetworkAdapter / GuacAdapter
│   │   ├── services/               # docxtpl + LibreOffice 文档渲染引擎与初始种子数据
│   │   └── tasks/                  # 异步拓扑拉起引擎与 10 秒看门狗巡检（TTL 断口 & 超时回收）
│   ├── Dockerfile
│   └── requirements.txt
└── drill-platform-frontend/        # Vue 3 + TypeScript + Vite + Element Plus 纯离线前端（零外网 CDN）
    ├── src/
    │   ├── layouts/MainLayout.vue  # 常驻四色网口状态栏 + 红色“紧急熔断断网”按钮 + 一键安全关机
    │   └── views/                  # 态势自检总览 / 场景编排库 / 方案复用派生 / 零客户端工作台 / 红口熔断审计
    ├── nginx.conf
    └── Dockerfile
```

---

## 二、 硬件网口与底座地址对照

| 物理网口 | PVE 网桥 | 角色定位 | 当前地址与访问方式 |
| --- | --- | --- | --- |
| `nic0` (`ETH0`) | `vmbr0` | **[绿口] 现场参演与管理专口** | PVE 宿主机：`https://3.3.3.1:8006`；**演练平台 Web 入口：`http://3.3.3.2`** |
| `nic1` (`ETH1`) | `vmbr1` | **[红口] 客户演练受控口** | 默认物理 `DOWN`（支持 `VLAN Aware`），仅授权后由 `nftables` 白名单 + `tc` 限速解锁 |
| `nic2` (`ETH2`) | `vmbr2` | **[黄口] 镜像监听 / 第二演练口** | 默认无 IP，按场景启用 SPAN 抓包或第二网段 |
| `nic3` (`ETH3`) | `vmbr3` | **[蓝口] 公司维护与同步口** | 回公司插办公网同步镜像与归档包（去客户现场拔线贴封条） |
| 盒内虚拟网 | `vmbr10+` | **纯盒内 SDN 隔离交换机** | 按场景自动创建（不绑任何物理网卡，高危模拟流量零外泄） |

---

## 三、 预置登录账号

- **平台超级管理员**：`admin` / `admin123`
- **现场演练导调长**：`director` / `drill123`
- **蓝军应急处置员**：`operator` / `drill123`

---

## 四、 一键同步部署至 PVE `CT-100`

在开发机执行以下命令，自动打包前后端源码推送至 `CT-100` 并完成容器化构建启动：

```powershell
python scripts/deploy_to_ct100.py
```

---

## 五、 配置与密钥

- 根目录 `cp .env.example .env` 后填入 MySQL / PVE 密码，`docker compose` 会自动读取并注入。
  `docker-compose.yml` 里所有密码都写成 `${VAR:-CHANGE_ME}`，仓库中不再保存真实凭据。
- 后端本地开发：`cp drill-platform-backend/.env.example drill-platform-backend/.env` 后填写。
- 前端 HTTPS：`drill-platform-frontend/ssl/server.key` 不入库，克隆后按 `ssl/README.md` 生成自签名证书。
- PVE 部署脚本从环境变量读取密码：PowerShell `$env:PVE_PASS="***"`，Linux `export PVE_PASS=***`。
- `app/services/seed_data.py`、`range_seed.py` 里的靶机账号是演示种子数据，不是真实设施凭据。
