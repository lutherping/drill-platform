<template>
  <div v-loading="loading" class="bigscreen-root">
    <!-- 背景科技网格与光晕层 -->
    <div class="bs-grid-bg"></div>
    <div class="bs-glow top-glow"></div>

    <!-- ==================== 1. 顶部指挥大屏导航与计时 HUD ==================== -->
    <header class="bs-topbar">
      <div class="bs-top-left">
        <button type="button" class="hud-btn back" @click="goBack">
          <el-icon><ArrowLeft /></el-icon>
          <span>返回场景台</span>
        </button>

        <div class="bs-brand">
          <img src="/logo.png" alt="ZR Logo" class="bs-logo" />
          <div>
            <div class="bs-sys-title">网络安全实战应急演练指挥大屏</div>
            <div class="bs-sys-sub">CYBER EMERGENCY DRILL COMMAND & PLAYBACK CENTER</div>
          </div>
        </div>
      </div>

      <div class="bs-top-right">
        <!-- 演练正向计时器 -->
        <div class="drill-timer">
          <span class="dt-label">演练计时</span>
          <span class="dt-digits">{{ formattedTimer }}</span>
          <button type="button" class="dt-mini" @click="toggleTimer">
            {{ timerRunning ? '暂停' : '计时' }}
          </button>
          <button type="button" class="dt-mini" @click="resetTimer">归零</button>
        </div>

        <!-- 纯净投屏开关（隐藏上传/删除管理按钮） -->
        <button
          type="button"
          class="hud-btn"
          :class="{ active: pureMode }"
          title="开启后隐藏视频上传与删除按钮，适合正式向领导与客户投屏展示"
          @click="pureMode = !pureMode"
        >
          <span>{{ pureMode ? '👁 纯净投屏模式' : '⚙ 视频上传管理' }}</span>
        </button>

        <button type="button" class="hud-btn cyan" @click="togglePageFullscreen">
          <span>{{ isPageFullscreen ? '退出全屏' : '⛶ 大屏全屏' }}</span>
        </button>

        <div class="wall-clock">{{ nowClock }}</div>
      </div>
    </header>

    <!-- ==================== 2. 当前演练场景核心信息横幅 ==================== -->
    <section v-if="scenario" class="bs-scenario-banner">
      <div class="scn-cover-box">
        <img :src="resolveScenarioCover(scenario)" :alt="scenario.title" />
        <span class="live-pill" :class="{ on: scenario.status === 'running' }">
          <i class="dot"></i>
          {{ scenario.status === 'running' ? '靶机环境运行中' : '演练场景已就绪' }}
        </span>
      </div>

      <div class="scn-info-main">
        <div class="scn-meta-row">
          <span
            class="cat-pill"
            :style="{ color: catMeta.color, background: catMeta.bg, borderColor: catMeta.border }"
          >
            {{ catMeta.label }}
          </span>
          <span class="mono-pill">编号: {{ scenario.code }}</span>
          <span class="mono-pill">
            承载快照: VM #{{ scenario.nodes_config?.[0]?.pve_vmid || '-' }} ·
            {{ scenario.nodes_config?.[0]?.snapshot_name || '默认' }}
          </span>
          <span v-if="livePrimaryIp" class="mono-pill emerald">
            演练目标 IP: {{ livePrimaryIp }}
          </span>
          <span v-for="tag in scenario.tags || []" :key="tag" class="tag-chip">{{ tag }}</span>
        </div>

        <h1 class="scn-big-title">{{ scenario.title }}</h1>

        <p class="scn-desc-text">
          {{ scenario.scenario_intro || scenario.summary || '围绕真实业务场景开展攻击监测、应急响应与加固恢复全流程实战演练。' }}
        </p>
      </div>
    </section>

    <!-- ==================== 3. 主舞台：左侧三阶段切换轨 + 右侧高清视频放映厅 ==================== -->
    <main v-if="scenario" class="bs-main-stage">
      <!-- 左侧：三阶段脚本推进与视频上传管理轨 -->
      <aside class="stages-rail">
        <div class="rail-header">
          <span class="rh-title">🎬 演练阶段进程与视频切换</span>
          <span class="rh-count" :class="{ full: readyCount === 3 }">已备 {{ readyCount }}/3</span>
        </div>

        <div class="stages-stack">
          <div
            v-for="(st, idx) in stages"
            :key="st.key"
            class="bs-stage-card"
            :class="[
              st.theme,
              {
                selected: currentSlot === st.key,
                ready: Boolean(scenario[st.hasField])
              }
            ]"
            @click="selectStage(st.key)"
          >
            <div class="bsc-top">
              <span class="bsc-step">STAGE 0{{ idx + 1 }}</span>
              <span class="bsc-status" :class="{ ok: scenario[st.hasField] }">
                {{
                  currentSlot === st.key && scenario[st.hasField]
                    ? '▶ 当前正在演示'
                    : scenario[st.hasField]
                      ? '● 视频已就绪'
                      : '○ 暂未上传'
                }}
              </span>
            </div>

            <div class="bsc-title">{{ st.label }}</div>
            <div class="bsc-desc">{{ st.desc }}</div>

            <!-- 上传进度条或文件名 -->
            <div v-if="uploadingSlot === st.key" class="up-box" @click.stop>
              <div class="up-track">
                <div class="up-fill" :style="{ width: `${uploadPct}%` }"></div>
              </div>
              <div class="up-txt">正在上传 {{ uploadPct }}% ...</div>
            </div>
            <div v-else-if="scenario[st.hasField]" class="file-line" :title="scenario[st.nameField]">
              🎞️ {{ scenario[st.nameField] }}
            </div>

            <!-- 操作按钮行 -->
            <div class="bsc-actions" @click.stop>
              <button
                v-if="scenario[st.hasField]"
                type="button"
                class="stage-play-btn"
                :class="st.theme"
                @click="playStage(st.key, false)"
              >
                {{ currentSlot === st.key && viewMode === 'video' ? '▶ 重新播放' : '▶ 播放此阶段' }}
              </button>

              <button
                v-if="scenario[st.hasField]"
                type="button"
                class="stage-mini-btn"
                title="直接全屏播放该视频"
                @click="playStage(st.key, true)"
              >
                ⛶ 视频全屏
              </button>

              <template v-if="!pureMode">
                <label class="stage-mini-btn upload" :class="{ disabled: Boolean(uploadingSlot) }">
                  <input
                    type="file"
                    accept="video/mp4,video/webm,video/quicktime,video/*,.mp4,.webm,.mov,.mkv"
                    hidden
                    :disabled="Boolean(uploadingSlot)"
                    @change="onUploadVideo($event, st.key, st.label)"
                  />
                  <span>{{ scenario[st.hasField] ? '替换' : '⬆ 上传视频' }}</span>
                </label>

                <button
                  v-if="scenario[st.hasField]"
                  type="button"
                  class="stage-mini-btn"
                  title="下载视频文件"
                  @click="downloadScenarioAsset(scenario.id, st.key, scenario[st.nameField])"
                >
                  ⬇
                </button>

                <button
                  v-if="scenario[st.hasField]"
                  type="button"
                  class="stage-mini-btn danger"
                  title="移除该阶段视频"
                  @click="removeVideo(st.key, st.label)"
                >
                  ✕
                </button>
              </template>
            </div>
          </div>
        </div>
      </aside>

      <!-- 右侧：巨幕视频播放器 / 动态网络拓扑切换舱 -->
      <section class="cinema-deck">
        <div class="cinema-topbar">
          <div class="ct-left">
            <span class="playing-badge" :class="currentStageMeta?.theme">
              {{ viewMode === 'topo' ? '🕸️ 实时网络拓扑视图' : `当前阶段：${currentStageMeta?.label}` }}
            </span>
            <span v-if="viewMode === 'video' && currentHasVideo" class="ct-filename">
              {{ scenario[currentStageMeta?.nameField || ''] }}
            </span>
          </div>

          <div class="ct-right">
            <!-- 视图切换：实录视频 vs 动态拓扑图 -->
            <div class="pill-switch">
              <button
                type="button"
                class="ps-item"
                :class="{ on: viewMode === 'video' }"
                @click="viewMode = 'video'"
              >
                🎬 阶段视频画面
              </button>
              <button
                type="button"
                class="ps-item"
                :class="{ on: viewMode === 'topo' }"
                @click="viewMode = 'topo'"
              >
                🕸️ 场景网络拓扑
              </button>
            </div>

            <!-- 倍速与下一阶段 -->
            <template v-if="viewMode === 'video' && currentHasVideo">
              <div class="pill-switch">
                <button
                  v-for="sp in [1, 1.25, 1.5, 2]"
                  :key="sp"
                  type="button"
                  class="ps-item"
                  :class="{ on: playbackRate === sp }"
                  @click="setSpeed(sp)"
                >
                  {{ sp }}x
                </button>
              </div>

              <button type="button" class="hud-btn sm" @click="nextStage">下一阶段 ⏭</button>
              <button type="button" class="hud-btn cyan sm" @click="enterVideoFullscreen">
                ⛶ 画面全屏
              </button>
            </template>
          </div>
        </div>

        <!-- 主画面容器 -->
        <div class="cinema-screen">
          <!-- 1. 播放当前阶段实录视频 -->
          <video
            v-if="viewMode === 'video' && currentHasVideo && activeVideoUrl"
            ref="videoRef"
            :key="activeVideoUrl"
            :src="activeVideoUrl"
            controls
            autoplay
            playsinline
            class="big-video-el"
            @loadedmetadata="applySpeed"
          ></video>

          <!-- 2. 动态拓扑辅助展示模式 -->
          <div v-else-if="viewMode === 'topo'" class="topo-stage-box">
            <DynamicTopologyGraph :scenario="scenario" net-mode="dhcp" />
            <div v-if="scenario.attack_guide" class="guide-hud">
              <div class="gh-title">📋 本场景演练执行工序与处置要点</div>
              <pre class="gh-pre">{{ scenario.attack_guide }}</pre>
            </div>
          </div>

          <!-- 3. 当前阶段暂未上传视频时的待机提示 + 拓扑预览 -->
          <div v-else class="empty-video-standby">
            <div class="standby-topo">
              <DynamicTopologyGraph :scenario="scenario" net-mode="dhcp" />
            </div>

            <div class="standby-action">
              <div class="sa-title">
                当前选中【{{ currentStageMeta?.label }}】暂未上传备播视频
              </div>
              <p class="sa-sub">
                您可提前录制好本阶段的实操视频上传至此，现场演练推进到该环节时即可一键投屏播放。
              </p>
              <label v-if="!pureMode" class="big-upload-cta">
                <input
                  type="file"
                  accept="video/mp4,video/webm,video/quicktime,video/*,.mp4,.webm,.mov,.mkv"
                  hidden
                  :disabled="Boolean(uploadingSlot)"
                  @change="onUploadVideo($event, currentStageMeta!.key, currentStageMeta!.label)"
                />
                <span>⬆ 立即上传【{{ currentStageMeta?.label }}】视频</span>
              </label>
            </div>
          </div>
        </div>
      </section>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import DynamicTopologyGraph from '@/components/DynamicTopologyGraph.vue'
