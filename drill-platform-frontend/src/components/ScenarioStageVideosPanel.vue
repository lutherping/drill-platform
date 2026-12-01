<template>
  <section class="range-panel stage-videos-panel">
    <div class="svp-header">
      <div class="svp-title-group">
        <div class="svp-headline">
          <span class="svp-title">🎬 演练三阶段实录备播中心</span>
          <span class="ready-pill" :class="{ full: readyCount === 3 }">
            已备播 {{ readyCount }} / 3 个阶段视频
          </span>
        </div>
        <p class="svp-sub">
          提前录制并上传本快照场景的三个阶段实操视频；现场演练推进到哪一环节即可随时一键点播或全屏投屏，确保现场演示零翻车。
        </p>
      </div>

      <button
        v-if="playerOpen"
        type="button"
        class="btn-cyber ghost sm"
        @click="closePlayer"
      >
        收起播放器 ▲
      </button>
    </div>

    <!-- 三阶段横向卡片矩阵 -->
    <div class="stages-grid">
      <div
        v-for="(st, idx) in stages"
        :key="st.key"
        class="stage-card"
        :class="[
          st.theme,
          {
            active: playerOpen && currentSlot === st.key,
            ready: Boolean(scenario?.[st.hasField])
          }
        ]"
      >
        <div class="sc-top">
          <span class="sc-step">STAGE 0{{ idx + 1 }}</span>
          <span class="sc-status" :class="{ ok: scenario?.[st.hasField] }">
            {{ scenario?.[st.hasField] ? '● 视频已就绪' : '○ 待上传视频' }}
          </span>
        </div>

        <div class="sc-main">
          <div class="sc-name">{{ st.label }}</div>
          <div class="sc-desc">{{ st.desc }}</div>
        </div>

        <div class="sc-file" :title="scenario?.[st.nameField] || ''">
          <template v-if="uploadingSlot === st.key">
            <div class="up-progress-wrap">
              <div class="up-progress-bar" :style="{ width: `${uploadPct}%` }"></div>
            </div>
            <span class="up-pct-txt">正在上传视频 {{ uploadPct }}% ...</span>
          </template>
          <template v-else>
            {{ scenario?.[st.hasField] ? scenario[st.nameField] : '支持 MP4 / WEBM / MOV 高清录屏文件' }}
          </template>
        </div>

        <div class="sc-actions">
          <button
            v-if="scenario?.[st.hasField]"
            type="button"
            class="play-btn"
            :class="st.theme"
            @click="playStage(st.key, false)"
          >
            {{ playerOpen && currentSlot === st.key ? '▶ 正在播放' : '▶ 播放本阶段' }}
          </button>

          <button
            v-if="scenario?.[st.hasField]"
            type="button"
            class="mini-act"
            title="直接全屏投屏播放该阶段视频"
            @click="playStage(st.key, true)"
          >
            ⛶ 全屏
          </button>

          <label class="mini-act up" :class="{ disabled: Boolean(uploadingSlot) }">
            <input
              type="file"
              accept="video/mp4,video/webm,video/quicktime,video/*,.mp4,.webm,.mov,.mkv"
              hidden
              :disabled="Boolean(uploadingSlot)"
              @change="onUploadVideo($event, st.key, st.label)"
            />
            <span>{{ scenario?.[st.hasField] ? '替换视频' : '⬆ 上传视频' }}</span>
          </label>

          <button
            v-if="scenario?.[st.hasField]"
            type="button"
            class="mini-act"
            title="下载原视频文件到本地"
            @click="downloadScenarioAsset(scenario.id, st.key, scenario[st.nameField])"
          >
            ⬇ 下载
          </button>

          <button
            v-if="scenario?.[st.hasField]"
            type="button"
            class="mini-act danger"
            title="移除本阶段视频"
            @click="removeVideo(st.key, st.label)"
          >
            ✕
          </button>
        </div>
      </div>
    </div>

    <!-- 内嵌高清影院级演练播放器 -->
    <div v-if="playerOpen && activeVideoUrl" class="theater-box">
      <div class="theater-bar">
        <div class="tb-left">
          <span class="now-playing-dot"></span>
          <span class="tb-label">当前放映：{{ currentStageMeta?.label }}</span>
          <span class="tb-fname">{{ scenario?.[currentStageMeta?.nameField || ''] }}</span>
        </div>

        <div class="tb-controls">
          <!-- 播放器内直接快速切阶段 -->
          <div class="quick-stages">
            <button
              v-for="st in stages"
              :key="st.key"
              type="button"
              class="qs-pill"
              :class="{ on: currentSlot === st.key, disabled: !scenario?.[st.hasField] }"
              :disabled="!scenario?.[st.hasField]"
              @click="playStage(st.key, false)"
            >
              {{ st.short }}
            </button>
          </div>

          <!-- 倍速切换 -->
          <div class="speed-group">
            <button
              v-for="sp in [1, 1.25, 1.5, 2]"
              :key="sp"
              type="button"
              class="sp-pill"
              :class="{ on: playbackRate === sp }"
              @click="setSpeed(sp)"
            >
              {{ sp }}x
            </button>
          </div>

          <button type="button" class="btn-cyber primary sm" @click="enterFullscreen">
            ⛶ 全屏投屏
          </button>
        </div>
      </div>

      <div class="video-viewport">
        <video
          ref="videoRef"
          :key="activeVideoUrl"
          :src="activeVideoUrl"
          controls
          autoplay
          playsinline
          class="html5-player"
          @loadedmetadata="applySpeed"
        ></video>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { type AssetSlotType, downloadScenarioAsset } from '@/utils/rangeHelpers'

