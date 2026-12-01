<template>
  <div v-loading="loading" class="workspace-page">
    <!-- 顶部场景类别沉浸式横幅 + 承载靶机与第4口临时上网开关 -->
    <header class="cat-banner range-panel">
      <div
        class="banner-backdrop"
        :style="{ backgroundImage: `url(${catInfo?.cover_url || meta.defaultCover})` }"
      ></div>

      <div class="banner-inner">
        <div class="banner-cover" @click="openCatCover">
          <img :src="catInfo?.cover_url || meta.defaultCover" alt="category cover" />
          <div class="cover-hover">更换类别插图</div>
        </div>

        <div class="banner-info">
          <div class="top-nav-row">
            <button class="back-pill" @click="router.push('/scenarios')">
              <el-icon><ArrowLeft /></el-icon>
              <span>返回六大场景库</span>
            </button>
            <span class="cat-badge" :style="{ color: meta.color, background: meta.bg, borderColor: meta.border }">
              {{ meta.enTag }}
            </span>
            <span v-if="catKey !== 'combo_lateral' && primaryVmid" class="vm-status-pill">
              承载靶机: VM #{{ primaryVmid }} ({{ vmSnapInfo?.name || 'PVE靶机' }}) · PVE已有快照 {{ (vmSnapInfo?.snapshots || []).length }} 个
            </span>
          </div>

          <h1 class="cat-title">{{ catInfo?.name || meta.label }}</h1>
          <p class="cat-desc">{{ catInfo?.subtitle || meta.deliveryHint }}</p>
        </div>

        <div class="banner-actions">
          <span class="arch-mini-pill" title="一口管理 · 二口客户网(DHCP/静态) · 三口攻击直连(10.10.30.x) · 四口应急专口(10.10.40.x)">
            二口客户网 · 三口攻击 · 四口应急
          </span>

          <button class="btn-cyber primary" @click="openAddSubScenario">
            <el-icon><Plus /></el-icon>
            <span>添加新场景快照</span>
          </button>
        </div>
      </div>
    </header>

    <!-- 类别内多快照具体场景选择卡片条（自适应完整换行显示，绝不截断长名称） -->
    <section class="snapshots-strip">
      <div class="strip-head">
        <span class="strip-title">选择要部署启动的具体演练场景（共 {{ scenarios.length }} 个场景快照）</span>
        <span class="strip-hint">点击下方任意场景卡片即可切换查看场景介绍、动态拓扑及启动对应快照</span>
      </div>

      <div v-if="scenarios.length === 0" class="empty-strip range-panel">
        <p>当前类别下暂无具体场景快照，点击右上角【+ 添加新场景快照】即可新增。</p>
      </div>

      <div v-else class="sub-cards-row">
        <div
          v-for="(item, idx) in scenarios"
          :key="item.id"
          class="sub-scn-card"
          :class="{ selected: activeScn?.id === item.id, running: item.status === 'running' }"
          @click="selectScenario(item)"
        >
          <div class="sub-thumb" @click.stop="openSubCover(item)">
            <img :src="resolveScenarioCover(item)" :alt="item.title" />
            <span class="thumb-idx">#{{ idx + 1 }}</span>
            <span class="thumb-edit">换图</span>
          </div>

          <div class="sub-card-main">
            <div class="sub-top-line">
              <span class="snap-tag">
                快照: {{ item.nodes_config?.[0]?.snapshot_name || '默认' }}
              </span>
              <div style="display: flex; align-items: center; gap: 6px">
                <span v-if="countReadyVideos(item) > 0" class="vid-tag">
                  🎬 {{ countReadyVideos(item) }}/3视频
                </span>
                <span v-if="item.status === 'running'" class="live-tag">
                  <span class="status-dot running"></span> 运行中
                </span>
              </div>
            </div>
            <div class="sub-name">{{ item.title }}</div>
            <div class="sub-bottom-line">
              <span class="sub-code">{{ item.code }}</span>
              <button
                type="button"
                class="enter-bs-mini"
                @click.stop="router.push(`/bigscreen/${item.id}`)"
              >
                🖥️ 进入演练大屏
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 当前选中具体场景完整标题横幅 -->
    <section v-if="activeScn" class="active-scn-bar range-panel">
      <div class="asb-left">
        <span class="asb-tag">当前选中演练场景</span>
        <h2 class="asb-title">{{ activeScn.title }}</h2>
        <span class="asb-code">{{ activeScn.code }}</span>
        <span v-for="t in activeScn.tags" :key="t" class="asb-chip">{{ t }}</span>
      </div>
      <div class="asb-right">
        <button class="btn-cyber primary sm" @click="router.push(`/bigscreen/${activeScn.id}`)">
          🖥️ 进入应急演练大屏
        </button>
        <button class="btn-cyber ghost sm" @click="openSubCover(activeScn)">更换场景插图</button>
        <button class="btn-cyber ghost sm" @click="openEditSubScenario(activeScn)">编辑场景与介绍</button>
        <button class="btn-cyber danger sm" @click="deleteSubScenario(activeScn)">删除</button>
      </div>
    </section>

    <!-- 当前选中子场景的主控与配套资源工作台 -->
    <div v-if="activeScn" class="workbench-grid">
      <!-- 左栏：场景介绍 + 动态网络拓扑图 + 网页篡改页管理 + 四大配套资料 -->
      <div class="wb-left">
        <!-- 1. 新增：专属【场景介绍 — 模拟背景与演练内容】面板 -->
        <section class="range-panel panel-block intro-panel">
          <div class="p-head">
            <div>
              <h2 class="p-title">📖 场景介绍 — 模拟背景与演练内容</h2>
              <p class="p-sub">{{ activeScn.summary }}</p>
            </div>
          </div>
          <div class="intro-content">
            {{
              activeScn.scenario_intro ||
              `本场景围绕「${activeScn.title}」还原真实攻击事件发生后的系统与业务异常现象，供现场参演人员开展现象研判、溯源排查与应急恢复处置。`
            }}
          </div>
        </section>

        <!-- 2. 升级：动态可视化网络拓扑图 + 处置步骤说明 -->
        <section class="range-panel panel-block">
          <div class="p-head">
            <div>
              <h2 class="p-title">🕸️ 场景网络拓扑与靶机快照编排</h2>
              <p class="p-sub">实时展示当前演练接入网口、承载靶机快照及仅主机隔离内网通信关系</p>
            </div>
          </div>

          <!-- 动态 SVG 网络拓扑组件 -->
          <DynamicTopologyGraph :scenario="activeScn" :net-mode="startForm.mode" />

          <!-- 靶机快照一键固化条 -->
          <div class="topo-nodes">
            <div v-for="(n, i) in activeScn.nodes_config" :key="i" class="topo-node">
              <div class="tn-head">
                <span class="tn-name">{{ n.node_name }}</span>
                <span class="tn-vm">VM #{{ n.pve_vmid }}</span>
                <span class="tn-snap">对应快照: {{ n.snapshot_name || 'current' }}</span>
                <button
                  v-if="n.pve_vmid && n.snapshot_name"
                  class="snap-save-btn"
                  title="在靶机内搭好该场景内容后，点此直接把靶机当前状态保存为该名称的 PVE 快照"
                  @click="saveNodeSnapshot(n)"
                >
                  📸 保存当前靶机为此快照
                </button>
              </div>
            </div>
          </div>

          <div class="guide-label">现场展示与应急处置操作指引：</div>
          <pre class="guide-pre">{{ activeScn.attack_guide || '选择右侧演练网口启动对应快照后，即可通过输出的远程连接地址进行展示与应急处置。' }}</pre>
        </section>

        <!-- 3. 网页篡改场景专属：要展示的门户页面与篡改黑页管理 + 一键改名切换 -->
        <section v-if="catKey === 'web_deface'" class="range-panel panel-block deface-box">
          <div class="p-head">
            <div>
              <h2 class="p-title">网页篡改展示页面管理与一键切换</h2>
              <p class="p-sub">上传要展示的正常门户 `index.html` 与预置被篡改 `index.html`，运行中一键改名切换展示效果</p>
            </div>
            <span class="state-chip" :class="{ hacked: activeScn.deface_state === 'tampered' }">
              {{ activeScn.deface_state === 'tampered' ? '当前展示：被篡改页面' : '当前展示：正常门户首页' }}
            </span>
          </div>

          <div class="html-pair">
            <div class="html-card">
              <div class="hc-label">正常展示门户页面 (index.html)</div>
              <div class="hc-name">{{ activeScn.normal_html_filename || '使用内置默认门户页' }}</div>
              <div class="hc-btns">
                <button
                  v-if="activeScn.has_normal_html"
                  class="mini-dl"
                  @click="downloadScenarioAsset(activeScn.id, 'normal_html', activeScn.normal_html_filename)"
                >
                  下载查看
                </button>
                <label class="mini-up">
                  <input type="file" accept=".html,.htm" hidden @change="onUploadAsset($event, 'normal_html')" />
                  <span>上传正常页面</span>
                </label>
              </div>
            </div>

            <div class="html-card tamp">
              <div class="hc-label">预置篡改展示页面 (tampered.html)</div>
              <div class="hc-name">{{ activeScn.tampered_html_filename || '使用内置演示篡改页' }}</div>
              <div class="hc-btns">
                <button
                  v-if="activeScn.has_tampered_html"
                  class="mini-dl"
                  @click="downloadScenarioAsset(activeScn.id, 'tampered_html', activeScn.tampered_html_filename)"
                >
                  下载查看
                </button>
                <label class="mini-up">
                  <input type="file" accept=".html,.htm" hidden @change="onUploadAsset($event, 'tampered_html')" />
                  <span>上传篡改页面</span>
                </label>
              </div>
            </div>
          </div>

          <div class="deface-btns">
            <button
              class="btn-cyber amber"
              :disabled="activeScn.status !== 'running' || actionBusy"
              @click="toggleDeface('tampered')"
            >
              🔥 一键切换为【已篡改展示页】
            </button>
            <button
              class="btn-cyber emerald"
              :disabled="activeScn.status !== 'running' || actionBusy"
              @click="toggleDeface('normal')"
            >
              🛡️ 一键恢复为【正常门户页】
            </button>
          </div>
        </section>
      </div>

      <!-- 右栏：快照启动控制 + 远程展示/处置连接地址 + 四大配套资料下载 -->
      <div class="wb-right">
        <!-- 1. 快照启动与第2口客户网配置面板 -->
        <section class="range-panel panel-block launch-panel">
          <div class="p-head">
            <div>
              <h2 class="p-title">⚡ 启动场景快照与演练网口配置</h2>
              <p class="p-sub">
                三口（攻击专口 <code>10.10.30.x</code>）与四口（应急专口 <code>10.10.40.x</code>）启动后自动分配就绪；下方配置【第 2 口 · 客户网络演练口】：
              </p>
            </div>
          </div>

          <div class="net-mode-cards">
            <div
              class="mode-card"
              :class="{ active: startForm.mode === 'dhcp' }"
              @click="selectNetMode('dhcp')"
            >
              <div class="mc-top">
                <span class="mc-port blue">第 2 口 · vmbr1</span>
                <span class="mc-check">{{ startForm.mode === 'dhcp' ? '● 已选' : '○' }}</span>
              </div>
              <div class="mc-title">二口 · 自动获取客户网 IP</div>
              <div class="mc-desc">二口插客户交换机自动 DHCP 取址；三口/四口同步就绪</div>
            </div>

            <div
              class="mode-card"
              :class="{ active: startForm.mode === 'static' }"
              @click="selectNetMode('static')"
            >
              <div class="mc-top">
                <span class="mc-port emerald">第 2 口 · vmbr1</span>
                <span class="mc-check">{{ startForm.mode === 'static' ? '● 已选' : '○' }}</span>
              </div>
              <div class="mc-title">二口 · 手动设置客户网静态 IP</div>
              <div class="mc-desc">手动指定二口客户网 IP 与网关；三口/四口同步就绪</div>
            </div>

            <div
              class="mode-card"
              :class="{ active: startForm.mode === 'standalone' }"
              @click="selectNetMode('standalone')"
            >
              <div class="mc-top">
                <span class="mc-port slate">三口 + 四口直连</span>
                <span class="mc-check">{{ startForm.mode === 'standalone' ? '● 已选' : '○' }}</span>
              </div>
              <div class="mc-title">独立演练模式（不接客户网）</div>
              <div class="mc-desc">二口不接网线，直接由三口攻击、四口应急直连演练</div>
            </div>
          </div>

          <div v-if="startForm.mode === 'static'" class="static-inputs">
            <el-form-item label="第2口 客户网静态 IP/掩码" style="margin-bottom: 0">
              <el-input v-model="startForm.static_ip" placeholder="如 192.168.10.210/24" />
            </el-form-item>
            <el-form-item label="第2口 客户网网关" style="margin-bottom: 0">
              <el-input v-model="startForm.gateway" placeholder="如 192.168.10.1" />
            </el-form-item>
          </div>

          <div class="launch-btns">
            <button class="btn-cyber primary launch-main" :disabled="actionBusy" @click="startActiveScenario">
              <el-icon><VideoPlay /></el-icon>
              <span>
                {{
                  actionBusy
                    ? '正在切换快照并配置各演练网口...'
                    : activeScn.status === 'running'
                      ? '重新切换快照并应用网络'
                      : `启动快照「${activeScn.nodes_config?.[0]?.snapshot_name || '当前场景'}」`
                }}
              </span>
            </button>

            <template v-if="activeScn.status === 'running'">
              <button class="btn-cyber" :disabled="actionBusy" @click="refreshIp">
                <el-icon><Refresh /></el-icon>
                <span>刷新各口地址</span>
              </button>
              <button class="btn-cyber amber" :disabled="actionBusy" @click="rollbackSnapshot">
                <span>重置快照</span>
              </button>
              <button class="btn-cyber danger" :disabled="actionBusy" @click="stopActiveScenario">
                <span>停止靶机</span>
              </button>
            </template>
          </div>

          <div v-if="activeScn.runtime_json?.notices?.length" class="notice-box">
            <div v-for="(msg, mi) in activeScn.runtime_json.notices" :key="mi">💡 {{ msg }}</div>
          </div>
        </section>

        <!-- 2. 多网口演练展示与应急处置连接地址输出面板 -->
        <section class="range-panel panel-block endpoints-panel">
          <div class="p-head">
            <div>
              <h2 class="p-title">🖥️ 多网口连接地址（二口客户网 · 三口攻击 · 四口应急）</h2>
              <p class="p-sub">涉及断网隔离处置的场景，在靶机内部禁用二口/三口网卡后，仍可通过【四口·应急专口】保持远程连接</p>
            </div>
          </div>

          <div v-if="activeScn.status !== 'running'" class="idle-box">
            <div class="idle-title">靶机当前未运行</div>
            <p>点击上方【启动快照】后，平台将自动切换至该场景快照开机，并同时输出二口（客户网）、三口（攻击者接入）与四口（应急人员接入）的独立连接地址。</p>
          </div>

          <div v-else class="rt-nodes-stack">
            <div v-for="(rn, ri) in activeScn.runtime_json?.nodes || []" :key="ri" class="rt-card">
              <div class="rt-head">
                <div class="rt-title-wrap">
                  <span class="rt-name">{{ rn.node_name }}</span>
                  <span class="rt-snap-pill">快照: {{ rn.active_snapshot || 'current' }}</span>
                </div>
              </div>

              <!-- 分网口通道卡片展示 -->
              <div v-if="(rn.port_channels || []).length" class="port-channel-list">
                <div
                  v-for="ch in rn.port_channels"
                  :key="ch.key"
                  class="pchan-card"
                  :class="[ch.theme, { inactive: !ch.ready }]"
                >
                  <div class="pchan-top">
                    <div class="pchan-title-group">
                      <span class="pchan-badge" :class="ch.theme">{{ ch.port_badge }}</span>
                      <span class="pchan-title">{{ ch.title }}</span>
                    </div>
                    <span
                      v-if="ch.ip"
                      class="pchan-ip"
                      @click="copyText(ch.ip, `${ch.port_badge} 地址已复制`)"
                    >
                      IP: {{ ch.ip }} 📋
                    </span>
                    <span v-else class="pchan-unplugged">未接入 / 待分配</span>
                  </div>

                  <div class="pchan-hint">{{ ch.hint }}</div>

                  <div v-if="(ch.endpoints || []).length" class="ep-cards">
                    <div v-for="(ep, ei) in ch.endpoints" :key="ei" class="ep-item" :class="ep.type">
                      <div class="ep-top">
                        <span class="ep-type-tag" :class="ep.type">
                          {{ ep.type === 'rdp' ? 'Windows RDP 远程桌面' : ep.type === 'web' ? 'Web 页面展示地址' : 'SSH 应急处置终端' }}
                        </span>
                        <span class="ep-desc">{{ ep.label }}</span>
                      </div>

                      <div class="ep-addr-row">
                        <code class="ep-code">{{ ep.address }}</code>
                        <div class="ep-actions">
                          <button class="btn-cyber ghost sm" @click="copyText(ep.address, '连接地址已复制')">复制</button>
                          <a
                            v-if="ep.type === 'web'"
                            :href="ep.address"
                            target="_blank"
                            rel="noopener noreferrer"
                            class="btn-cyber emerald sm"
                          >
                            打开页面 ↗
                          </a>
                          <button
                            v-if="ep.type === 'rdp'"
                            class="btn-cyber primary sm"
                            @click="downloadRdpShortcut(ep.ip, ep.port, ep.username, `${activeScn.code}_${ch.key}`)"
                          >
                            ⬇ 下载 .rdp 桌面连接
                          </button>
                        </div>
                      </div>

                      <div v-if="ep.username || ep.password" class="ep-creds">
                        <span>登录账号: <code>{{ ep.username }}</code></span>
                        <span v-if="ep.password">
                          登录密码: <code>{{ ep.password }}</code>
                          <button class="copy-pwd" @click="copyText(ep.password, '密码已复制')">复制密码</button>
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <!-- 兼容旧运行态回退渲染 -->
              <div v-else class="ep-cards">
                <div v-for="(ep, ei) in rn.endpoints || []" :key="ei" class="ep-item" :class="ep.type">
                  <div class="ep-addr-row">
                    <code class="ep-code">{{ ep.address }}</code>
                    <div class="ep-actions">
                      <button class="btn-cyber ghost sm" @click="copyText(ep.address, '连接地址已复制')">复制</button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- 3. 四大标准配套资料矩阵（配套资料 / 演练脚本 / 演练方案 / 工具包） -->
        <section class="range-panel panel-block">
          <div class="p-head">
            <div>
              <h2 class="p-title">📦 场景配套资料、脚本、方案与工具包下载</h2>
              <p class="p-sub">支持现场工程师一键下载，或随时上传更新本场景配套文件</p>
            </div>
          </div>

          <div class="assets-2x2">
            <div v-for="slot in fourAssetSlots" :key="slot.key" class="asset-tile">
              <div class="tile-top">
                <span class="tile-badge" :class="slot.color">{{ slot.label }}</span>
                <div class="tile-acts">
                  <button
                    v-if="activeScn[slot.hasField]"
                    class="mini-dl"
                    @click="downloadScenarioAsset(activeScn.id, slot.key, activeScn[slot.nameField])"
                  >
                    ⬇ 下载
                  </button>
                  <label class="mini-up">
                    <input type="file" hidden @change="onUploadAsset($event, slot.key)" />
                    <span>{{ activeScn[slot.hasField] ? '更新' : '上传' }}</span>
                  </label>
                </div>
              </div>
              <div class="tile-filename" :title="activeScn[slot.nameField]">
                {{ activeScn[slot.hasField] ? activeScn[slot.nameField] : `暂未上传${slot.label}` }}
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>

    <ScenarioEditorDialog
      v-model="editorVisible"
      :edit-data="editingScenario"
      :preset-category="catKey"
      :default-vmid="primaryVmid"
      @saved="onScenarioSaved"
    />

    <CoverPickerDialog
      v-model="coverVisible"
      :scenario="coverScenario"
      :category-item="coverCategory"
      @updated="onCoverChanged"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import CoverPickerDialog from '@/components/CoverPickerDialog.vue'
