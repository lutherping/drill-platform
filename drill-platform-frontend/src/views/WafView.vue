<template>
  <div v-loading="loading" class="waf-page">
    <!-- 顶部说明横幅 -->
    <section class="waf-hero range-panel">
      <div class="waf-hero-inner">
        <div class="waf-hero-cover">
          <img src="/covers/custom_waf.jpg" alt="WAF Security Appliance" />
        </div>
        <div class="waf-hero-text">
          <div class="title-line">
            <h1 class="waf-title">内置 Web 应用防火墙 (WAF) 安全防护虚拟机</h1>
            <span class="waf-pill" :class="{ on: isRunning }">
              <span class="status-dot" :class="isRunning ? 'running' : 'stopped'"></span>
              <span>{{ isRunning ? 'WAF 虚拟机运行中' : '未启动' }}</span>
            </span>
          </div>
          <p class="waf-desc">
            有的客户单位现场没有部署安全防护设备。本模块将 PVE 中预装的【内置 WAF 防护虚拟机】纳入统一调度：到现场接入客户网络后一键开机，把演练靶机的 Web 服务通过 WAF 反向代理对外暴露，即可现场完整演示攻击检测、告警审计与实时阻断效果。
          </p>
        </div>
      </div>
    </section>

    <!-- 全宽动态可视化网络拓扑面板 -->
    <section class="range-panel topo-section">
      <WafTopologyGraph
        :vmid="form.pve_vmid"
        :bridge="form.bridge"
        :net-mode="form.net_mode"
        :static-ip="form.static_ip"
        :live-ip="wafData?.runtime_json?.ip"
        :mgmt-proto="form.mgmt_proto"
        :mgmt-port="form.mgmt_port"
        :is-running="isRunning"
        :running-scenarios="runningScenarios"
      />
    </section>

    <div class="waf-grid">
      <!-- 左栏：启停控制、实时控制台地址与反向代理接线示意 -->
      <div class="waf-left">
        <section class="range-panel status-panel">
          <h2 class="sec-title">设备运行状态与控制台入口</h2>

          <div class="console-card" :class="{ active: isRunning }">
            <div class="kv-grid">
              <div class="kv-item">
                <span class="k">绑定 PVE 虚拟机</span>
                <span class="v">{{ form.pve_vmid ? `VMID #${form.pve_vmid} (${form.engine})` : '待绑定 VMID' }}</span>
              </div>
              <div class="kv-item">
                <span class="k">二口·客户网地址 (vmbr1)</span>
                <span class="v mono">{{ wafData?.runtime_json?.customer_ip || '未接入客户网 / 待获取' }}</span>
              </div>
              <div class="kv-item">
                <span class="k">三口·攻击专口地址 (vmbr2)</span>
                <span class="v mono cyan">{{ wafData?.runtime_json?.attacker_ip || '10.10.30.x (启动后分配)' }}</span>
              </div>
              <div class="kv-item">
                <span class="k">四口·应急监测口地址 (vmbr3)</span>
                <span class="v mono">{{ wafData?.runtime_json?.responder_ip || '10.10.40.x (启动后分配)' }}</span>
              </div>
              <div class="kv-item">
                <span class="k">WAF 管理控制台地址</span>
                <span class="v mono cyan">{{ consoleUrl || `https://<WAF_IP>:${form.mgmt_port}` }}</span>
              </div>
              <div class="kv-item">
                <span class="k">管理员凭据</span>
                <span class="v mono">{{ form.admin_username || 'admin' }} / {{ form.admin_password || '见虚拟机初始化口令' }}</span>
              </div>
            </div>

            <div class="waf-actions">
              <button class="btn-cyber primary" :disabled="busy" @click="startWaf">
                <el-icon><VideoPlay /></el-icon>
                <span>{{ busy ? '正在处理...' : isRunning ? '重新启动 WAF 虚拟机' : '一键启动 WAF 虚拟机' }}</span>
              </button>

              <a
                v-if="consoleUrl"
                :href="consoleUrl"
                target="_blank"
                rel="noopener noreferrer"
                class="btn-cyber emerald"
              >
                打开 WAF 控制台 ↗
              </a>

              <button v-if="consoleUrl" class="btn-cyber ghost" @click="copyText(consoleUrl, '控制台地址已复制')">
                复制地址
              </button>

              <button v-if="isRunning" class="btn-cyber danger" :disabled="busy" @click="stopWaf">
                停止 WAF 虚拟机
              </button>
            </div>
          </div>

          <!-- 现场接入操作三步速查 -->
          <div class="flow-box">
            <div class="flow-title">现场串联 WAF 防护实操三步指引</div>
            <div class="flow-steps">
              <div class="flow-node">
                <div class="fn-tag">STEP 1 · 同网启动</div>
                <div class="fn-name">启动 WAF 与演练靶机</div>
                <div class="fn-sub">两者接入同一演练网口（如第3口 vmbr2），各自获取客户网同网段 IP</div>
              </div>
              <div class="flow-arrow">──▶</div>
              <div class="flow-node highlight">
                <div class="fn-tag">STEP 2 · 配置防护站点</div>
                <div class="fn-name">WAF 添加反向代理上游</div>
                <div class="fn-sub">登录上方 :9443 控制台，将演练靶机 IP:端口填为 WAF 防护站点上游</div>
              </div>
              <div class="flow-arrow">──▶</div>
              <div class="flow-node">
                <div class="fn-tag">STEP 3 · 攻防演示</div>
                <div class="fn-name">访问 WAF 代理端口测试</div>
                <div class="fn-sub">对 WAF 代理地址发起漏洞验证请求，投屏展示实时拦截页面与告警日志</div>
              </div>
            </div>
          </div>
        </section>
      </div>

      <!-- 右栏：绑定 PVE 虚拟机与客户网络参数设置 -->
      <div class="waf-right">
        <section class="range-panel">
          <h2 class="sec-title">WAF 虚拟机绑定与客户网参数配置</h2>
          <p class="sec-sub">选择您在 PVE (`3.3.3.1`) 上部署好的 WAF 防护虚拟机编号，并设置到客户现场后的取址模式</p>

          <el-form label-position="top" style="margin-top: 14px">
            <div class="form-2col">
              <el-form-item label="虚拟化类型">
                <el-select v-model="form.engine" style="width: 100%">
                  <el-option label="PVE 虚拟机 (QEMU - 推荐)" value="pve_qemu" />
                  <el-option label="PVE 容器 (LXC)" value="pve_lxc" />
                </el-select>
              </el-form-item>

              <el-form-item label="选择或输入 WAF PVE VMID">
                <el-select
                  v-model="form.pve_vmid"
                  filterable
                  allow-create
                  clearable
                  placeholder="选择 PVE 虚拟机或直接输入 VMID (如 102)"
                  style="width: 100%"
                >
                  <el-option
                    v-for="vm in pveCandidates"
                    :key="vm.vmid"
                    :label="`#${vm.vmid} ${vm.name} (${vm.status})`"
                    :value="Number(vm.vmid)"
                  />
                </el-select>
              </el-form-item>
            </div>

            <div class="form-2col">
              <el-form-item label="客户网络演练网口 (第2口)">
                <el-select v-model="form.bridge" style="width: 100%">
                  <el-option label="vmbr1 — 第2口 · 客户网络演练口 (同时自动启用三口攻击口与四口应急口)" value="vmbr1" />
                  <el-option label="vmbr2 — 第3口 · 仅攻击人员直连专口 (10.10.30.0/24)" value="vmbr2" />
                </el-select>
              </el-form-item>

              <el-form-item label="二口客户网地址模式">
                <el-select v-model="form.net_mode" style="width: 100%">
                  <el-option label="DHCP 自动获取客户网地址" value="dhcp" />
                  <el-option label="手动指定客户网静态 IP" value="static" />
                  <el-option label="独立演练模式 (不接二口客户网)" value="standalone" />
                </el-select>
              </el-form-item>
            </div>

            <div v-if="form.net_mode === 'static'" class="form-2col">
              <el-form-item label="WAF 静态 IP/掩码">
                <el-input v-model="form.static_ip" placeholder="如 192.168.1.250/24" />
              </el-form-item>
              <el-form-item label="客户网网关">
                <el-input v-model="form.gateway" placeholder="如 192.168.1.1" />
              </el-form-item>
            </div>

            <div class="form-3col">
              <el-form-item label="管理协议">
                <el-select v-model="form.mgmt_proto" style="width: 100%">
                  <el-option label="https" value="https" />
                  <el-option label="http" value="http" />
                </el-select>
              </el-form-item>
              <el-form-item label="控制台端口">
                <el-input-number v-model="form.mgmt_port" :min="1" :max="65535" style="width: 100%" />
              </el-form-item>
              <el-form-item label="设备名称">
                <el-input v-model="form.name" />
              </el-form-item>
            </div>

            <div class="form-2col">
              <el-form-item label="WAF 后台账号备注">
                <el-input v-model="form.admin_username" placeholder="admin" />
              </el-form-item>
              <el-form-item label="WAF 后台密码备注 (方便现场复制)">
                <el-input v-model="form.admin_password" placeholder="记录您的 WAF 登录密码" />
              </el-form-item>
            </div>

            <el-form-item label="现场使用备注">
              <el-input v-model="form.notes" type="textarea" :rows="2" />
            </el-form-item>

            <button type="button" class="btn-cyber primary" :disabled="saving" @click="saveConfig">
              {{ saving ? '正在保存...' : '保存 WAF 设备配置' }}
            </button>
          </el-form>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import WafTopologyGraph from '@/components/WafTopologyGraph.vue'
