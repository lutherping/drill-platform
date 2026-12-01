<template>
  <div v-loading="loading" class="infra-page">
    <!-- 顶部：动态 PVE 虚拟化管理后台免管理口直达横幅 -->
    <section class="range-panel pve-portal-banner">
      <div class="portal-left">
        <div class="portal-badge">PVE 9.2 HYPERVISOR PORTAL</div>
        <h2 class="portal-title">Proxmox VE 虚拟化底层管理控制台（免插管理口动态代理入口）</h2>
        <p class="portal-desc">
          现场演练无需单独插接第 1 口（3.3.3.1 管理口）：系统已内置 HTTPS + WebSocket 动态反向代理通道，自动跟随您当前访问平台的动态/静态 IP 转发至底层
          <span class="mono cyan">3.3.3.1:8006</span>（完整支持虚拟机配置、快照管理及 noVNC 远程桌面控制台）。
        </p>
      </div>
      <div class="portal-actions">
        <a
          :href="pveDynamicUrl"
          target="_blank"
          rel="noopener noreferrer"
          class="btn-cyber primary portal-main-btn"
        >
          🖥️ 进入 PVE 管理后台 ({{ currentHost }}:8006) ↗
        </a>
        <div class="portal-sub-links">
          <button class="mini-link-btn" @click="copyText(pveDynamicUrl, 'PVE 动态管理地址已复制')">
            复制动态入口
          </button>
          <a
            href="https://3.3.3.1:8006"
            target="_blank"
            rel="noopener noreferrer"
            class="mini-link-btn"
            title="已插接第1口管理网线(3.3.3.x)时可直接访问"
          >
            管理口直连 (3.3.3.1:8006) ↗
          </a>
        </div>
      </div>
    </section>

    <!-- 硬件底座实时指标卡 -->
    <section class="metrics-row">
      <div class="range-panel metric-card">
        <div class="m-label">PVE 虚拟化宿主机节点</div>
        <div class="m-val cyan">{{ pve.node || 'zrxx' }} ({{ pve.host || '3.3.3.1' }})</div>
        <div class="m-sub">{{ pve.pve_version || 'PVE 9.2' }} · {{ pve.online ? '在线' : '离线' }}</div>
      </div>

      <div class="range-panel metric-card">
        <div class="m-label">处理器与实时负载</div>
        <div class="m-val">{{ Number(pve.cpu_percent || 0).toFixed(1) }}%</div>
        <div class="m-sub">{{ pve.cpu_model || `${pve.cpu_cores || '-'} 核处理器` }}</div>
      </div>

      <div class="range-panel metric-card">
        <div class="m-label">物理内存与存储池</div>
        <div class="m-val emerald">{{ pve.mem_used_gb ?? 0 }} / {{ pve.mem_total_gb ?? 0 }} GB</div>
        <div class="m-sub">LVM-Thin 可用：{{ lvmAvailGb }} GB</div>
      </div>

      <div class="range-panel metric-card">
        <div class="m-label">已纳管虚拟机与快照</div>
        <div class="m-val">{{ allGuests.length }} 台实例 · {{ totalSnapshots }} 个快照</div>
        <div class="m-sub">
          <button class="refresh-inline" @click="fetchInventory(true)">↻ 刷新虚拟机、快照与备注</button>
        </div>
      </div>
    </section>

    <!-- PVE 虚拟机与 LXC 容器全量清单（含双网卡、快照及快照备注、虚拟机备注） -->
    <section class="range-panel">
      <div class="sec-head">
        <div>
          <h2 class="sec-title">PVE 宿主机虚拟机 (QEMU) 与系统容器 (LXC) 全景清单</h2>
          <p class="sec-sub">
            实时同步 PVE 底层全部虚拟机、网卡桥接关系、已拍摄快照及备注说明；可在【演练场景库】或【WAF 防护设备】中直接绑定对应 VMID 与快照
          </p>
        </div>
      </div>

      <el-table :data="allGuests" style="width: 100%; margin-top: 14px" row-key="vmid">
        <el-table-column prop="vmid" label="VMID" width="82">
          <template #default="{ row }">
            <span class="mono vmid-txt">#{{ row.vmid }}</span>
          </template>
        </el-table-column>

        <el-table-column label="名称与类型" min-width="175">
          <template #default="{ row }">
            <div class="vm-name-cell">
              <span class="vm-name-main">{{ row.name }}</span>
              <div class="vm-meta-line">
                <span class="type-pill" :class="row.type">
                  {{ row.type === 'lxc' ? 'LXC 容器' : 'QEMU 虚机' }}
                </span>
                <span v-if="row.ostype" class="os-pill">{{ formatOs(row.ostype) }}</span>
              </div>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="状态 / 资源" width="135">
          <template #default="{ row }">
            <div class="state-line">
              <span class="status-dot" :class="row.status === 'running' ? 'running' : 'stopped'"></span>
              <span :class="row.status === 'running' ? 'st-run' : 'st-stop'">{{ row.status }}</span>
            </div>
            <div class="res-sub">
              {{ row.cpus ? `${row.cpus} 核 · ` : '' }}{{ row.mem_mb ? `${(row.mem_mb / 1024).toFixed(1)} GB` : '-' }}
            </div>
          </template>
        </el-table-column>

        <el-table-column label="网卡桥接拓扑" min-width="195">
          <template #default="{ row }">
            <div v-if="(row.nics || []).length" class="nic-tags">
              <span
                v-for="nic in row.nics"
                :key="nic.iface"
                class="nic-chip"
                :class="bridgeTheme(nic.bridge)"
              >
                {{ nic.iface }}: {{ bridgeShort(nic.bridge) }}
              </span>
            </div>
            <span v-else class="muted-note">-</span>
          </template>
        </el-table-column>

        <el-table-column label="快照列表 (快照名与快照备注)" min-width="290">
          <template #default="{ row }">
            <div v-if="(row.snapshots || []).length" class="snap-list">
              <div v-for="sn in row.snapshots" :key="sn.name" class="snap-item">
                <span class="snap-name mono">📸 {{ sn.name }}</span>
                <span v-if="sn.has_vmstate" class="ram-badge" title="包含运行内存状态">RAM</span>
                <span v-if="sn.description" class="snap-desc">{{ sn.description }}</span>
              </div>
            </div>
            <span v-else class="muted-note">暂无快照</span>
          </template>
        </el-table-column>

        <el-table-column label="虚拟机备注与平台角色" min-width="250">
          <template #default="{ row }">
            <div class="remark-cell">
              <div v-if="row.description" class="vm-remark">{{ row.description }}</div>
              <div class="role-line">
                <span v-if="Number(row.vmid) === 100" class="protect-tag">
                  🛡️ 平台底座容器 (受保护，禁止关停)
                </span>
                <span v-else-if="row.template || Number(row.vmid) >= 200" class="tpl-tag">
                  📦 基础母版 / 备用系统镜像
                </span>
                <span v-else class="avail-tag">
                  ✓ 实战演练承载靶机 / 内置 WAF 节点
                </span>
              </div>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <!-- 双栏：网桥映射 + 本地 Docker 靶标镜像 -->
    <div class="bottom-grid">
      <section class="range-panel">
        <h2 class="sec-title">物理网口与虚拟交换网桥拓扑</h2>
        <p class="sec-sub">现场接入客户交换机时，将网线插入对应物理口，并在启动场景时选择对应网桥即可</p>

        <el-table :data="bridges" style="width: 100%; margin-top: 12px">
          <el-table-column prop="bridge" label="网桥名" width="110" />
          <el-table-column prop="state" label="状态" width="100" />
          <el-table-column label="当前宿主机地址" width="190">
            <template #default="{ row }">
              <span class="mono">{{ (row.ips || []).join(', ') || '纯二层透传桥接' }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="description" label="现场接线用途" min-width="200" />
        </el-table>
      </section>

      <section class="range-panel">
        <h2 class="sec-title">内置轻量 Docker 靶标镜像与容器</h2>
        <p class="sec-sub">适合快速拉起轻量靶标环境</p>

        <div class="sub-label">本地已缓存镜像 ({{ dockerImages.length }})</div>
        <div class="img-tags">
          <span v-for="img in dockerImages" :key="img" class="img-chip">{{ img }}</span>
        </div>

        <div class="sub-label" style="margin-top: 16px">受管演练靶标容器 ({{ dockerContainers.length }})</div>
        <div v-if="dockerContainers.length === 0" class="muted-note">当前无运行中的 Docker 演练靶标容器</div>
        <div v-else class="cnt-list">
          <div v-for="c in dockerContainers" :key="c.id" class="cnt-row">
            <span class="status-dot" :class="c.status === 'running' ? 'running' : 'stopped'"></span>
            <span class="mono">{{ c.name }}</span>
            <span class="muted-note">{{ c.image }} ({{ c.status }})</span>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import http from '@/api/http'
import { copyText } from '@/utils/rangeHelpers'

const loading = ref(false)
const pve = ref<any>({})
const bridges = ref<any[]>([])
const dockerImages = ref<string[]>([])
const dockerContainers = ref<any[]>([])

const currentHost = computed(() => window.location.hostname || '3.3.3.2')
const pveDynamicUrl = computed(() => `https://${currentHost.value}:8006`)

const lvmAvailGb = computed(() => {
  const st = (pve.value?.storages || []).find((s: any) => s.storage === 'local-lvm') || pve.value?.storages?.[0]
  return st ? st.avail_gb : '-'
})

const allGuests = computed(() => {
  const vms = (pve.value?.vms || []).map((v: any) => ({ ...v, type: 'qemu' }))
  const lxcs = (pve.value?.containers || []).map((c: any) => ({ ...c, type: 'lxc' }))
  return [...lxcs, ...vms].sort((a, b) => Number(a.vmid) - Number(b.vmid))
})

const totalSnapshots = computed(() =>
  allGuests.value.reduce((acc: number, g: any) => acc + (g.snapshots?.length || 0), 0)
)

function formatOs(os: string): string {
  const m: Record<string, string> = {
    l26: 'Linux',
    debian: 'Debian',
    ubuntu: 'Ubuntu',
    win7: 'Win7 / 2008R2',
    win10: 'Win10',
    win11: 'Win2022 / Win11'
  }
  return m[os] || os
}

function bridgeShort(br: string): string {
  if (br === 'vmbr0') return 'vmbr0(一口·管理)'
  if (br === 'vmbr1') return 'vmbr1(二口·客户网)'
  if (br === 'vmbr2') return 'vmbr2(三口·攻击口)'
  if (br === 'vmbr3') return 'vmbr3(四口·应急口)'
  if (br === 'vmbr10') return 'vmbr10(仅主机横向)'
  return br
}

function bridgeTheme(br: string): string {
  if (br === 'vmbr1') return 'blue'
  if (br === 'vmbr2') return 'amber'
  if (br === 'vmbr3') return 'emerald'
  if (br === 'vmbr10') return 'violet'
  return 'slate'
}

async function fetchInventory(force = false) {
  loading.value = true
  try {
    const { data } = await http.get('/range/inventory', { params: force ? { refresh: 1 } : undefined })
    pve.value = data.pve || {}
    bridges.value = data.bridges || []
    dockerImages.value = data.docker_images || []
    dockerContainers.value = data.docker_containers || []
  } finally {
    loading.value = false
  }
}

onMounted(() => fetchInventory(false))
</script>

<style scoped>
.infra-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.pve-portal-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
  border-color: rgba(34, 211, 238, 0.36);
  background:
    radial-gradient(circle at 88% 50%, rgba(6, 182, 212, 0.16), transparent 60%),
    rgba(13, 20, 34, 0.92);
}
.portal-left {
  flex: 1;
  min-width: 0;
}
.portal-badge {
  display: inline-block;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 1.2px;
  color: #22d3ee;
  background: rgba(6, 182, 212, 0.14);
  border: 1px solid rgba(34, 211, 238, 0.3);
  padding: 2px 9px;
  border-radius: 100px;
  margin-bottom: 6px;
}
.portal-title {
  font-size: 18px;
  font-weight: 800;
  color: #f8fafc;
  margin-bottom: 5px;
}
.portal-desc {
  font-size: 12.5px;
  color: #94a3b8;
  line-height: 1.6;
}
.portal-actions {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 8px;
  flex-shrink: 0;
}
.portal-main-btn {
  text-decoration: none;
  padding: 10px 18px;
  font-size: 13.5px;
}
.portal-sub-links {
  display: flex;
  align-items: center;
  gap: 12px;
}
.mini-link-btn {
  background: none;
  border: none;
  color: #38bdf8;
  font-size: 12px;
  cursor: pointer;
  text-decoration: none;
  padding: 0;
}
.mini-link-btn:hover {
  color: #67e8f9;
  text-decoration: underline;
}