import { useAuthStore } from '@/stores/auth'
import {
  type AssetSlotType,
  downloadScenarioAsset,
  getCategoryMeta,
  resolveScenarioCover
} from '@/utils/rangeHelpers'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const loading = ref(false)
const scenario = ref<any | null>(null)
const pureMode = ref(false)
const isPageFullscreen = ref(false)
const viewMode = ref<'video' | 'topo'>('video')

interface StageMeta {
  key: 'video_attack' | 'video_detect' | 'video_response'
  label: string
  desc: string
  hasField: string
  nameField: string
  theme: 'rose' | 'amber' | 'emerald'
}

const stages: StageMeta[] = [
  {
    key: 'video_attack',
    label: '攻击者视角',
    desc: '侦察扫描、漏洞发现与攻击触发过程实录',
    hasField: 'has_video_attack',
    nameField: 'video_attack_filename',
    theme: 'rose'
  },
  {
    key: 'video_detect',
    label: '检测平台视频',
    desc: 'WAF / 态势感知安全设备监测与告警实录',
    hasField: 'has_video_detect',
    nameField: 'video_detect_filename',
    theme: 'amber'
  },
  {
    key: 'video_response',
    label: '应急处置视频',
    desc: '登录靶机日志溯源、止损清理与加固恢复实录',
    hasField: 'has_video_response',
    nameField: 'video_response_filename',
    theme: 'emerald'
  }
]

