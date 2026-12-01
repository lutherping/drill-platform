<template>
  <div class="topo-canvas-wrap">
    <!-- 顶部图例与实时链路状态条 -->
    <div class="topo-topbar">
      <div class="topo-status">
        <span class="pulse-dot" :class="{ live: isRunning }"></span>
        <span class="topo-title">
          {{ isMultiTarget ? '多靶机横向移动 + 四口分流实战拓扑图' : '四物理网口分流接入（二口客户网 · 三口攻击 · 四口应急）动态拓扑图' }}
        </span>
      </div>
      <div class="topo-legend">
        <span class="leg-item"><i class="line-sample ext"></i>二口·客户网 ({{ custModeLabel }})</span>
        <span class="leg-item"><i class="line-sample atk"></i>三口·攻击直连 (10.10.30.x)</span>
        <span class="leg-item"><i class="line-sample rsp"></i>四口·应急专口 (10.10.40.x)</span>
        <span v-if="isMultiTarget" class="leg-item"><i class="line-sample int"></i>vmbr10 仅主机横向</span>
      </div>
    </div>

    <!-- ======================================================================
         模式 1：单靶机三演练网口（二口客户网 + 三口攻击口 + 四口应急口）动态拓扑图
         ====================================================================== -->
    <svg
      v-if="!isMultiTarget"
      viewBox="0 0 840 265"
      class="topo-svg"
      xmlns="http://www.w3.org/2000/svg"
    >
      <defs>
        <filter id="neonGlow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="3" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      <!-- 三路演练网口连接轨迹 -->
      <!-- 1. 上路：第2口 vmbr1 客户网络 -->
      <path d="M 272 52 L 505 52 L 548 92" class="track-base" />
      <path d="M 272 52 L 505 52 L 548 92" class="flow-line ext" :class="{ fast: isRunning && hasCustIp }" />
      <circle v-if="isRunning && hasCustIp" r="4" fill="#38bdf8">
        <animateMotion dur="2.2s" repeatCount="indefinite" path="M 272 52 L 505 52 L 548 92" />
      </circle>

      <!-- 2. 中路：第3口 vmbr2 攻击人员专口 -->
      <path d="M 272 126 L 548 126" class="track-atk" />
      <path d="M 272 126 L 548 126" class="flow-line atk" :class="{ fast: isRunning }" />
      <circle v-if="isRunning" r="4" fill="#fb7185">
        <animateMotion dur="1.8s" repeatCount="indefinite" path="M 272 126 L 548 126" />
      </circle>

      <!-- 3. 下路：第4口 vmbr3 应急处置带外专口 -->
      <path d="M 272 202 L 505 202 L 548 162" class="track-rsp" />
      <path d="M 272 202 L 505 202 L 548 162" class="flow-line rsp" :class="{ fast: isRunning }" />
      <circle v-if="isRunning" r="4" fill="#34d399">
        <animateMotion dur="2.1s" repeatCount="indefinite" path="M 272 202 L 505 202 L 548 162" />
      </circle>

      <!-- 左侧通道1：第2口 客户网络演练接入 -->
      <g transform="translate(18, 18)">
        <rect width="254" height="64" rx="10" class="node-rect client" />
        <text x="14" y="24" class="n-title">🌐 第2口 · 客户网络演练口 (vmbr1)</text>
        <text x="14" y="42" class="n-sub">客户交换机接入 ({{ custModeLabel }} · 可选接入)</text>
        <text x="14" y="57" class="n-mono cyan">靶机二口 IP: {{ custIpDisplay }}</text>
      </g>

      <!-- 左侧通道2：第3口 攻击人员直连专口 -->
      <g transform="translate(18, 94)">
        <rect width="254" height="64" rx="10" class="node-rect atk-box" />
        <text x="14" y="24" class="n-title">🎯 第3口 · 攻击人员专口 (vmbr2)</text>
        <text x="14" y="42" class="n-sub">攻击电脑网线直插自动拿 10.10.30.x</text>
        <text x="14" y="57" class="n-mono rose">靶机三口 IP: {{ atkIpDisplay }}</text>
      </g>

      <!-- 左侧通道3：第4口 应急人员直连专口 -->
      <g transform="translate(18, 170)">
        <rect width="254" height="68" rx="10" class="node-rect rsp-box" />
        <text x="14" y="24" class="n-title">🛡️ 第4口 · 应急处置专口 (vmbr3)</text>
        <text x="14" y="42" class="n-sub">应急网线直插 10.10.40.x · 业务断网不断连</text>
        <text x="14" y="59" class="n-mono emerald">靶机四口 IP: {{ rspIpDisplay }}</text>
      </g>

      <!-- 右侧核心节点：三网卡承载靶机 -->
      <g transform="translate(548, 42)">
        <rect
          width="274"
          height="172"
          rx="14"
          class="node-rect target"
          :class="{ running: isRunning }"
        />
        <circle cx="252" cy="24" r="5" :fill="isRunning ? '#10b981' : '#64748b'">
          <animate v-if="isRunning" attributeName="r" values="4;7;4" dur="1.8s" repeatCount="indefinite" />
          <animate v-if="isRunning" attributeName="opacity" values="1;0.45;1" dur="1.8s" repeatCount="indefinite" />
        </circle>

        <text x="16" y="27" class="n-title">{{ firstNode.node_name || '演练承载靶机' }}</text>
        <text x="16" y="46" class="n-mono cyan">
          VM #{{ firstNode.pve_vmid || '-' }} · 快照: {{ firstNode.snapshot_name || 'current' }}
        </text>

        <rect x="14" y="58" width="246" height="68" rx="7" fill="rgba(7,11,20,0.86)" stroke="rgba(56,189,248,0.28)" />
        <text x="24" y="76" class="nic-ip">• 二口(客户网): {{ custIpDisplay }}</text>
        <text x="24" y="94" class="nic-ip">• 三口(攻击口): {{ atkIpDisplay }}</text>
        <text x="24" y="112" class="nic-ip">• 四口(应急口): {{ rspIpDisplay }}</text>

        <text x="16" y="146" class="n-ports">开放服务: {{ serviceBadges(firstNode) }}</text>
        <text x="16" y="162" class="n-mono muted">口1 (vmbr0 3.3.3.x) 仅用于平台底层管控</text>
      </g>
    </svg>

    <!-- ======================================================================
         模式 2：综合攻击多靶机协同（二口/三口外部突破 + vmbr10 横向 + 四口全程应急）
         ====================================================================== -->
    <svg
      v-else
      viewBox="0 0 900 290"
      class="topo-svg"
      xmlns="http://www.w3.org/2000/svg"
    >
      <defs>
        <filter id="neonGlowMulti" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="3.5" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      <!-- 右侧仅主机隔离内网安全域 -->
      <rect
        x="488"
        y="16"
        width="396"
        height="196"
        rx="14"
        fill="rgba(168, 85, 247, 0.04)"
        stroke="rgba(168, 85, 247, 0.35)"
        stroke-dasharray="6 5"
      />
      <text x="686" y="36" text-anchor="middle" class="zone-label">
        盒内隔离内网域 · vmbr10 仅主机虚拟交换网 (二口/三口物理不可达)
      </text>

      <!-- 二口客户网 + 三口攻击口 -> 边界跳板机 -->
      <path d="M 188 82 L 236 104" class="flow-line ext" :class="{ fast: isRunning }" />
      <path d="M 188 152 L 236 132" class="flow-line atk" :class="{ fast: isRunning }" />

      <!-- 边界机 -> vmbr10 -> 内网目标机 -->
      <path d="M 460 118 L 512 118" class="flow-line int" :class="{ fast: isRunning }" />
      <path d="M 626 118 L 668 118" class="flow-line int" :class="{ fast: isRunning }" />

      <!-- 底部四口应急处置专口直连两台靶机 -->
      <path d="M 350 248 L 350 186" class="flow-line rsp" :class="{ fast: isRunning }" />
      <path d="M 556 248 L 770 248 L 770 186" class="flow-line rsp" :class="{ fast: isRunning }" />

      <circle v-if="isRunning" r="4" fill="#fb7185">
        <animateMotion dur="1.6s" repeatCount="indefinite" path="M 188 152 L 236 132" />
      </circle>
      <circle v-if="isRunning" r="4.2" fill="#c084fc">
        <animateMotion dur="2.1s" repeatCount="indefinite" path="M 460 118 L 668 118" />
      </circle>

      <!-- 左上：第2口 客户网 -->
      <g transform="translate(14, 48)">
        <rect width="174" height="58" rx="9" class="node-rect client" />
        <text x="12" y="23" class="n-title">🌐 二口·客户网 (vmbr1)</text>
        <text x="12" y="43" class="n-mono cyan">{{ custIpDisplay }}</text>
      </g>

      <!-- 左下：第3口 攻击专口 -->
      <g transform="translate(14, 120)">
        <rect width="174" height="58" rx="9" class="node-rect atk-box" />
        <text x="12" y="23" class="n-title">🎯 三口·攻击口 (vmbr2)</text>
        <text x="12" y="43" class="n-mono rose">{{ atkIpDisplay }}</text>
      </g>

      <!-- 中左：第1台 边界跳板机 -->
      <g transform="translate(236, 52)">
        <rect width="224" height="134" rx="13" class="node-rect target" :class="{ running: isRunning }" />
        <text x="14" y="24" class="n-title">{{ firstNode.node_name || '第1台：边界跳板机' }}</text>
        <text x="14" y="42" class="n-mono cyan">
          VM #{{ firstNode.pve_vmid }} · {{ firstNode.snapshot_name || 'current' }}
        </text>
        <rect x="12" y="52" width="96" height="44" rx="6" fill="rgba(6,182,212,0.12)" stroke="rgba(34,211,238,0.38)" />
        <text x="60" y="69" text-anchor="middle" class="nic-mini cyan">对外(二/三口)</text>
        <text x="60" y="86" text-anchor="middle" class="nic-ip">{{ node1ExtIp }}</text>

        <rect x="116" y="52" width="96" height="44" rx="6" fill="rgba(168,85,247,0.14)" stroke="rgba(192,132,252,0.42)" />
        <text x="164" y="69" text-anchor="middle" class="nic-mini violet">对内(vmbr10)</text>
        <text x="164" y="86" text-anchor="middle" class="nic-ip">{{ internalIpOf(firstNode, '172.16.10.10') }}</text>

        <text x="14" y="118" class="n-ports">四口应急: {{ rspIpDisplay }}</text>
      </g>

      <!-- 中右：vmbr10 交换机 -->
      <g transform="translate(512, 82)">
        <rect width="114" height="72" rx="10" class="node-rect hostonly-sw" />
        <text x="57" y="26" text-anchor="middle" class="n-mono violet">vmbr10</text>
        <text x="57" y="44" text-anchor="middle" class="n-sub">仅主机内网</text>
        <text x="57" y="60" text-anchor="middle" class="nic-ip">172.16.10.0/24</text>
      </g>

      <!-- 最右：第2台 内网目标机 -->
      <g transform="translate(668, 52)">
        <rect width="204" height="134" rx="13" class="node-rect internal-target" :class="{ running: isRunning }" />
        <text x="14" y="24" class="n-title">{{ secondNode.node_name || '第2台：内网目标机' }}</text>
        <text x="14" y="42" class="n-mono violet">
          VM #{{ secondNode.pve_vmid }} · {{ secondNode.snapshot_name || 'current' }}
        </text>
        <rect x="14" y="52" width="176" height="44" rx="6" fill="rgba(168,85,247,0.12)" stroke="rgba(192,132,252,0.38)" />
        <text x="102" y="69" text-anchor="middle" class="nic-mini violet">横向内网地址 (vmbr10)</text>
        <text x="102" y="86" text-anchor="middle" class="nic-ip">{{ secondInternalIp }}</text>
        <text x="14" y="118" class="n-mono emerald">四口应急: {{ secondRspIp }}</text>
      </g>

      <!-- 底部：第4口 应急处置带外通道 -->
      <g transform="translate(274, 228)">
        <rect width="282" height="42" rx="9" class="node-rect rsp-box" />
        <text x="141" y="18" text-anchor="middle" class="n-title-sm">🛡️ 第4口 · 应急处置专口 (vmbr3 · 10.10.40.0/24)</text>
        <text x="141" y="34" text-anchor="middle" class="n-mono emerald">应急人员直连两台靶机排查处置 · 业务断网不断连</text>
      </g>
    </svg>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  scenario: any
  netMode?: string
}>()

