<template>
  <div class="waf-topo-wrap">
    <!-- 顶部状态与动态图例 -->
    <div class="topo-topbar">
      <div class="topo-status">
        <span class="pulse-dot" :class="{ live: isRunning }"></span>
        <span class="topo-title">内置 Web 应用防火墙 (WAF) 反向代理防护与流量清洗动态拓扑</span>
      </div>
      <div class="topo-legend">
        <span class="leg-item"><i class="dot-sample block"></i>恶意攻击流量 (WAF 实时拦截)</span>
        <span class="leg-item"><i class="dot-sample clean"></i>正常访问流量 (清洗回源放行)</span>
        <span class="leg-item"><i class="line-sample soc"></i>:9443 告警控制台</span>
        <span class="leg-item"><i class="line-sample mgmt"></i>口1 平台管控</span>
      </div>
    </div>

    <svg viewBox="0 0 900 300" class="topo-svg" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <filter id="wafGlow" x="-25%" y="-25%" width="150%" height="150%">
          <feGaussianBlur stdDeviation="3.5" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <linearGradient id="shieldBarrierGrad" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="rgba(244, 63, 94, 0.1)" />
          <stop offset="50%" stop-color="#10b981" />
          <stop offset="100%" stop-color="rgba(6, 182, 212, 0.1)" />
        </linearGradient>
      </defs>

      <!-- ==================== 底层链路轨迹 ==================== -->
      <!-- 1. 外部网口 -> 内置WAF 上路：恶意攻击测试流量 -->
      <path d="M 206 96 L 336 96" class="track-attack" />
      <path d="M 206 96 L 336 96" class="flow-line attack" :class="{ fast: isRunning }" />

      <!-- 2. 外部网口 -> 内置WAF -> 后端靶机 下路：正常业务与清洗回源流量 -->
      <path d="M 206 142 L 348 142" class="track-clean" />
      <path d="M 578 142 L 668 142" class="track-clean" />
      <path d="M 206 142 L 348 142" class="flow-line clean" :class="{ fast: isRunning }" />
      <path d="M 578 142 L 668 142" class="flow-line clean-pass" :class="{ fast: isRunning }" />

      <!-- 3. 底部 口1 管理网桥 -> 内置WAF & 后端靶机 -->
      <path d="M 245 256 L 410 256 L 410 194" class="flow-line mgmt" />
      <path d="M 245 256 L 774 256 L 774 190" class="flow-line mgmt" />

      <!-- 4. 内置WAF -> 底部告警投屏与控制台 (:9443) -->
      <path d="M 510 194 L 510 236" class="flow-line soc" :class="{ fast: isRunning }" />

      <!-- ==================== 动态粒子与拦截护盾特效 ==================== -->
      <!-- 恶意攻击红色光球：飞向 WAF 前置护盾(x=338)即被拦截消散 -->
      <circle v-if="isRunning" r="4.5" fill="#fb7185">
        <animateMotion dur="1.7s" repeatCount="indefinite" path="M 206 96 L 336 96" />
        <animate attributeName="opacity" values="1;1;0" keyTimes="0;0.88;1" dur="1.7s" repeatCount="indefinite" />
      </circle>

      <!-- WAF 前置激光拦截护盾条 + 脉冲拦截波纹 -->
      <line x1="340" y1="62" x2="340" y2="176" stroke="url(#shieldBarrierGrad)" stroke-width="3.5" />
      <circle v-if="isRunning" cx="338" cy="96" r="6" fill="none" stroke="#fb7185" stroke-width="1.8">
        <animate attributeName="r" values="3;13" dur="1.7s" begin="1.45s" repeatCount="indefinite" />
        <animate attributeName="opacity" values="0.95;0" dur="1.7s" begin="1.45s" repeatCount="indefinite" />
      </circle>
      <rect x="242" y="73" width="84" height="17" rx="4" fill="rgba(127, 29, 29, 0.72)" stroke="rgba(251, 113, 133, 0.45)" />
      <text x="284" y="85" text-anchor="middle" class="tag-mini rose">SQLi/RCE 阻断 ✕</text>

      <!-- 正常访问青绿光球：穿过 WAF 清洗后直达右侧后端靶机 -->
      <circle v-if="isRunning" r="4" fill="#22d3ee">
        <animateMotion dur="2.6s" repeatCount="indefinite" path="M 206 142 L 668 142" />
      </circle>
      <circle v-if="isRunning" r="4" fill="#34d399">
        <animateMotion dur="2.6s" begin="1.3s" repeatCount="indefinite" path="M 206 142 L 668 142" />
      </circle>
      <rect x="586" y="118" width="74" height="17" rx="4" fill="rgba(6, 78, 59, 0.75)" stroke="rgba(52, 211, 153, 0.45)" />
      <text x="623" y="130" text-anchor="middle" class="tag-mini emerald">净流量回源 ✓</text>

      <!-- 告警上报光球：WAF -> 9443 监测大屏 -->
      <circle v-if="isRunning" r="3.5" fill="#38bdf8">
        <animateMotion dur="1.8s" repeatCount="indefinite" path="M 510 194 L 510 236" />
      </circle>

      <!-- ==================== 1. 左侧节点：客户演练网接入端 ==================== -->
      <g transform="translate(16, 56)">
        <rect width="190" height="126" rx="12" class="node-rect client" />
        <text x="14" y="25" class="n-title">客户现场演练网络</text>
        <text x="14" y="43" class="n-sub">攻击验证机 / 参演访问终端</text>

        <rect x="12" y="54" width="166" height="28" rx="6" fill="rgba(7, 11, 20, 0.85)" stroke="rgba(34, 211, 238, 0.35)" />
        <text x="95" y="72" text-anchor="middle" class="n-mono cyan">{{ bridgeLabel }}</text>

        <text x="14" y="102" class="n-ports">• 攻击脚本请求 WAF 代理站点</text>
        <text x="14" y="116" class="n-ports">• 正常业务浏览器访问验证</text>
      </g>

      <!-- ==================== 2. 中央核心节点：内置 Web 应用防火墙 (WAF) ==================== -->
      <g transform="translate(348, 44)">
        <rect width="230" height="150" rx="14" class="node-rect waf-core" :class="{ running: isRunning }" />

        <!-- 运行状态呼吸灯 -->
        <circle cx="208" cy="23" r="5" :fill="isRunning ? '#10b981' : '#64748b'">
          <animate v-if="isRunning" attributeName="r" values="4;7;4" dur="1.8s" repeatCount="indefinite" />
          <animate v-if="isRunning" attributeName="opacity" values="1;0.4;1" dur="1.8s" repeatCount="indefinite" />
        </circle>

        <text x="16" y="26" class="n-title">🛡️ 内置 Web 应用防火墙</text>
        <text x="16" y="45" class="n-mono emerald">
          VM #{{ vmid || '102' }} · {{ isRunning ? '防护引擎在线' : '待机未启动' }}
        </text>

        <rect x="14" y="56" width="202" height="44" rx="7" fill="rgba(6, 24, 22, 0.82)" stroke="rgba(16, 185, 129, 0.4)" />
        <text x="115" y="73" text-anchor="middle" class="nic-mini emerald">演练网代理与控制台地址 ({{ modeBadge }})</text>
        <text x="115" y="91" text-anchor="middle" class="n-mono cyan">{{ displayIp }}</text>

        <text x="16" y="120" class="n-ports">反向代理监听: HTTP/80 · HTTPS/443</text>
        <text x="16" y="137" class="n-ports">语义分析检测 · 实时告警 · IP封禁</text>
      </g>

      <!-- ==================== 3. 右侧节点：受保护演练靶机 (Upstream) ==================== -->
      <g transform="translate(668, 56)">
        <rect width="214" height="134" rx="13" class="node-rect upstream" :class="{ running: hasLiveTarget }" />
        <text x="14" y="25" class="n-title">场景库受保护 Web 靶机</text>
        <text x="14" y="44" class="n-mono sky">{{ targetTitle }}</text>

        <rect x="14" y="56" width="186" height="40" rx="6" fill="rgba(7, 11, 20, 0.82)" stroke="rgba(56, 189, 248, 0.32)" />
        <text x="107" y="72" text-anchor="middle" class="nic-mini sky">WAF 上游回源地址 (Upstream)</text>
        <text x="107" y="88" text-anchor="middle" class="nic-ip">{{ targetIpText }}</text>

        <text x="14" y="116" class="n-ports">同网段二层互通 · 承载真实业务站点</text>
      </g>

      <!-- ==================== 4. 底部左：口1 平台管理网桥 ==================== -->
      <g transform="translate(65, 236)">
        <rect width="180" height="42" rx="9" class="node-rect mgmt-box" />
        <text x="90" y="18" text-anchor="middle" class="n-sub">口1 平台管理网桥 (vmbr0)</text>
        <text x="90" y="34" text-anchor="middle" class="n-mono muted">PVE 启停调度 · 3.3.3.0/24</text>
      </g>

      <!-- ==================== 5. 底部中右：现场大屏告警与拦截审计控制台 ==================== -->
      <g transform="translate(432, 236)">
        <rect width="276" height="46" rx="9" class="node-rect soc-box" :class="{ running: isRunning }" />
        <text x="138" y="19" text-anchor="middle" class="n-title-sm">📊 现场投屏 · WAF 安全监测控制台</text>
        <text x="138" y="36" text-anchor="middle" class="n-mono cyan">{{ consoleText }}</text>
      </g>
    </svg>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  vmid?: number | null
  bridge?: string
  netMode?: string
  staticIp?: string
  liveIp?: string
  mgmtProto?: string
  mgmtPort?: number
  isRunning?: boolean
  runningScenarios?: any[]
}>()