.metrics-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
}
.metric-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.m-label {
  font-size: 12px;
  color: #7e8da4;
}
.m-val {
  font-size: 21px;
  font-weight: 800;
  color: #f8fafc;
}
.m-val.cyan,
.cyan {
  color: #22d3ee;
}
.m-val.emerald {
  color: #34d399;
}
.m-sub {
  font-size: 12px;
  color: #94a3b8;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.refresh-inline {
  background: none;
  border: none;
  color: #22d3ee;
  cursor: pointer;
  font-size: 12px;
  padding: 0;
}

.sec-title {
  font-size: 16px;
  font-weight: 700;
  color: #f8fafc;
}
.sec-sub {
  font-size: 12px;
  color: #7e8da4;
  margin-top: 2px;
}

.vmid-txt {
  color: #94a3b8;
  font-weight: 700;
}
.vm-name-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.vm-name-main {
  font-weight: 700;
  color: #f1f5f9;
  font-size: 13.5px;
}
.vm-meta-line {
  display: flex;
  align-items: center;
  gap: 6px;
}
.type-pill {
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 5px;
  background: rgba(56, 189, 248, 0.14);
  color: #38bdf8;
}
.type-pill.lxc {
  background: rgba(16, 185, 129, 0.14);
  color: #34d399;
}
.os-pill {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 5px;
  background: rgba(148, 163, 184, 0.12);
  color: #cbd5e1;
}