import DynamicTopologyGraph from '@/components/DynamicTopologyGraph.vue'
import ScenarioEditorDialog from '@/components/ScenarioEditorDialog.vue'
import {
  type AssetSlotType,
  copyText,
  downloadRdpShortcut,
  downloadScenarioAsset,
  getCategoryMeta,
  resolveScenarioCover
} from '@/utils/rangeHelpers'

const emit = defineEmits<{ (e: 'refresh-badges'): void }>()
const route = useRoute()
const router = useRouter()

const catKey = computed(() => String(route.params.catKey || 'vulfocus'))
const meta = computed(() => getCategoryMeta(catKey.value))

const loading = ref(false)
const actionBusy = ref(false)
const nicBusy = ref(false)

const catInfo = ref<any | null>(null)
const scenarios = ref<any[]>([])
const activeScn = ref<any | null>(null)
const vmSnapInfo = ref<any | null>(null)

const editorVisible = ref(false)
const editingScenario = ref<any | null>(null)

const coverVisible = ref(false)
const coverScenario = ref<any | null>(null)
const coverCategory = ref<any | null>(null)

const startForm = reactive({
  mode: 'dhcp',
  customer_bridge: 'vmbr1',
  static_ip: '',
  gateway: ''
})

const fourAssetSlots: Array<{ key: AssetSlotType; label: string; hasField: string; nameField: string; color: string }> = [
  { key: 'manual', label: '📘 配套资料', hasField: 'has_manual', nameField: 'manual_filename', color: 'cyan' },
  { key: 'script', label: '💻 演练脚本', hasField: 'has_script', nameField: 'script_filename', color: 'emerald' },
  { key: 'plan', label: '📋 演练方案', hasField: 'has_plan', nameField: 'plan_filename', color: 'violet' },
  { key: 'toolkit', label: '🧰 配套工具包', hasField: 'has_toolkit', nameField: 'toolkit_filename', color: 'amber' }
]