const currentSlot = ref<'video_attack' | 'video_detect' | 'video_response'>('video_attack')
const videoRef = ref<HTMLVideoElement | null>(null)
const playbackRate = ref(1)
const uploadingSlot = ref('')
const uploadPct = ref(0)
const cacheBust = ref(Date.now())

// 实时时钟与演练正向计时器
const nowClock = ref('')
const elapsedSec = ref(0)
const timerRunning = ref(true)
let clockInterval: number | null = null

const catMeta = computed(() => getCategoryMeta(scenario.value?.category || 'vulfocus'))
const currentStageMeta = computed(() => stages.find((s) => s.key === currentSlot.value) || stages[0])
const currentHasVideo = computed(() => Boolean(scenario.value?.[currentStageMeta.value.hasField]))

const readyCount = computed(() => {
  if (!scenario.value) return 0
  return stages.filter((s) => Boolean(scenario.value[s.hasField])).length
})

const livePrimaryIp = computed(() => {
  return scenario.value?.runtime_json?.nodes?.[0]?.primary_ip || ''
})

const formattedTimer = computed(() => {
  const h = String(Math.floor(elapsedSec.value / 3600)).padStart(2, '0')
  const m = String(Math.floor((elapsedSec.value % 3600) / 60)).padStart(2, '0')
  const s = String(elapsedSec.value % 60).padStart(2, '0')
  return `${h}:${m}:${s}`
})

