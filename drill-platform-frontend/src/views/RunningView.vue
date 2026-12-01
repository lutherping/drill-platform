<template>
  <div v-loading="loading" class="running-page">
    <section class="page-head range-panel">
      <div>
        <h1 class="page-title">运行中环境与多网口连接面板</h1>
        <p class="page-sub">
          集中展示所有运行中靶机的【二口·客户网地址】、【三口·攻击专口地址 (10.10.30.x)】与【四口·应急专口地址 (10.10.40.x 断网不断连)】。
        </p>
      </div>
      <div class="head-btns">
        <button class="btn-cyber ghost" @click="fetchRunning">
          <el-icon><Refresh /></el-icon>
          <span>刷新列表</span>
        </button>
        <button class="btn-cyber primary" @click="router.push('/scenarios')">前往场景靶库</button>
      </div>
    </section>

    <div v-if="!loading && list.length === 0" class="empty-running range-panel">
      <div class="empty-title">当前没有正在运行的靶机场景</div>
      <p>前往【演练场景库】选择需要的漏洞、网页篡改、勒索病毒或内网横向场景一键启动即可。</p>
      <button class="btn-cyber primary" style="margin-top: 14px" @click="router.push('/scenarios')">
        浏览并启动场景
      </button>
    </div>

    <div class="running-list">
      <article v-for="scn in list" :key="scn.id" class="range-card run-card">
        <div class="run-top">
          <div class="run-meta">
            <span class="status-dot running"></span>
            <span class="run-title" @click="router.push(`/scenarios/${scn.id}`)">{{ scn.title }}</span>
            <span class="run-code">{{ scn.code }}</span>
            <span class="net-tag">二口客户网模式: {{ formatMode(scn.runtime_json?.net_mode) }}</span>
            <span v-if="scn.runtime_json?.started_at" class="time-tag">
              启动于 {{ scn.runtime_json.started_at }}
            </span>
          </div>

          <div class="run-ops">
            <template v-if="scn.category === 'web_deface'">
              <button
                v-if="scn.deface_state !== 'tampered'"
                class="btn-cyber amber"
                @click="quickDeface(scn, 'tampered')"
              >
                🔥 切换为已篡改页
              </button>
              <button v-else class="btn-cyber emerald" @click="quickDeface(scn, 'normal')">
                🛡️ 恢复正常首页
              </button>
            </template>
            <button class="btn-cyber primary" @click="router.push(`/bigscreen/${scn.id}`)">
              🖥️ 进入演练大屏
            </button>
            <button class="btn-cyber ghost" @click="refreshIp(scn)">刷新网口地址</button>
            <button class="btn-cyber" @click="router.push(`/scenarios/${scn.id}`)">场景工作台</button>
            <button class="btn-cyber danger" @click="stopScn(scn)">停止环境</button>
          </div>
        </div>

        <div class="nodes-grid">
          <div v-for="(n, idx) in scn.runtime_json?.nodes || []" :key="idx" class="node-tile">
            <div class="tile-head">
              <span class="tile-name">{{ n.node_name }} ({{ n.ref }})</span>
              <span class="snap-mini">快照: {{ n.active_snapshot || 'current' }}</span>
            </div>

            <!-- 多网口分通道展示 -->
            <template v-if="(n.port_channels || []).length">
              <div
                v-for="ch in n.port_channels"
                :key="ch.key"
                class="ch-block"
                :class="[ch.theme, { dim: !ch.ready }]"
              >
                <div class="ch-head">
                  <div class="ch-left">
                    <span class="ch-badge">{{ ch.port_badge }}</span>
                    <span class="ch-title">{{ ch.title }}</span>
                  </div>
                  <span
                    v-if="ch.ip"
                    class="ch-ip mono"
                    @click="copyText(ch.ip, `${ch.port_badge} IP 已复制`)"
                  >
                    {{ ch.ip }} 📋
                  </span>
                  <span v-else class="ch-empty">未接入 / 待分配</span>
                </div>

                <div v-if="(ch.endpoints || []).length" class="ch-eps">
                  <div v-for="(ep, eIdx) in ch.endpoints" :key="eIdx" class="ep-line">
                    <span class="ep-kind" :class="ep.type">{{ ep.type.toUpperCase() }}</span>
                    <code class="ep-val">{{ ep.address }}</code>
                    <span v-if="ep.username" class="ep-cred">{{ ep.username }} / {{ ep.password || '-' }}</span>
                    <button class="mini-act" @click="copyText(ep.address, '地址已复制')">复制</button>
                    <a v-if="ep.type === 'web'" :href="ep.address" target="_blank" class="mini-act open">打开 ↗</a>
                    <button
                      v-if="ep.type === 'rdp'"
                      class="mini-act open"
                      @click="downloadRdpShortcut(ep.ip, ep.port, ep.username, `${n.node_name}_${ch.key}`)"
                    >
                      .rdp下载
                    </button>
                  </div>
                </div>
              </div>
            </template>

            <template v-else>
              <div v-for="(ep, eIdx) in n.endpoints || []" :key="eIdx" class="ep-line">
                <span class="ep-kind" :class="ep.type">{{ ep.type.toUpperCase() }}</span>
                <code class="ep-val">{{ ep.address }}</code>
                <button class="mini-act" @click="copyText(ep.address, '地址已复制')">复制</button>
              </div>
            </template>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { copyText, downloadRdpShortcut } from '@/utils/rangeHelpers'