const bridgeLabel = computed(() => {
  if (props.netMode === 'standalone') return '第3口 · vmbr2 (10.10.30.x 直连)'
  return '二口客户网 + 三口攻击口 + 四口应急口'
})

const modeBadge = computed(() => {
  if (props.netMode === 'static') return '静态IP'
  if (props.netMode === 'keep') return '原配置'
  return 'DHCP动态'
})

const displayIp = computed(() => {
  if (props.isRunning && props.liveIp) return props.liveIp
  if (props.netMode === 'static' && props.staticIp) return props.staticIp.split('/')[0]
  return '启动后自动获取客户网 IP'
})

const consoleText = computed(() => {
  const proto = props.mgmtProto || 'https'
  const port = props.mgmtPort || 9443
  if (props.isRunning && props.liveIp) {
    return `${proto}://${props.liveIp}:${port} (实时告警展示)`
  }
  return `${proto}://<WAF_IP>:${port} (攻击告警与规则审计)`
})

const firstRunningTarget = computed(() => {
  const list = props.runningScenarios || []
  return list.length > 0 ? list[0] : null
})

const hasLiveTarget = computed(() => Boolean(firstRunningTarget.value))

const targetTitle = computed(() => {
  if (firstRunningTarget.value) {
    const n0 = firstRunningTarget.value.nodes_config?.[0]
    return `VM #${n0?.pve_vmid || '-'} · ${firstRunningTarget.value.code} (运行中)`
  }
  return 'VM #101 / #103 / #105 等漏洞靶机'
})