const primaryVmid = computed(() => {
  return activeScn.value?.nodes_config?.[0]?.pve_vmid || catInfo.value?.default_vmid || null
})

function selectNetMode(mode: 'dhcp' | 'static' | 'standalone') {
  startForm.mode = mode
  startForm.customer_bridge = 'vmbr1'
}

async function loadWorkspace() {
  loading.value = true
  try {
    const [catsResp, scnsResp] = await Promise.all([
      http.get('/range/categories'),
      http.get('/range/scenarios', { params: { category: catKey.value } })
    ])
    catInfo.value = (catsResp.data || []).find((c: any) => c.key === catKey.value) || null
    scenarios.value = scnsResp.data || []

    if (scenarios.value.length > 0) {
      const runningOne = scenarios.value.find((s) => s.status === 'running')
      const keepPrev = activeScn.value && scenarios.value.find((s) => s.id === activeScn.value.id)
      activeScn.value = keepPrev || runningOne || scenarios.value[0]
    } else {
      activeScn.value = null
    }

    if (primaryVmid.value && catKey.value !== 'combo_lateral') {
      fetchVmSnapshots(primaryVmid.value)
    }
  } finally {
    loading.value = false
  }
}

async function fetchVmSnapshots(vmid: number) {
  try {
    const { data } = await http.get(`/range/pve-snapshots/${vmid}`)
    vmSnapInfo.value = data
  } catch {
    vmSnapInfo.value = null
  }
}