const activeVideoUrl = computed(() => {
  if (!scenario.value?.id || !currentHasVideo.value) return ''
  const tok = encodeURIComponent(auth.token || localStorage.getItem('drill_token') || '')
  const ver = encodeURIComponent(scenario.value.updated_at || '') + '_' + cacheBust.value
  return `/api/v1/range/scenarios/${scenario.value.id}/stream/${currentSlot.value}?token=${tok}&v=${ver}`
})

function tickClock() {
  const d = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  nowClock.value = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
  if (timerRunning.value) {
    elapsedSec.value += 1
  }
}

function toggleTimer() {
  timerRunning.value = !timerRunning.value
}

function resetTimer() {
  elapsedSec.value = 0
}

async function fetchScenario() {
  const id = Number(route.params.id)
  if (!id) return
  loading.value = true
  try {
    const { data } = await http.get(`/range/scenarios/${id}`)
    scenario.value = data
    // 自动定位到第一个已上传视频的阶段，若都未上传则默认第1阶段
    const firstReady = stages.find((s) => Boolean(data[s.hasField]))
    if (firstReady) {
      currentSlot.value = firstReady.key
    }
  } finally {
    loading.value = false
  }
}

function goBack() {
  if (scenario.value?.category) {
    router.push(`/scenarios/category/${scenario.value.category}`)
  } else {
    router.push('/scenarios')
  }
}

function selectStage(slot: 'video_attack' | 'video_detect' | 'video_response') {
  currentSlot.value = slot
  viewMode.value = 'video'
}

async function playStage(slot: 'video_attack' | 'video_detect' | 'video_response', fullscreen: boolean) {
  currentSlot.value = slot
  viewMode.value = 'video'
  cacheBust.value = Date.now()
  await nextTick()
  if (videoRef.value) {
    videoRef.value.currentTime = 0
    videoRef.value.playbackRate = playbackRate.value
    videoRef.value.play().catch(() => {})
    if (fullscreen) {
      enterVideoFullscreen()
    }
  }
}

function nextStage() {
  const idx = stages.findIndex((s) => s.key === currentSlot.value)
  const next = stages[(idx + 1) % stages.length]
  selectStage(next.key)
}