const targetIpText = computed(() => {
  const rtIp = firstRunningTarget.value?.runtime_json?.nodes?.[0]?.primary_ip
  if (rtIp) return `${rtIp} (已在线)`
  return '靶机启动后填入 WAF 上游站点'
})
</script>

<style scoped>
.waf-topo-wrap {
  background:
    radial-gradient(circle at 48% 45%, rgba(16, 185, 129, 0.08), transparent 70%),
    linear-gradient(rgba(56, 189, 248, 0.03) 1px, transparent 1px),
    linear-gradient(90deg, rgba(56, 189, 248, 0.03) 1px, transparent 1px),
    #070c18;
  background-size: 100% 100%, 24px 24px, 24px 24px;
  border: 1px solid rgba(16, 185, 129, 0.28);
  border-radius: 13px;
  padding: 13px 16px 10px;
}

.topo-topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 8px;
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
  font-size: 13px;
  font-weight: 700;
  color: #f1f5f9;
}

.topo-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 11px;
  color: #94a3b8;
}
.leg-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.dot-sample {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}
.dot-sample.block {
  background: #fb7185;
  box-shadow: 0 0 6px #fb7185;
}
.dot-sample.clean {
  background: #34d399;
  box-shadow: 0 0 6px #34d399;
}
.line-sample {
  display: inline-block;
  width: 18px;
  height: 0;
}
.line-sample.soc {
  border-top: 2px dashed #38bdf8;
}
.line-sample.mgmt {
  border-top: 2px dashed #64748b;
}