import { copyText } from '@/utils/rangeHelpers'

const emit = defineEmits<{ (e: 'refresh-badges'): void }>()

const loading = ref(false)
const saving = ref(false)
const busy = ref(false)
const wafData = ref<any | null>(null)
const pveCandidates = ref<any[]>([])
const runningScenarios = ref<any[]>([])

const form = reactive({
  name: '内置 Web 应用防火墙 (WAF) 虚拟机',
  engine: 'pve_qemu',
  pve_vmid: null as number | null,
  bridge: 'vmbr1',
  net_mode: 'dhcp',
  static_ip: '',
  gateway: '',
  mgmt_port: 9443,
  mgmt_proto: 'https',
  admin_username: 'admin',
  admin_password: '',
  notes: ''
})

const isRunning = computed(() => wafData.value?.runtime_json?.status === 'running')
const consoleUrl = computed(() => wafData.value?.runtime_json?.console_url || '')

async function fetchAll() {
  loading.value = true
  try {
    const [wafResp, invResp, runResp] = await Promise.all([
      http.get('/range/waf'),
      http.get('/range/inventory'),
      http.get('/range/scenarios', { params: { status_filter: 'running' } })
    ])
    wafData.value = wafResp.data
    runningScenarios.value = runResp.data || []
    Object.assign(form, {
      name: wafResp.data.name,
      engine: wafResp.data.engine,
      pve_vmid: wafResp.data.pve_vmid,
      bridge: wafResp.data.bridge,
      net_mode: wafResp.data.net_mode,
      static_ip: wafResp.data.static_ip || '',
      gateway: wafResp.data.gateway || '',
      mgmt_port: wafResp.data.mgmt_port || 9443,
      mgmt_proto: wafResp.data.mgmt_proto || 'https',
      admin_username: wafResp.data.admin_username || 'admin',
      admin_password: wafResp.data.admin_password || '',
      notes: wafResp.data.notes || ''
    })
    const vms = invResp.data?.pve?.vms || []
    const lxcs = invResp.data?.pve?.containers || []
    pveCandidates.value = [...vms, ...lxcs].filter((x: any) => Number(x.vmid) !== 100)
  } finally {
    loading.value = false
  }
}