.state-line {
  display: flex;
  align-items: center;
  gap: 6px;
}
.st-run {
  color: #34d399;
  font-weight: 700;
  font-size: 12.5px;
}
.st-stop {
  color: #94a3b8;
  font-size: 12.5px;
}
.res-sub {
  font-size: 11.5px;
  color: #64748b;
  margin-top: 2px;
}

.nic-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.nic-chip {
  font-family: Consolas, monospace;
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 5px;
  border: 1px solid transparent;
}
.nic-chip.emerald {
  background: rgba(16, 185, 129, 0.14);
  color: #34d399;
  border-color: rgba(16, 185, 129, 0.3);
}
.nic-chip.blue {
  background: rgba(59, 130, 246, 0.15);
  color: #60a5fa;
  border-color: rgba(59, 130, 246, 0.32);
}
.nic-chip.violet {
  background: rgba(168, 85, 247, 0.16);
  color: #c084fc;
  border-color: rgba(168, 85, 247, 0.35);
}
.nic-chip.slate {
  background: rgba(148, 163, 184, 0.12);
  color: #94a3b8;
  border-color: rgba(148, 163, 184, 0.24);
}
.nic-chip.amber {
  background: rgba(245, 158, 11, 0.14);
  color: #fbbf24;
  border-color: rgba(245, 158, 11, 0.3);
}