.topo-svg {
  width: 100%;
  height: auto;
  display: block;
}

.track-attack {
  fill: none;
  stroke: rgba(251, 113, 133, 0.18);
  stroke-width: 3;
}
.track-clean {
  fill: none;
  stroke: rgba(52, 211, 153, 0.18);
  stroke-width: 3;
}

.flow-line {
  fill: none;
  stroke-width: 2.3;
  stroke-dasharray: 8 7;
}
.flow-line.fast {
  animation: wafDash 1.2s linear infinite;
}
.flow-line.attack {
  stroke: #fb7185;
}
.flow-line.clean {
  stroke: #22d3ee;
}
.flow-line.clean-pass {
  stroke: #10b981;
}
.flow-line.soc {
  stroke: #38bdf8;
  stroke-width: 2;
  stroke-dasharray: 5 5;
}
.flow-line.mgmt {
  stroke: #64748b;
  stroke-width: 1.5;
  stroke-dasharray: 4 5;
  animation-duration: 2.6s;
}

@keyframes wafDash {
  from {
    stroke-dashoffset: 30;
  }
  to {
    stroke-dashoffset: 0;
  }
}

.node-rect {
  fill: rgba(15, 23, 42, 0.94);
  stroke: rgba(148, 163, 184, 0.28);
  stroke-width: 1.5;
}
.node-rect.client {
  stroke: rgba(34, 211, 238, 0.42);
}
.node-rect.waf-core {
  fill: rgba(11, 29, 31, 0.96);
  stroke: rgba(16, 185, 129, 0.58);
  stroke-width: 2;
}
.node-rect.waf-core.running {
  stroke: #10b981;
  filter: drop-shadow(0 0 10px rgba(16, 185, 129, 0.2));
}
.node-rect.upstream {
  fill: rgba(17, 27, 48, 0.96);
  stroke: rgba(56, 189, 248, 0.45);
}
.node-rect.upstream.running {
  stroke: #38bdf8;
  stroke-width: 2;
}
.node-rect.mgmt-box {
  fill: rgba(9, 13, 24, 0.88);
  stroke: rgba(100, 116, 139, 0.34);
}
.node-rect.soc-box {
  fill: rgba(12, 24, 44, 0.94);
  stroke: rgba(56, 189, 248, 0.42);
}
.node-rect.soc-box.running {
  stroke: #22d3ee;
}

.n-title {
  fill: #f8fafc;
  font-size: 13.5px;
  font-weight: 700;
}
.n-title-sm {
  fill: #f1f5f9;
  font-size: 12px;
  font-weight: 700;
}
.n-sub {
  fill: #94a3b8;
  font-size: 11px;
}
.n-mono {
  font-family: Consolas, monospace;
  font-size: 11.5px;
  font-weight: 700;
}
.n-mono.cyan { fill: #22d3ee; }
.n-mono.emerald { fill: #34d399; }
.n-mono.sky { fill: #38bdf8; }
.n-mono.muted { fill: #94a3b8; font-size: 10.5px; font-weight: 600; }

.n-ports {
  fill: #cbd5e1;
  font-size: 11px;
}
.nic-mini {
  font-size: 10.5px;
  font-weight: 700;
}
.nic-mini.emerald { fill: #34d399; }
.nic-mini.sky { fill: #7dd3fc; }
.nic-ip {
  fill: #f1f5f9;
  font-family: Consolas, monospace;
  font-size: 11px;
}
.tag-mini {
  font-size: 10px;
  font-weight: 700;
}
.tag-mini.rose { fill: #fda4af; }
.tag-mini.emerald { fill: #6ee7b7; }
</style>