async function saveConfig() {
  saving.value = true
  try {
    const { data } = await http.put('/range/waf', {
      ...form,
      pve_vmid: form.pve_vmid ? Number(form.pve_vmid) : null
    })
    wafData.value = data
    ElMessage.success('WAF 虚拟机配置已保存')
  } finally {
    saving.value = false
  }
}

async function startWaf() {
  if (!form.pve_vmid) {
    ElMessage.warning('请先在右侧选择或填写 WAF 虚拟机的 PVE VMID 并保存')
    return
  }
  busy.value = true
  try {
    await http.put('/range/waf', { ...form, pve_vmid: Number(form.pve_vmid) })
    const { data } = await http.post('/range/waf/start')
    wafData.value = data
    ElMessage.success('WAF 虚拟机已启动')
    emit('refresh-badges')
  } finally {
    busy.value = false
  }
}

async function stopWaf() {
  busy.value = true
  try {
    const { data } = await http.post('/range/waf/stop')
    wafData.value = data
    ElMessage.success('WAF 虚拟机已停止')
    emit('refresh-badges')
  } finally {
    busy.value = false
  }
}

onMounted(fetchAll)
</script>

<style scoped>
.waf-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.waf-hero {
  border-color: rgba(16, 185, 129, 0.3);
}
.waf-hero-inner {
  display: flex;
  align-items: center;
  gap: 20px;
}
.waf-hero-cover {
  width: 196px;
  height: 110px;
  border-radius: 11px;
  overflow: hidden;
  border: 1px solid rgba(16, 185, 129, 0.42);
  flex-shrink: 0;
}
.waf-hero-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.waf-hero-text {
  flex: 1;
  min-width: 0;
}
.topo-section {
  padding: 16px 18px;
  border-color: rgba(16, 185, 129, 0.28);
}
.title-line {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 6px;
}
.waf-title {
  font-size: 21px;
  font-weight: 800;
  color: #f8fafc;
}
.waf-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 12px;
  border-radius: 100px;
  font-size: 12px;
  background: rgba(255, 255, 255, 0.06);
  color: #94a3b8;
}
.waf-pill.on {
  background: rgba(16, 185, 129, 0.15);
  color: #34d399;
  border: 1px solid rgba(16, 185, 129, 0.35);
}
.waf-desc {
  font-size: 13px;
  color: #94a3b8;
  line-height: 1.6;
}