const nodes = computed(() => props.scenario?.nodes_config || [])
const isMultiTarget = computed(() => nodes.value.length > 1)
const isRunning = computed(() => props.scenario?.status === 'running')

const firstNode = computed(() => nodes.value[0] || {})
const secondNode = computed(() => nodes.value[1] || {})

const rtNode0 = computed(() => props.scenario?.runtime_json?.nodes?.[0] || {})
const rtNode1 = computed(() => props.scenario?.runtime_json?.nodes?.[1] || {})

const custModeLabel = computed(() => {
  if (props.netMode === 'static') return '静态IP'
  if (props.netMode === 'standalone') return '独立模式不接客户网'
  return 'DHCP自动获取'
})

const hasCustIp = computed(() => Boolean(isRunning.value && rtNode0.value?.customer_ip))

const custIpDisplay = computed(() => {
  if (props.netMode === 'standalone') return '未启用(独立演练)'
  if (isRunning.value) {
    return rtNode0.value?.customer_ip || '未插二口网线/待分配'
  }
  return props.netMode === 'static' ? '待配客户静态IP' : '接入客户网自动获取'
})

const atkIpDisplay = computed(() => {
  if (isRunning.value) {
    return rtNode0.value?.attacker_ip || '10.10.30.x (分配中)'
  }
  return '10.10.30.x (自动分配)'
})