function selectScenario(item: any) {
  activeScn.value = item
}

function countReadyVideos(item: any): number {
  if (!item) return 0
  return (
    (item.has_video_attack ? 1 : 0) +
    (item.has_video_detect ? 1 : 0) +
    (item.has_video_response ? 1 : 0)
  )
}

async function toggleFourthInternetNic() {
  if (!primaryVmid.value) return
  const nextState = !vmSnapInfo.value?.has_temp_internet_nic
  nicBusy.value = true
  try {
    const { data } = await http.post(`/range/vms/${primaryVmid.value}/internet-nic`, { enable: nextState })
    vmSnapInfo.value = data
    ElMessage.success(
      nextState
        ? `已为靶机 VM #${primaryVmid.value} 临时分配第 4 口 (vmbr3) 上网网卡`
        : `已移除靶机 VM #${primaryVmid.value} 的第 4 口临时上网网卡`
    )
  } finally {
    nicBusy.value = false
  }
}

async function saveNodeSnapshot(node: any) {
  await ElMessageBox.confirm(
    `确认将靶机 VM #${node.pve_vmid} 当前系统状态拍摄并保存为快照「${node.snapshot_name}」吗？`,
    '保存场景快照',
    { type: 'info' }
  )
  actionBusy.value = true
  try {
    const { data } = await http.post('/range/pve-snapshots/capture', {
      vmid: Number(node.pve_vmid),
      snapshot_name: node.snapshot_name,
      description: activeScn.value?.title || node.snapshot_name
    })
    vmSnapInfo.value = data
    ElMessage.success(`快照「${node.snapshot_name}」已成功保存至 PVE！`)
  } finally {
    actionBusy.value = false
  }
}