const props = defineProps<{
  scenario: any
}>()

const emit = defineEmits<{
  (e: 'updated', updatedScenario: any): void
}>()

const auth = useAuthStore()

interface StageMeta {
  key: 'video_attack' | 'video_detect' | 'video_response'
  label: string
  short: string
  desc: string
  hasField: string
  nameField: string
  theme: 'rose' | 'amber' | 'emerald'
}

const stages: StageMeta[] = [
  {
    key: 'video_attack',
    label: '攻击者视角',
    short: '① 攻击视角',
    desc: '演练推进至攻击复现阶段时播放（信息收集、漏洞扫描与触发实录）',
    hasField: 'has_video_attack',
    nameField: 'video_attack_filename',
    theme: 'rose'
  },
  {
    key: 'video_detect',
    label: '检测平台视频',
    short: '② 检测平台',
    desc: '演练推进至监测预警阶段时播放（WAF / 态势感知实时告警与流量识别实录）',
    hasField: 'has_video_detect',
    nameField: 'video_detect_filename',
    theme: 'amber'
  },
  {
    key: 'video_response',
    label: '应急处置视频',
    short: '③ 应急处置',
    desc: '演练推进至止损恢复阶段时播放（上机日志溯源、后门清理与加固恢复实录）',
    hasField: 'has_video_response',
    nameField: 'video_response_filename',
    theme: 'emerald'
  }
]

const playerOpen = ref(false)
const currentSlot = ref<'video_attack' | 'video_detect' | 'video_response'>('video_attack')
const videoRef = ref<HTMLVideoElement | null>(null)
const playbackRate = ref(1)

const uploadingSlot = ref<string>('')
const uploadPct = ref<number>(0)
const cacheBust = ref<number>(Date.now())

const readyCount = computed(() => {
  if (!props.scenario) return 0
  return stages.filter((s) => Boolean(props.scenario[s.hasField])).length
})

const currentStageMeta = computed(() => stages.find((s) => s.key === currentSlot.value))

const activeVideoUrl = computed(() => {
  if (!playerOpen.value || !props.scenario?.id) return ''
  const meta = currentStageMeta.value
  if (!meta || !props.scenario[meta.hasField]) return ''
  const tok = encodeURIComponent(auth.token || localStorage.getItem('drill_token') || '')
  const ver = encodeURIComponent(props.scenario.updated_at || '') + '_' + cacheBust.value
  return `/api/v1/range/scenarios/${props.scenario.id}/stream/${currentSlot.value}?token=${tok}&v=${ver}`
})

// 切换不同快照子场景时自动收起上一个场景的视频播放器
watch(
  () => props.scenario?.id,
  () => {
    playerOpen.value = false
    playbackRate.value = 1
  }
)

async function playStage(slot: 'video_attack' | 'video_detect' | 'video_response', goFullscreen: boolean) {
  currentSlot.value = slot
  playerOpen.value = true
  await nextTick()
  if (videoRef.value) {
    videoRef.value.playbackRate = playbackRate.value
    videoRef.value.play().catch(() => {})
    if (goFullscreen) {
      enterFullscreen()
    }
  }
}

function closePlayer() {
  if (videoRef.value) {
    videoRef.value.pause()
  }
  playerOpen.value = false
}