function setSpeed(sp: number) {
  playbackRate.value = sp
  if (videoRef.value) {
    videoRef.value.playbackRate = sp
  }
}

function applySpeed() {
  if (videoRef.value) {
    videoRef.value.playbackRate = playbackRate.value
  }
}

function enterVideoFullscreen() {
  const el = videoRef.value as any
  if (!el) return
  if (el.requestFullscreen) el.requestFullscreen()
  else if (el.webkitRequestFullscreen) el.webkitRequestFullscreen()
}

function togglePageFullscreen() {
  if (!document.fullscreenElement) {
    document.documentElement.requestFullscreen?.()
  } else {
    document.exitFullscreen?.()
  }
}

function onFsChange() {
  isPageFullscreen.value = Boolean(document.fullscreenElement)
}

async function onUploadVideo(ev: Event, slot: AssetSlotType, label: string) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !scenario.value?.id) return

  uploadingSlot.value = slot
  uploadPct.value = 0
  const fd = new FormData()
  fd.append('file', file)

  try {
    const { data } = await http.post(`/range/scenarios/${scenario.value.id}/files/${slot}`, fd, {
      timeout: 0,
      onUploadProgress: (prog) => {
        if (prog.total) {
          uploadPct.value = Math.min(99, Math.round((prog.loaded * 100) / prog.total))
        }
      }
    })
    uploadPct.value = 100
    scenario.value = data
    currentSlot.value = slot as any
    viewMode.value = 'video'
    cacheBust.value = Date.now()
    ElMessage.success(`【${label}】视频已上传就绪`)
  } finally {
    uploadingSlot.value = ''
    uploadPct.value = 0
    input.value = ''
  }
}

async function removeVideo(slot: 'video_attack' | 'video_detect' | 'video_response', label: string) {
  if (!scenario.value?.id) return
  await ElMessageBox.confirm(`确认移除【${label}】实录视频吗？`, '移除确认', { type: 'warning' })
  const { data } = await http.delete(`/range/scenarios/${scenario.value.id}/files/${slot}`)
  scenario.value = data
  ElMessage.success(`已移除【${label}】视频`)
}

onMounted(() => {
  tickClock()
  clockInterval = window.setInterval(tickClock, 1000)
  document.addEventListener('fullscreenchange', onFsChange)
  fetchScenario()
})

onUnmounted(() => {
  if (clockInterval) clearInterval(clockInterval)
  document.removeEventListener('fullscreenchange', onFsChange)
})
</script>

<style scoped>
.bigscreen-root {
  width: 100vw;
  height: 100vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background: #040812;
  color: #f8fafc;
  position: relative;
  padding: 12px 20px 16px;
  gap: 12px;
}

.bs-grid-bg {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(34, 211, 238, 0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(34, 211, 238, 0.035) 1px, transparent 1px);
  background-size: 32px 32px;
  pointer-events: none;
}
.bs-glow.top-glow {
  position: absolute;
  top: -120px;
  left: 50%;
  transform: translateX(-50%);
  width: 900px;
  height: 260px;
  background: radial-gradient(ellipse at center, rgba(6, 182, 212, 0.22), transparent 70%);
  pointer-events: none;
}