async function onUploadAsset(ev: Event, slot: AssetSlotType) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !activeScn.value) return
  const fd = new FormData()
  fd.append('file', file)
  try {
    const { data } = await http.post(`/range/scenarios/${activeScn.value.id}/files/${slot}`, fd)
    updateScenarioInList(data)
    ElMessage.success(`已上传更新：${file.name}`)
  } finally {
    input.value = ''
  }
}

async function startActiveScenario() {
  if (!activeScn.value) return
  actionBusy.value = true
  try {
    const { data } = await http.post(`/range/scenarios/${activeScn.value.id}/start`, startForm)
    await loadWorkspace()
    activeScn.value = scenarios.value.find((s) => s.id === data.id) || data
    ElMessage.success('已切换对应场景快照并启动靶机！')
    emit('refresh-badges')
  } finally {
    actionBusy.value = false
  }
}

async function stopActiveScenario() {
  if (!activeScn.value) return
  actionBusy.value = true
  try {
    const { data } = await http.post(`/range/scenarios/${activeScn.value.id}/stop`)
    updateScenarioInList(data)
    ElMessage.success('靶机已停止')
    emit('refresh-badges')
  } finally {
    actionBusy.value = false
  }
}

async function refreshIp() {
  if (!activeScn.value) return
  actionBusy.value = true
  try {
    const { data } = await http.post(`/range/scenarios/${activeScn.value.id}/refresh-ip`)
    updateScenarioInList(data)
    ElMessage.success('已刷新靶机实时 IP 地址')
  } finally {
    actionBusy.value = false
  }
}

async function rollbackSnapshot() {
  if (!activeScn.value) return
  actionBusy.value = true
  try {
    const { data } = await http.post(`/range/scenarios/${activeScn.value.id}/reset-snapshot`)
    ElMessage.success(data.message || '快照已重置')
  } finally {
    actionBusy.value = false
  }
}

async function toggleDeface(targetState: 'tampered' | 'normal') {
  if (!activeScn.value) return
  actionBusy.value = true
  try {
    const { data } = await http.post(`/range/scenarios/${activeScn.value.id}/deface-toggle`, {
      target_state: targetState
    })
    updateScenarioInList(data)
    ElMessage.success(targetState === 'tampered' ? '已切换为被篡改页面！' : '已恢复正常展示首页！')
  } finally {
    actionBusy.value = false
  }
}

function updateScenarioInList(updated: any) {
  const idx = scenarios.value.findIndex((s) => s.id === updated.id)
  if (idx !== -1) scenarios.value[idx] = updated
  if (activeScn.value?.id === updated.id) activeScn.value = updated
}

function openAddSubScenario() {
  editingScenario.value = null
  editorVisible.value = true
}

function openEditSubScenario(scn: any) {
  editingScenario.value = scn
  editorVisible.value = true
}

async function deleteSubScenario(scn: any) {
  await ElMessageBox.confirm(`确认删除场景快照「${scn.title}」吗？（不会删除 PVE 中的底层虚拟机）`, '删除确认', {
    type: 'warning'
  })
  await http.delete(`/range/scenarios/${scn.id}`)
  ElMessage.success('已移除该场景项')
  emit('refresh-badges')
  loadWorkspace()
}

function openCatCover() {
  coverScenario.value = null
  coverCategory.value = catInfo.value
  coverVisible.value = true
}

function openSubCover(scn: any) {
  coverCategory.value = null
  coverScenario.value = scn
  coverVisible.value = true
}

function onCoverChanged(updated: any) {
  if (coverCategory.value && catInfo.value) {
    catInfo.value.cover_url = updated.cover_url
  } else {
    updateScenarioInList(updated)
  }
}