const emit = defineEmits<{ (e: 'refresh-badges'): void }>()
const router = useRouter()
const loading = ref(false)
const list = ref<any[]>([])

function formatMode(m?: string) {
  if (m === 'static') return '二口静态IP'
  if (m === 'standalone') return '仅三口/四口独立演练'
  return '二口自动获取(DHCP)'
}

async function fetchRunning() {
  loading.value = true
  try {
    const { data } = await http.get('/range/scenarios', { params: { status_filter: 'running' } })
    list.value = data || []
  } finally {
    loading.value = false
  }
}

async function refreshIp(scn: any) {
  await http.post(`/range/scenarios/${scn.id}/refresh-ip`)
  ElMessage.success('已刷新二口/三口/四口实时地址')
  fetchRunning()
}

async function quickDeface(scn: any, targetState: 'tampered' | 'normal') {
  await http.post(`/range/scenarios/${scn.id}/deface-toggle`, { target_state: targetState })
  ElMessage.success(targetState === 'tampered' ? '已切换为篡改页' : '已恢复正常首页')
  fetchRunning()
}

async function stopScn(scn: any) {
  await http.post(`/range/scenarios/${scn.id}/stop`)
  ElMessage.success(`已停止「${scn.title}」`)
  emit('refresh-badges')
  fetchRunning()
}

onMounted(fetchRunning)
</script>

<style scoped>
.running-page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.page-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 20px;
}
.page-title {
  font-size: 20px;
  font-weight: 800;
  color: #f8fafc;
}
.page-sub {
  font-size: 13px;
  color: #94a3b8;
  margin-top: 4px;
}
.head-btns {
  display: flex;
  gap: 10px;
}
.empty-running {
  text-align: center;
  padding: 56px 24px;
  color: #94a3b8;
}
.empty-title {
  font-size: 17px;
  font-weight: 700;
  color: #e2e8f0;
  margin-bottom: 6px;
}
.running-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.run-card {
  --card-accent: linear-gradient(90deg, #10b981, #06b6d4);
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.run-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}
.run-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.run-title {
  font-size: 17px;
  font-weight: 700;
  color: #f8fafc;
  cursor: pointer;
}
.run-title:hover {
  color: #22d3ee;
}
.run-code,
.net-tag,
.time-tag,
.snap-mini {
  font-size: 12px;
  color: #94a3b8;
  background: rgba(255, 255, 255, 0.05);
  padding: 2px 9px;
  border-radius: 5px;
}
.run-ops {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.nodes-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(460px, 1fr));
  gap: 12px;
}
.node-tile {
  background: rgba(9, 13, 22, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 10px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.tile-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
}
.tile-name {
  font-weight: 700;
  color: #e2e8f0;
}
.mono {
  font-family: Consolas, monospace;
}

.ch-block {
  border-radius: 8px;
  padding: 8px 10px;
  background: rgba(15, 23, 42, 0.78);
  border: 1px solid rgba(148, 163, 184, 0.2);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.ch-block.blue { border-color: rgba(56, 189, 248, 0.35); }
.ch-block.rose { border-color: rgba(251, 113, 133, 0.35); }
.ch-block.emerald { border-color: rgba(52, 211, 153, 0.38); }
.ch-block.violet { border-color: rgba(192, 132, 252, 0.38); }
.ch-block.dim { opacity: 0.72; }

.ch-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.ch-left {
  display: flex;
  align-items: center;
  gap: 7px;
}
.ch-badge {
  font-family: Consolas, monospace;
  font-size: 11px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.08);
  color: #e2e8f0;
}
.ch-title {
  font-size: 12.5px;
  font-weight: 700;
  color: #f1f5f9;
}
.ch-ip {
  font-size: 12.5px;
  font-weight: 700;
  color: #34d399;
  cursor: pointer;
}
.ch-empty {
  font-size: 11.5px;
  color: #64748b;
}
.ch-eps {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ep-line {
  display: flex;
  align-items: center;
  gap: 8px;
  background: rgba(23, 31, 48, 0.85);
  padding: 6px 10px;
  border-radius: 7px;
  font-size: 12px;
}
.ep-kind {
  font-size: 10px;
  font-weight: 800;
  padding: 2px 6px;
  border-radius: 4px;
  background: rgba(6, 182, 212, 0.16);
  color: #22d3ee;
}
.ep-kind.rdp {
  background: rgba(59, 130, 246, 0.2);
  color: #60a5fa;
}
.ep-kind.ssh {
  background: rgba(16, 185, 129, 0.18);
  color: #34d399;
}
.ep-val {
  font-family: Consolas, monospace;
  color: #f1f5f9;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ep-cred {
  font-family: Consolas, monospace;
  color: #94a3b8;
  font-size: 11px;
}
.mini-act {
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(148, 163, 184, 0.2);
  color: #cbd5e1;
  border-radius: 5px;
  padding: 2px 8px;
  font-size: 11px;
  cursor: pointer;
  text-decoration: none;
}
.mini-act.open {
  border-color: rgba(34, 211, 238, 0.4);
  color: #22d3ee;
}
</style>