const rspIpDisplay = computed(() => {
  if (isRunning.value) {
    return rtNode0.value?.responder_ip || '10.10.40.x (分配中)'
  }
  return '10.10.40.x (自动分配)'
})

const node1ExtIp = computed(() => {
  if (isRunning.value) {
    return rtNode0.value?.customer_ip || rtNode0.value?.attacker_ip || rtNode0.value?.primary_ip || '分配中'
  }
  return '二口/三口地址'
})

const secondInternalIp = computed(() => {
  if (isRunning.value && rtNode1.value?.internal_ip) return rtNode1.value.internal_ip
  return internalIpOf(secondNode.value, secondNode.value?.fallback_ip || '172.16.10.20')
})

const secondRspIp = computed(() => {
  if (isRunning.value) return rtNode1.value?.responder_ip || '10.10.40.x'
  return '10.10.40.x'
})

function internalIpOf(node: any, fallback: string) {
  const intNic = (node?.nics || []).find((n: any) => n.role === 'internal_only')
  return (intNic?.ip || '').split('/')[0] || fallback
}

function serviceBadges(node: any) {
  const methods = node?.access_methods || []
  if (!methods.length) return '系统端口'
  return methods.map((m: any) => `${String(m.type).toUpperCase()}:${m.port}`).join(' / ')
}
</script>