function onScenarioSaved(saved: any) {
  loadWorkspace().then(() => {
    const found = scenarios.value.find((s) => s.id === saved.id)
    if (found) activeScn.value = found
  })
  emit('refresh-badges')
}

watch(catKey, () => loadWorkspace())
onMounted(loadWorkspace)
</script>

<style scoped>
.workspace-page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.cat-banner {
  position: relative;
  overflow: hidden;
  border-color: rgba(34, 211, 238, 0.3);
}
.banner-backdrop {
  position: absolute;
  inset: 0;
  background-size: cover;
  background-position: center;
  opacity: 0.11;
  pointer-events: none;
}
.banner-inner {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 22px;
}
.banner-cover {
  position: relative;
  width: 220px;
  height: 124px;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid rgba(34, 211, 238, 0.4);
  flex-shrink: 0;
  cursor: pointer;
}
.banner-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.cover-hover {
  position: absolute;
  inset: 0;
  background: rgba(7, 11, 20, 0.7);
  color: #22d3ee;
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0;
  transition: opacity 0.2s;
}
.banner-cover:hover .cover-hover {
  opacity: 1;
}

.banner-info {
  flex: 1;
  min-width: 0;
}
.top-nav-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.back-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 11px;
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(148, 163, 184, 0.22);
  color: #e2e8f0;
  font-size: 12px;
  cursor: pointer;
}
.back-pill:hover {
  border-color: #22d3ee;
  color: #22d3ee;
}
.cat-badge {
  font-size: 11px;
  font-weight: 800;
  padding: 2px 10px;
  border-radius: 6px;
  border: 1px solid;
}
.vm-status-pill {
  font-size: 12px;
  font-family: Consolas, monospace;
  color: #cbd5e1;
  background: rgba(9, 14, 26, 0.72);
  padding: 2px 10px;
  border-radius: 6px;
}
.cat-title {
  font-size: 22px;
  font-weight: 800;
  color: #f8fafc;
  margin-bottom: 4px;
}
.cat-desc {
  font-size: 13px;
  color: #94a3b8;
}
.banner-actions {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
  flex-shrink: 0;
}

/* 多快照选择卡片（完整展示全称，绝不省略截断） */
.snapshots-strip {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.strip-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.strip-title {
  font-size: 14px;
  font-weight: 700;
  color: #f1f5f9;
}
.strip-hint {
  font-size: 12px;
  color: #7e8da4;
}
.sub-cards-row {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
  gap: 12px;
}
.sub-scn-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(16, 24, 42, 0.88);
  border: 1px solid rgba(148, 163, 184, 0.16);
  cursor: pointer;
  transition: all 0.2s;
}
.sub-scn-card:hover {
  border-color: rgba(34, 211, 238, 0.45);
  transform: translateY(-2px);
}
.sub-scn-card.selected {
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.18) 0%, rgba(18, 29, 52, 0.95) 100%);
  border-color: #22d3ee;
  box-shadow: 0 0 20px rgba(6, 182, 212, 0.2);
}
.sub-thumb {
  position: relative;
  width: 92px;
  height: 58px;
  border-radius: 8px;
  overflow: hidden;
  flex-shrink: 0;
  border: 1px solid rgba(148, 163, 184, 0.22);
}
.sub-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.thumb-idx {
  position: absolute;
  top: 3px;
  left: 4px;
  font-size: 10px;
  font-weight: 800;
  background: rgba(7, 11, 20, 0.8);
  color: #22d3ee;
  padding: 0 5px;
  border-radius: 4px;
}
.thumb-edit {
  position: absolute;
  inset: 0;
  background: rgba(7, 11, 20, 0.72);
  color: #22d3ee;
  font-size: 11px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0;
  transition: opacity 0.18s;
}
.sub-thumb:hover .thumb-edit {
  opacity: 1;
}
.sub-card-main {
  flex: 1;
  min-width: 0;
}
.sub-top-line {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}
.snap-tag {
  font-size: 11px;
  font-family: Consolas, monospace;
  color: #38bdf8;
  background: rgba(56, 189, 248, 0.12);
  padding: 1px 7px;
  border-radius: 4px;
}
.live-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: #34d399;
  font-weight: 700;
}
.vid-tag {
  font-size: 10.5px;
  font-weight: 700;
  color: #fbbf24;
  background: rgba(245, 158, 11, 0.15);
  border: 1px solid rgba(251, 191, 36, 0.35);
  padding: 1px 6px;
  border-radius: 4px;
}
.sub-name {
  font-size: 14.5px;
  font-weight: 700;
  color: #f8fafc;
  line-height: 1.42;
  white-space: normal;
  word-break: break-word;
}
.sub-bottom-line {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}
.sub-code {
  font-size: 11px;
  color: #64748b;
  font-family: Consolas, monospace;
}
.enter-bs-mini {
  height: 24px;
  padding: 0 10px;
  border-radius: 6px;
  font-size: 11.5px;
  font-weight: 700;
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.22), rgba(37, 99, 235, 0.28));
  border: 1px solid rgba(34, 211, 238, 0.45);
  color: #67e8f9;
  cursor: pointer;
  transition: all 0.18s;
  flex-shrink: 0;
}
.enter-bs-mini:hover {
  background: linear-gradient(135deg, #06b6d4, #2563eb);
  color: #fff;
}

/* 当前选中场景完整标题栏 */
.active-scn-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px;
  padding: 14px 20px;
  border-color: rgba(34, 211, 238, 0.35);
  background: linear-gradient(90deg, rgba(6, 182, 212, 0.12) 0%, rgba(15, 23, 42, 0.92) 60%);
}
.asb-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.asb-tag {
  font-size: 11px;
  font-weight: 800;
  color: #06131c;
  background: #22d3ee;
  padding: 2px 9px;
  border-radius: 5px;
}
.asb-title {
  font-size: 18px;
  font-weight: 800;
  color: #f8fafc;
}
.asb-code {
  font-family: Consolas, monospace;
  font-size: 12px;
  color: #94a3b8;
  background: rgba(255, 255, 255, 0.05);
  padding: 2px 8px;
  border-radius: 5px;
}
.asb-chip {
  font-size: 11px;
  color: #38bdf8;
  background: rgba(56, 189, 248, 0.12);
  padding: 2px 8px;
  border-radius: 5px;
}
.asb-right {
  display: flex;
  gap: 8px;
}