function setSpeed(rate: number) {
  playbackRate.value = rate
  if (videoRef.value) {
    videoRef.value.playbackRate = rate
  }
}

function applySpeed() {
  if (videoRef.value) {
    videoRef.value.playbackRate = playbackRate.value
  }
}

function enterFullscreen() {
  const el = videoRef.value as any
  if (!el) return
  if (el.requestFullscreen) {
    el.requestFullscreen()
  } else if (el.webkitRequestFullscreen) {
    el.webkitRequestFullscreen()
  }
}

async function onUploadVideo(ev: Event, slot: AssetSlotType, stageLabel: string) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !props.scenario?.id) return

  uploadingSlot.value = slot
  uploadPct.value = 0
  const fd = new FormData()
  fd.append('file', file)

  try {
    const { data } = await http.post(`/range/scenarios/${props.scenario.id}/files/${slot}`, fd, {
      timeout: 0,
      onUploadProgress: (prog) => {
        if (prog.total) {
          uploadPct.value = Math.min(99, Math.round((prog.loaded * 100) / prog.total))
        }
      }
    })
    uploadPct.value = 100
    cacheBust.value = Date.now()
    emit('updated', data)
    ElMessage.success(`【${stageLabel}】视频上传成功：${file.name}`)
  } finally {
    uploadingSlot.value = ''
    uploadPct.value = 0
    input.value = ''
  }
}

async function removeVideo(slot: 'video_attack' | 'video_detect' | 'video_response', stageLabel: string) {
  if (!props.scenario?.id) return
  await ElMessageBox.confirm(`确认移除本场景的【${stageLabel}】实录视频吗？`, '移除视频确认', {
    type: 'warning'
  })
  const { data } = await http.delete(`/range/scenarios/${props.scenario.id}/files/${slot}`)
  if (currentSlot.value === slot) {
    closePlayer()
  }
  emit('updated', data)
  ElMessage.success(`已移除【${stageLabel}】视频`)
}
</script>

<style scoped>
.stage-videos-panel {
  border-color: rgba(56, 189, 248, 0.3);
  background:
    radial-gradient(ellipse 50% 90% at 95% 0%, rgba(244, 63, 94, 0.08), transparent 70%),
    radial-gradient(ellipse 50% 90% at 5% 100%, rgba(16, 185, 129, 0.08), transparent 70%),
    rgba(13, 20, 36, 0.92);
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.svp-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
}
.svp-headline {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.svp-title {
  font-size: 16px;
  font-weight: 800;
  color: #f8fafc;
}
.ready-pill {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 10px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.14);
  color: #cbd5e1;
  border: 1px solid rgba(148, 163, 184, 0.25);
}
.ready-pill.full {
  background: rgba(16, 185, 129, 0.16);
  color: #34d399;
  border-color: rgba(16, 185, 129, 0.42);
}
.svp-sub {
  font-size: 12.5px;
  color: #8b9bb4;
  margin-top: 4px;
}

.stages-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}

.stage-card {
  background: rgba(8, 12, 22, 0.78);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 12px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  transition: all 0.2s;
}
.stage-card.rose.ready { border-color: rgba(251, 113, 133, 0.36); }
.stage-card.amber.ready { border-color: rgba(251, 191, 36, 0.36); }
.stage-card.emerald.ready { border-color: rgba(52, 211, 153, 0.36); }

.stage-card.active.rose {
  border-color: #fb7185;
  box-shadow: 0 0 20px rgba(244, 63, 94, 0.22);
  background: linear-gradient(180deg, rgba(244, 63, 94, 0.12) 0%, rgba(8, 12, 22, 0.9) 100%);
}
.stage-card.active.amber {
  border-color: #fbbf24;
  box-shadow: 0 0 20px rgba(245, 158, 11, 0.22);
  background: linear-gradient(180deg, rgba(245, 158, 11, 0.12) 0%, rgba(8, 12, 22, 0.9) 100%);
}
.stage-card.active.emerald {
  border-color: #34d399;
  box-shadow: 0 0 20px rgba(16, 185, 129, 0.22);
  background: linear-gradient(180deg, rgba(16, 185, 129, 0.12) 0%, rgba(8, 12, 22, 0.9) 100%);
}