<style scoped>
.topo-canvas-wrap {
  background:
    radial-gradient(circle at 50% 50%, rgba(6, 182, 212, 0.07), transparent 72%),
    linear-gradient(rgba(56, 189, 248, 0.03) 1px, transparent 1px),
    linear-gradient(90deg, rgba(56, 189, 248, 0.03) 1px, transparent 1px),
    #070c18;
  background-size: 100% 100%, 24px 24px, 24px 24px;
  border: 1px solid rgba(56, 189, 248, 0.24);
  border-radius: 13px;
  padding: 12px 14px 8px;
}

.topo-topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 6px;
}
.topo-status {
  display: flex;
  align-items: center;
  gap: 8px;
}
.pulse-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #22d3ee;
  box-shadow: 0 0 8px #22d3ee;
}
.pulse-dot.live {
  background: #10b981;
  box-shadow: 0 0 10px #10b981;
}
.topo-title {
  font-size: 12px;
  font-weight: 700;
  color: #e2e8f0;
}
.topo-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 11px;
  color: #94a3b8;
}
.leg-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.line-sample {
  display: inline-block;
  width: 18px;
  height: 2px;
}
.line-sample.ext { background: #38bdf8; }
.line-sample.atk { background: #fb7185; }
.line-sample.rsp { background: #34d399; }
.line-sample.int { background: #c084fc; }

.topo-svg {
  width: 100%;
  height: auto;
  display: block;
}

.track-base {
  fill: none;
  stroke: rgba(56, 189, 248, 0.16);
  stroke-width: 2.6;
}
.track-atk {
  fill: none;
  stroke: rgba(251, 113, 133, 0.16);
  stroke-width: 2.6;
}
.track-rsp {
  fill: none;
  stroke: rgba(52, 211, 153, 0.16);
  stroke-width: 2.6;
}

.flow-line {
  fill: none;
  stroke-width: 2.2;
  stroke-dasharray: 8 7;
}
.flow-line.fast {
  animation: topoDash 1.2s linear infinite;
}
.flow-line.ext { stroke: #38bdf8; }
.flow-line.atk { stroke: #fb7185; }
.flow-line.rsp { stroke: #34d399; }
.flow-line.int { stroke: #c084fc; }

@keyframes topoDash {
  from { stroke-dashoffset: 30; }
  to { stroke-dashoffset: 0; }
}

.node-rect {
  fill: rgba(15, 23, 42, 0.94);
  stroke: rgba(148, 163, 184, 0.28);
  stroke-width: 1.5;
}
.node-rect.client {
  stroke: rgba(56, 189, 248, 0.45);
}
.node-rect.atk-box {
  fill: rgba(28, 14, 24, 0.92);
  stroke: rgba(251, 113, 133, 0.45);
}
.node-rect.rsp-box {
  fill: rgba(10, 29, 24, 0.92);
  stroke: rgba(52, 211, 153, 0.48);
}
.node-rect.hostonly-sw {
  fill: rgba(32, 18, 56, 0.92);
  stroke: rgba(192, 132, 252, 0.55);
}
.node-rect.target {
  fill: rgba(17, 27, 48, 0.96);
  stroke: rgba(56, 189, 248, 0.5);
}
.node-rect.internal-target {
  fill: rgba(17, 27, 48, 0.96);
  stroke: rgba(192, 132, 252, 0.52);
}
.node-rect.target.running,
.node-rect.internal-target.running {
  stroke: #10b981;
  stroke-width: 2;
}

.n-title {
  fill: #f8fafc;
  font-size: 12.5px;
  font-weight: 700;
}
.n-title-sm {
  fill: #f1f5f9;
  font-size: 11.5px;
  font-weight: 700;
}
.n-sub {
  fill: #94a3b8;
  font-size: 10.5px;
}
.n-mono {
  font-family: Consolas, monospace;
  font-size: 11px;
  font-weight: 700;
}
.n-mono.cyan { fill: #38bdf8; }
.n-mono.rose { fill: #fb7185; }
.n-mono.emerald { fill: #34d399; }
.n-mono.violet { fill: #d8b4fe; }
.n-mono.muted { fill: #64748b; font-weight: 600; font-size: 10.5px; }

.n-ports {
  fill: #cbd5e1;
  font-size: 11px;
  font-family: Consolas, monospace;
}
.zone-label {
  fill: #d8b4fe;
  font-size: 11.5px;
  font-weight: 700;
}
.nic-mini {
  font-size: 10px;
  font-weight: 700;
}
.nic-mini.cyan { fill: #38bdf8; }
.nic-mini.violet { fill: #d8b4fe; }
.nic-ip {
  fill: #e2e8f0;
  font-family: Consolas, monospace;
  font-size: 11px;
}
</style>