.snap-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.snap-item {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  padding: 3px 8px;
  border-radius: 6px;
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(56, 189, 248, 0.18);
}
.snap-name {
  color: #38bdf8;
  font-weight: 700;
  font-size: 12px;
}
.ram-badge {
  font-size: 10px;
  font-weight: 800;
  padding: 0 5px;
  border-radius: 4px;
  background: rgba(245, 158, 11, 0.18);
  color: #fbbf24;
}
.snap-desc {
  font-size: 11.5px;
  color: #cbd5e1;
}

.remark-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.vm-remark {
  font-size: 12px;
  color: #e2e8f0;
  line-height: 1.45;
  white-space: pre-wrap;
}
.protect-tag {
  color: #fbbf24;
  font-size: 11.5px;
}
.tpl-tag {
  color: #94a3b8;
  font-size: 11.5px;
}
.avail-tag {
  color: #34d399;
  font-size: 11.5px;
}

.bottom-grid {
  display: grid;
  grid-template-columns: 1.2fr 1fr;
  gap: 20px;
}
.mono {
  font-family: Consolas, monospace;
  font-size: 12px;
}
.sub-label {
  font-size: 12px;
  font-weight: 700;
  color: #94a3b8;
  margin-top: 12px;
  margin-bottom: 8px;
}
.img-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.img-chip {
  font-family: Consolas, monospace;
  font-size: 12px;
  padding: 3px 9px;
  border-radius: 6px;
  background: rgba(6, 182, 212, 0.12);
  color: #22d3ee;
}
.muted-note {
  font-size: 12px;
  color: #64748b;
}
.cnt-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.cnt-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 7px;
  background: rgba(9, 13, 22, 0.6);
}

@media (max-width: 1100px) {
  .pve-portal-banner {
    flex-direction: column;
    align-items: flex-start;
  }
  .portal-actions {
    align-items: flex-start;
  }
  .metrics-row {
    grid-template-columns: repeat(2, 1fr);
  }
  .bottom-grid {
    grid-template-columns: 1fr;
  }
}
</style>