.sc-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.sc-step {
  font-family: Consolas, monospace;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.8px;
  padding: 2px 8px;
  border-radius: 5px;
  background: rgba(255, 255, 255, 0.06);
  color: #cbd5e1;
}
.stage-card.rose .sc-step { color: #fda4af; background: rgba(244, 63, 94, 0.16); }
.stage-card.amber .sc-step { color: #fde68a; background: rgba(245, 158, 11, 0.16); }
.stage-card.emerald .sc-step { color: #6ee7b7; background: rgba(16, 185, 129, 0.16); }

.sc-status {
  font-size: 11.5px;
  color: #64748b;
  font-weight: 600;
}
.sc-status.ok {
  color: #34d399;
}

.sc-name {
  font-size: 15.5px;
  font-weight: 800;
  color: #f8fafc;
}
.sc-desc {
  font-size: 12px;
  color: #94a3b8;
  line-height: 1.48;
  margin-top: 3px;
}

.sc-file {
  font-size: 11.5px;
  font-family: Consolas, monospace;
  color: #cbd5e1;
  background: rgba(15, 23, 42, 0.78);
  border: 1px solid rgba(148, 163, 184, 0.13);
  border-radius: 6px;
  padding: 6px 9px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-top: auto;
}
.up-progress-wrap {
  height: 5px;
  background: rgba(148, 163, 184, 0.2);
  border-radius: 99px;
  overflow: hidden;
  margin-bottom: 4px;
}
.up-progress-bar {
  height: 100%;
  background: linear-gradient(90deg, #06b6d4, #10b981);
  transition: width 0.2s;
}
.up-pct-txt {
  color: #22d3ee;
  font-size: 11px;
}

.sc-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.play-btn {
  height: 30px;
  padding: 0 13px;
  border-radius: 7px;
  border: none;
  font-size: 12px;
  font-weight: 800;
  color: #071019;
  cursor: pointer;
  transition: filter 0.18s;
}
.play-btn.rose { background: linear-gradient(135deg, #fb7185, #f43f5e); color: #fff; }
.play-btn.amber { background: linear-gradient(135deg, #fbbf24, #f59e0b); color: #111827; }
.play-btn.emerald { background: linear-gradient(135deg, #34d399, #10b981); color: #052e16; }
.play-btn:hover { filter: brightness(1.1); }

.mini-act {
  height: 28px;
  padding: 0 9px;
  border-radius: 6px;
  font-size: 11.5px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(148, 163, 184, 0.24);
  color: #e2e8f0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.mini-act:hover {
  border-color: #22d3ee;
  color: #22d3ee;
}
.mini-act.up {
  border-color: rgba(56, 189, 248, 0.4);
  color: #38bdf8;
}
.mini-act.danger:hover {
  border-color: #f43f5e;
  color: #fb7185;
}
.mini-act.disabled {
  opacity: 0.5;
  pointer-events: none;
}

/* 展开影院级视频播放舱 */
.theater-box {
  background: #050811;
  border: 1px solid rgba(34, 211, 238, 0.38);
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 16px 42px rgba(0, 0, 0, 0.55);
}
.theater-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding: 10px 16px;
  background: rgba(15, 23, 42, 0.95);
  border-bottom: 1px solid rgba(148, 163, 184, 0.15);
}
.tb-left {
  display: flex;
  align-items: center;
  gap: 9px;
}
.now-playing-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #10b981;
  box-shadow: 0 0 8px #10b981;
}
.tb-label {
  font-size: 13.5px;
  font-weight: 800;
  color: #f8fafc;
}
.tb-fname {
  font-size: 12px;
  font-family: Consolas, monospace;
  color: #94a3b8;
}

.tb-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.quick-stages,
.speed-group {
  display: flex;
  gap: 4px;
  background: rgba(7, 11, 20, 0.85);
  padding: 3px;
  border-radius: 7px;
  border: 1px solid rgba(148, 163, 184, 0.16);
}
.qs-pill,
.sp-pill {
  padding: 3px 9px;
  border-radius: 5px;
  border: none;
  background: transparent;
  color: #94a3b8;
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
}
.qs-pill.on,
.sp-pill.on {
  background: rgba(6, 182, 212, 0.22);
  color: #22d3ee;
}
.qs-pill.disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.video-viewport {
  width: 100%;
  background: #000;
  display: flex;
  justify-content: center;
}
.html5-player {
  width: 100%;
  max-height: 560px;
  display: block;
  outline: none;
}

@media (max-width: 1060px) {
  .stages-grid {
    grid-template-columns: 1fr;
  }
}
</style>