.waf-grid {
  display: grid;
  grid-template-columns: 1.05fr 1fr;
  gap: 20px;
  align-items: start;
}
.sec-title {
  font-size: 16px;
  font-weight: 700;
  color: #f8fafc;
}
.sec-sub {
  font-size: 12px;
  color: #7e8da4;
  margin-top: 3px;
}

.console-card {
  margin-top: 14px;
  background: rgba(9, 13, 22, 0.7);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 12px;
  padding: 18px;
}
.console-card.active {
  border-color: rgba(16, 185, 129, 0.4);
}
.kv-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  margin-bottom: 18px;
}
.kv-item {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.kv-item .k {
  font-size: 12px;
  color: #7e8da4;
}
.kv-item .v {
  font-size: 14px;
  font-weight: 600;
  color: #f1f5f9;
}
.kv-item .v.mono {
  font-family: Consolas, monospace;
}
.kv-item .v.cyan {
  color: #22d3ee;
}
.waf-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.flow-box {
  margin-top: 18px;
  background: rgba(9, 13, 22, 0.55);
  border: 1px solid rgba(148, 163, 184, 0.12);
  border-radius: 12px;
  padding: 16px;
}
.flow-title {
  font-size: 12px;
  font-weight: 700;
  color: #94a3b8;
  margin-bottom: 12px;
}
.flow-steps {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.flow-node {
  flex: 1;
  background: rgba(23, 31, 48, 0.85);
  border: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 10px;
  padding: 12px;
}
.flow-node.highlight {
  border-color: rgba(16, 185, 129, 0.45);
  background: rgba(16, 185, 129, 0.08);
}
.fn-tag {
  font-size: 10px;
  color: #22d3ee;
  font-weight: 700;
}
.fn-name {
  font-size: 13px;
  font-weight: 700;
  color: #f8fafc;
  margin: 3px 0;
}
.fn-sub {
  font-size: 11px;
  color: #94a3b8;
}
.flow-arrow {
  color: #38bdf8;
  font-weight: 700;
}

.form-2col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.form-3col {
  display: grid;
  grid-template-columns: 1fr 1fr 1.4fr;
  gap: 12px;
}

@media (max-width: 1100px) {
  .waf-grid {
    grid-template-columns: 1fr;
  }
}
</style>