/* 主工作台双栏 */
.workbench-grid {
  display: grid;
  grid-template-columns: 1.08fr 1fr;
  gap: 20px;
  align-items: start;
}
.wb-left,
.wb-right {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.panel-block {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.p-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}
.p-title {
  font-size: 16px;
  font-weight: 700;
  color: #f8fafc;
}
.p-sub {
  font-size: 12.5px;
  color: #8b9bb4;
  margin-top: 3px;
}

/* 场景介绍专属面板 */
.intro-panel {
  border-color: rgba(56, 189, 248, 0.28);
}
.intro-content {
  font-size: 13.5px;
  line-height: 1.78;
  color: #e2e8f0;
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.07) 0%, rgba(8, 12, 22, 0.72) 100%);
  border-left: 3px solid #22d3ee;
  border-radius: 6px 10px 10px 6px;
  padding: 13px 16px;
}

/* 四大配套资料 2x2 */
.assets-2x2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.asset-tile {
  background: rgba(8, 12, 22, 0.68);
  border: 1px solid rgba(148, 163, 184, 0.15);
  border-radius: 11px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.tile-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.tile-badge {
  font-size: 12px;
  font-weight: 700;
}
.tile-badge.cyan { color: #22d3ee; }
.tile-badge.emerald { color: #34d399; }
.tile-badge.violet { color: #c084fc; }
.tile-badge.amber { color: #fbbf24; }
.tile-acts {
  display: flex;
  gap: 6px;
}
.mini-dl,
.mini-up {
  font-size: 11px;
  padding: 2px 9px;
  border-radius: 5px;
  cursor: pointer;
}
.mini-dl {
  background: rgba(16, 185, 129, 0.16);
  border: 1px solid rgba(16, 185, 129, 0.4);
  color: #34d399;
}
.mini-up {
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(148, 163, 184, 0.25);
  color: #cbd5e1;
}
.tile-filename {
  font-size: 12px;
  color: #cbd5e1;
  font-family: Consolas, monospace;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 网页篡改面板 */
.deface-box {
  border-color: rgba(245, 158, 11, 0.35);
}
.state-chip {
  font-size: 12px;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 6px;
  background: rgba(16, 185, 129, 0.15);
  color: #34d399;
}
.state-chip.hacked {
  background: rgba(244, 63, 94, 0.18);
  color: #fb7185;
}
.html-pair {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.html-card {
  background: rgba(8, 12, 22, 0.68);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 10px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.html-card.tamp {
  border-color: rgba(244, 63, 94, 0.28);
}
.hc-label {
  font-size: 12px;
  font-weight: 700;
  color: #e2e8f0;
}
.hc-name {
  font-size: 12px;
  color: #94a3b8;
  font-family: Consolas, monospace;
}
.hc-btns,
.deface-btns {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.guide-label {
  font-size: 12.5px;
  font-weight: 700;
  color: #94a3b8;
}
.guide-pre {
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.65;
  color: #cbd5e1;
  background: rgba(8, 12, 22, 0.62);
  border: 1px solid rgba(148, 163, 184, 0.12);
  border-radius: 10px;
  padding: 12px 14px;
}

.topo-nodes {
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.topo-node {
  background: rgba(8, 12, 22, 0.58);
  border: 1px solid rgba(148, 163, 184, 0.14);
  border-radius: 9px;
  padding: 9px 12px;
}
.tn-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.tn-name {
  font-size: 13px;
  font-weight: 700;
  color: #f8fafc;
}
.tn-vm,
.tn-snap {
  font-size: 12px;
  font-family: Consolas, monospace;
  color: #38bdf8;
  background: rgba(56, 189, 248, 0.12);
  padding: 1px 8px;
  border-radius: 5px;
}
.snap-save-btn {
  margin-left: auto;
  font-size: 11px;
  padding: 3px 9px;
  border-radius: 6px;
  background: rgba(16, 185, 129, 0.14);
  border: 1px solid rgba(16, 185, 129, 0.38);
  color: #34d399;
  cursor: pointer;
}

/* 右侧演练口选择卡片 */
.launch-panel {
  border-color: rgba(34, 211, 238, 0.32);
}
.net-mode-cards {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}
.mode-card {
  background: rgba(8, 12, 22, 0.68);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 10px;
  padding: 11px 12px;
  cursor: pointer;
  transition: all 0.18s;
}
.mode-card:hover {
  border-color: rgba(34, 211, 238, 0.45);
}
.mode-card.active {
  background: rgba(6, 182, 212, 0.13);
  border-color: #22d3ee;
  box-shadow: 0 0 14px rgba(6, 182, 212, 0.18);
}
.mc-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 5px;
  font-size: 11px;
}
.mc-port {
  font-family: Consolas, monospace;
  font-weight: 700;
}
.mc-port.emerald { color: #34d399; }
.mc-port.blue { color: #60a5fa; }
.mc-port.slate { color: #94a3b8; }
.mc-check { color: #22d3ee; font-weight: 700; }
.mc-title {
  font-size: 13px;
  font-weight: 700;
  color: #f8fafc;
}
.mc-desc {
  font-size: 11px;
  color: #8b9bb4;
  margin-top: 2px;
}

.static-inputs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.launch-btns {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.launch-main {
  height: 40px;
  padding: 0 22px;
  font-size: 14px;
}
.notice-box {
  font-size: 12px;
  color: #fbbf24;
  background: rgba(245, 158, 11, 0.12);
  border: 1px solid rgba(245, 158, 11, 0.3);
  border-radius: 8px;
  padding: 8px 12px;
}

.idle-box {
  text-align: center;
  padding: 36px 20px;
  border-radius: 10px;
  background: rgba(8, 12, 22, 0.58);
  border: 1px dashed rgba(148, 163, 184, 0.22);
  color: #94a3b8;
  font-size: 13px;
}
.idle-title {
  font-size: 15px;
  font-weight: 700;
  color: #cbd5e1;
  margin-bottom: 6px;
}

.rt-nodes-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.rt-card {
  background: rgba(8, 12, 22, 0.75);
  border: 1px solid rgba(16, 185, 129, 0.34);
  border-radius: 12px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.rt-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.rt-name {
  font-size: 15px;
  font-weight: 700;
  color: #f8fafc;
  margin-right: 8px;
}
.rt-snap-pill {
  font-size: 11px;
  font-family: Consolas, monospace;
  color: #22d3ee;
  background: rgba(6, 182, 212, 0.14);
  padding: 2px 8px;
  border-radius: 5px;
}
.rt-ips {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.ip-badge {
  font-size: 12px;
  font-family: Consolas, monospace;
  color: #34d399;
  background: rgba(16, 185, 129, 0.15);
  padding: 3px 10px;
  border-radius: 6px;
  cursor: pointer;
}
.mgmt-ip-badge {
  font-size: 12px;
  font-family: Consolas, monospace;
  color: #94a3b8;
  background: rgba(255, 255, 255, 0.06);
  padding: 3px 9px;
  border-radius: 6px;
  cursor: pointer;
}

.ep-cards {
  display: flex;
  flex-direction: column;
  gap: 9px;
}
.ep-item {
  background: rgba(20, 29, 48, 0.92);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 10px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.ep-top {
  display: flex;
  align-items: center;
  gap: 8px;
}
.ep-type-tag {
  font-size: 11px;
  font-weight: 800;
  padding: 2px 8px;
  border-radius: 5px;
  background: rgba(6, 182, 212, 0.2);
  color: #22d3ee;
}
.ep-type-tag.rdp {
  background: rgba(244, 63, 94, 0.22);
  color: #fb7185;
}
.ep-type-tag.ssh {
  background: rgba(16, 185, 129, 0.22);
  color: #34d399;
}
.ep-desc {
  font-size: 13px;
  font-weight: 600;
  color: #cbd5e1;
}
.ep-addr-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.ep-code {
  flex: 1;
  min-width: 190px;
  font-family: Consolas, monospace;
  font-size: 14px;
  color: #38bdf8;
  background: rgba(7, 11, 20, 0.85);
  padding: 6px 10px;
  border-radius: 6px;
}
.ep-actions {
  display: flex;
  gap: 6px;
}
.btn-cyber.sm {
  height: 30px;
  padding: 0 11px;
  font-size: 12px;
}
.ep-creds {
  display: flex;
  gap: 18px;
  flex-wrap: wrap;
  font-size: 12px;
  color: #94a3b8;
}
.ep-creds code {
  color: #f8fafc;
  font-family: Consolas, monospace;
}
.copy-pwd {
  margin-left: 6px;
  background: none;
  border: 1px solid rgba(148, 163, 184, 0.3);
  color: #cbd5e1;
  border-radius: 4px;
  padding: 0 6px;
  font-size: 11px;
  cursor: pointer;
}

.arch-mini-pill {
  display: inline-flex;
  align-items: center;
  height: 32px;
  padding: 0 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  color: #67e8f9;
  background: rgba(6, 182, 212, 0.12);
  border: 1px solid rgba(34, 211, 238, 0.3);
}

.port-channel-list {
  display: flex;
  flex-direction: column;
  gap: 11px;
  margin-top: 8px;
}
.pchan-card {
  padding: 11px 13px;
  border-radius: 10px;
  background: rgba(11, 17, 30, 0.82);
  border: 1px solid rgba(148, 163, 184, 0.22);
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.pchan-card.blue {
  border-color: rgba(56, 189, 248, 0.38);
}
.pchan-card.rose {
  border-color: rgba(251, 113, 133, 0.38);
}
.pchan-card.emerald {
  border-color: rgba(52, 211, 153, 0.42);
  background: rgba(9, 24, 22, 0.72);
}
.pchan-card.violet {
  border-color: rgba(192, 132, 252, 0.4);
}
.pchan-card.inactive {
  opacity: 0.76;
}
.pchan-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.pchan-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
}
.pchan-badge {
  font-family: Consolas, monospace;
  font-size: 11px;
  font-weight: 800;
  padding: 2px 8px;
  border-radius: 5px;
  background: rgba(56, 189, 248, 0.16);
  color: #38bdf8;
}
.pchan-badge.rose {
  background: rgba(251, 113, 133, 0.16);
  color: #fb7185;
}
.pchan-badge.emerald {
  background: rgba(52, 211, 153, 0.18);
  color: #34d399;
}
.pchan-badge.violet {
  background: rgba(192, 132, 252, 0.18);
  color: #d8b4fe;
}
.pchan-title {
  font-size: 13px;
  font-weight: 800;
  color: #f8fafc;
}
.pchan-ip {
  font-family: Consolas, monospace;
  font-size: 12.5px;
  font-weight: 700;
  color: #34d399;
  background: rgba(16, 185, 129, 0.12);
  border: 1px solid rgba(52, 211, 153, 0.32);
  padding: 2px 9px;
  border-radius: 6px;
  cursor: pointer;
}
.pchan-unplugged {
  font-size: 11.5px;
  color: #64748b;
}
.pchan-hint {
  font-size: 11.5px;
  color: #94a3b8;
  line-height: 1.45;
}

@media (max-width: 1140px) {
  .workbench-grid {
    grid-template-columns: 1fr;
  }
  .net-mode-cards {
    grid-template-columns: 1fr;
  }
}
</style>