/* 1. 顶部大屏指挥栏 */
.bs-topbar {
  position: relative;
  z-index: 2;
  height: 58px;
  padding: 0 18px;
  border-radius: 12px;
  background: linear-gradient(90deg, rgba(12, 20, 38, 0.95), rgba(8, 14, 28, 0.92), rgba(12, 20, 38, 0.95));
  border: 1px solid rgba(34, 211, 238, 0.32);
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.45);
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-shrink: 0;
}
.bs-top-left,
.bs-top-right {
  display: flex;
  align-items: center;
  gap: 14px;
}
.bs-brand {
  display: flex;
  align-items: center;
  gap: 11px;
}
.bs-logo {
  width: 36px;
  height: 36px;
  object-fit: contain;
  filter: drop-shadow(0 0 8px rgba(244, 63, 94, 0.4));
}
.bs-sys-title {
  font-size: 18px;
  font-weight: 900;
  letter-spacing: 1.2px;
  background: linear-gradient(90deg, #f8fafc, #67e8f9);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}
.bs-sys-sub {
  font-size: 10px;
  letter-spacing: 1.4px;
  color: #38bdf8;
  font-weight: 700;
}

.hud-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 13px;
  border-radius: 8px;
  background: rgba(15, 23, 42, 0.85);
  border: 1px solid rgba(148, 163, 184, 0.28);
  color: #e2e8f0;
  font-size: 12.5px;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.18s;
}
.hud-btn:hover {
  border-color: #22d3ee;
  color: #22d3ee;
}
.hud-btn.active {
  background: rgba(16, 185, 129, 0.16);
  border-color: #34d399;
  color: #34d399;
}
.hud-btn.cyan {
  background: linear-gradient(135deg, rgba(6, 182, 212, 0.25), rgba(37, 99, 235, 0.28));
  border-color: rgba(34, 211, 238, 0.55);
  color: #67e8f9;
}
.hud-btn.sm {
  height: 28px;
  padding: 0 10px;
  font-size: 11.5px;
}

.drill-timer {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 10px;
  border-radius: 8px;
  background: rgba(6, 11, 22, 0.9);
  border: 1px solid rgba(34, 211, 238, 0.28);
}
.dt-label {
  font-size: 11px;
  color: #94a3b8;
}
.dt-digits {
  font-family: Consolas, monospace;
  font-size: 15px;
  font-weight: 800;
  color: #34d399;
  letter-spacing: 0.8px;
}
.dt-mini {
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(148, 163, 184, 0.24);
  color: #cbd5e1;
  font-size: 11px;
  padding: 1px 7px;
  border-radius: 4px;
  cursor: pointer;
}
.dt-mini:hover {
  color: #22d3ee;
  border-color: #22d3ee;
}
.wall-clock {
  font-family: Consolas, monospace;
  font-size: 13.5px;
  font-weight: 700;
  color: #94a3b8;
}

/* 2. 当前演练场景横幅 */
.bs-scenario-banner {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 12px 18px;
  border-radius: 13px;
  background: linear-gradient(135deg, rgba(14, 23, 43, 0.94), rgba(9, 15, 29, 0.96));
  border: 1px solid rgba(56, 189, 248, 0.26);
  flex-shrink: 0;
}
.scn-cover-box {
  position: relative;
  width: 186px;
  height: 98px;
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid rgba(34, 211, 238, 0.42);
  flex-shrink: 0;
}
.scn-cover-box img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.live-pill {
  position: absolute;
  left: 7px;
  bottom: 6px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 10.5px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 99px;
  background: rgba(7, 11, 20, 0.86);
  color: #cbd5e1;
  border: 1px solid rgba(148, 163, 184, 0.3);
}
.live-pill .dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #38bdf8;
}
.live-pill.on {
  color: #34d399;
  border-color: rgba(16, 185, 129, 0.5);
}
.live-pill.on .dot {
  background: #10b981;
  box-shadow: 0 0 8px #10b981;
}

.scn-info-main {
  flex: 1;
  min-width: 0;
}
.scn-meta-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 5px;
}
.cat-pill {
  font-size: 11px;
  font-weight: 800;
  padding: 2px 9px;
  border-radius: 5px;
  border: 1px solid;
}
.mono-pill {
  font-family: Consolas, monospace;
  font-size: 11.5px;
  color: #cbd5e1;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(148, 163, 184, 0.16);
  padding: 1px 8px;
  border-radius: 5px;
}
.mono-pill.emerald {
  color: #34d399;
  background: rgba(16, 185, 129, 0.12);
  border-color: rgba(16, 185, 129, 0.35);
}
.tag-chip {
  font-size: 11px;
  color: #38bdf8;
  background: rgba(56, 189, 248, 0.1);
  padding: 1px 8px;
  border-radius: 5px;
}
.scn-big-title {
  font-size: 22px;
  font-weight: 900;
  color: #f8fafc;
  letter-spacing: 0.4px;
  margin: 0 0 4px;
}
.scn-desc-text {
  font-size: 13px;
  color: #94a3b8;
  line-height: 1.55;
  margin: 0;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

/* 3. 主舞台：左侧三阶段轨 + 右侧巨幕放映厅 */
.bs-main-stage {
  position: relative;
  z-index: 2;
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 360px 1fr;
  gap: 14px;
}

.stages-rail {
  background: rgba(10, 16, 30, 0.92);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 13px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  overflow-y: auto;
}
.rail-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.rh-title {
  font-size: 14px;
  font-weight: 800;
  color: #f1f5f9;
}
.rh-count {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 9px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.14);
  color: #cbd5e1;
}
.rh-count.full {
  background: rgba(16, 185, 129, 0.18);
  color: #34d399;
}

.stages-stack {
  display: flex;
  flex-direction: column;
  gap: 11px;
  flex: 1;
}
.bs-stage-card {
  flex: 1;
  background: rgba(6, 10, 20, 0.82);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 11px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  cursor: pointer;
  transition: all 0.2s;
}
.bs-stage-card:hover {
  border-color: rgba(56, 189, 248, 0.45);
}
.bs-stage-card.selected.rose {
  border-color: #fb7185;
  background: linear-gradient(135deg, rgba(244, 63, 94, 0.16), rgba(8, 12, 24, 0.94));
  box-shadow: 0 0 22px rgba(244, 63, 94, 0.2);
}
.bs-stage-card.selected.amber {
  border-color: #fbbf24;
  background: linear-gradient(135deg, rgba(245, 158, 11, 0.16), rgba(8, 12, 24, 0.94));
  box-shadow: 0 0 22px rgba(245, 158, 11, 0.2);
}
.bs-stage-card.selected.emerald {
  border-color: #34d399;
  background: linear-gradient(135deg, rgba(16, 185, 129, 0.16), rgba(8, 12, 24, 0.94));
  box-shadow: 0 0 22px rgba(16, 185, 129, 0.2);
}

.bsc-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.bsc-step {
  font-family: Consolas, monospace;
  font-size: 11px;
  font-weight: 800;
  padding: 1px 7px;
  border-radius: 4px;
}
.bs-stage-card.rose .bsc-step { color: #fda4af; background: rgba(244, 63, 94, 0.18); }
.bs-stage-card.amber .bsc-step { color: #fde68a; background: rgba(245, 158, 11, 0.18); }
.bs-stage-card.emerald .bsc-step { color: #6ee7b7; background: rgba(16, 185, 129, 0.18); }

.bsc-status {
  font-size: 11px;
  color: #64748b;
  font-weight: 700;
}
.bsc-status.ok {
  color: #34d399;
}
.bsc-title {
  font-size: 16px;
  font-weight: 800;
  color: #f8fafc;
}
.bsc-desc {
  font-size: 12px;
  color: #94a3b8;
  line-height: 1.45;
}
.file-line {
  font-size: 11px;
  font-family: Consolas, monospace;
  color: #cbd5e1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.up-box {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.up-track {
  height: 5px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.2);
  overflow: hidden;
}
.up-fill {
  height: 100%;
  background: linear-gradient(90deg, #06b6d4, #10b981);
}
.up-txt {
  font-size: 11px;
  color: #22d3ee;
}

.bsc-actions {
  margin-top: auto;
  padding-top: 4px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.stage-play-btn {
  height: 28px;
  padding: 0 12px;
  border-radius: 6px;
  border: none;
  font-size: 12px;
  font-weight: 800;
  cursor: pointer;
}
.stage-play-btn.rose { background: linear-gradient(135deg, #fb7185, #e11d48); color: #fff; }
.stage-play-btn.amber { background: linear-gradient(135deg, #fbbf24, #d97706); color: #111827; }
.stage-play-btn.emerald { background: linear-gradient(135deg, #34d399, #059669); color: #042f2e; }

.stage-mini-btn {
  height: 26px;
  padding: 0 8px;
  border-radius: 5px;
  font-size: 11px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(148, 163, 184, 0.24);
  color: #cbd5e1;
  display: inline-flex;
  align-items: center;
  cursor: pointer;
}
.stage-mini-btn:hover {
  border-color: #22d3ee;
  color: #22d3ee;
}
.stage-mini-btn.upload {
  color: #38bdf8;
  border-color: rgba(56, 189, 248, 0.38);
}
.stage-mini-btn.danger:hover {
  color: #fb7185;
  border-color: #f43f5e;
}
.stage-mini-btn.disabled {
  opacity: 0.45;
  pointer-events: none;
}

/* 右侧：巨幕放映舱 */
.cinema-deck {
  background: rgba(7, 11, 22, 0.96);
  border: 1px solid rgba(34, 211, 238, 0.34);
  border-radius: 13px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-height: 0;
}
.cinema-topbar {
  height: 46px;
  padding: 0 16px;
  background: rgba(15, 23, 42, 0.95);
  border-bottom: 1px solid rgba(148, 163, 184, 0.15);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}
.ct-left,
.ct-right {
  display: flex;
  align-items: center;
  gap: 10px;
}
.playing-badge {
  font-size: 12.5px;
  font-weight: 800;
  padding: 3px 11px;
  border-radius: 6px;
  background: rgba(6, 182, 212, 0.16);
  color: #22d3ee;
}
.playing-badge.rose { background: rgba(244, 63, 94, 0.18); color: #fda4af; }
.playing-badge.amber { background: rgba(245, 158, 11, 0.18); color: #fde68a; }
.playing-badge.emerald { background: rgba(16, 185, 129, 0.18); color: #6ee7b7; }

.ct-filename {
  font-size: 12px;
  font-family: Consolas, monospace;
  color: #94a3b8;
}
.pill-switch {
  display: flex;
  gap: 3px;
  padding: 3px;
  border-radius: 7px;
  background: rgba(5, 9, 18, 0.9);
  border: 1px solid rgba(148, 163, 184, 0.16);
}
.ps-item {
  padding: 3px 9px;
  border-radius: 5px;
  border: none;
  background: transparent;
  color: #94a3b8;
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
}
.ps-item.on {
  background: rgba(6, 182, 212, 0.22);
  color: #22d3ee;
}

.cinema-screen {
  flex: 1;
  min-height: 0;
  background: #02040a;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  position: relative;
}
.big-video-el {
  width: 100%;
  height: 100%;
  max-height: 100%;
  object-fit: contain;
  background: #000;
  outline: none;
}

.topo-stage-box {
  width: 100%;
  height: 100%;
  padding: 18px 24px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
  justify-content: center;
}
.guide-hud {
  background: rgba(15, 23, 42, 0.78);
  border: 1px solid rgba(56, 189, 248, 0.24);
  border-radius: 10px;
  padding: 12px 16px;
}
.gh-title {
  font-size: 12.5px;
  font-weight: 700;
  color: #38bdf8;
  margin-bottom: 6px;
}
.gh-pre {
  margin: 0;
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.6;
  color: #cbd5e1;
}

.empty-video-standby {
  width: 100%;
  height: 100%;
  padding: 20px 28px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  gap: 18px;
}
.standby-topo {
  width: 100%;
  max-width: 820px;
}
.standby-action {
  text-align: center;
  background: rgba(15, 23, 42, 0.85);
  border: 1px dashed rgba(56, 189, 248, 0.38);
  border-radius: 12px;
  padding: 16px 28px;
}
.sa-title {
  font-size: 15px;
  font-weight: 800;
  color: #f1f5f9;
}
.sa-sub {
  font-size: 12.5px;
  color: #94a3b8;
  margin: 6px 0 12px;
}
.big-upload-cta {
  display: inline-flex;
  align-items: center;
  height: 36px;
  padding: 0 20px;
  border-radius: 8px;
  background: linear-gradient(135deg, #06b6d4, #2563eb);
  color: #fff;
  font-size: 13px;
  font-weight: 800;
  cursor: pointer;
}

@media (max-width: 1100px) {
  .bigscreen-root {
    height: auto;
    min-height: 100vh;
    overflow-y: auto;
  }
  .bs-main-stage {
    grid-template-columns: 1fr;
  }
}
</style>
