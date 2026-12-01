<template>
  <el-dialog
    :model-value="modelValue"
    :title="editData?.id ? `编辑具体演练场景 — ${editData.title}` : `添加新场景快照 — ${getCategoryMeta(form.category).label}`"
    width="920px"
    top="3vh"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <!-- 顶部类别差异化配置提示条 -->
    <div class="cat-hint-banner" :style="{ borderColor: getCategoryMeta(form.category).border }">
      <div class="hint-left">
        <span class="hint-pill" :style="{ color: getCategoryMeta(form.category).color, background: getCategoryMeta(form.category).bg }">
          {{ getCategoryMeta(form.category).label }}
        </span>
        <span class="hint-text">{{ getCategoryMeta(form.category).deliveryHint }}</span>
      </div>
    </div>

    <el-form label-position="top" class="editor-form">
      <div class="grid-3">
        <el-form-item label="归属场景类别" required>
          <el-select v-model="form.category" style="width: 100%" @change="onCategorySwitch">
            <el-option label="Web漏洞攻击场景 (vulfocus)" value="vulfocus" />
            <el-option label="病毒与恶意软件场景 (一机多快照)" value="virus_malware" />
            <el-option label="数据泄露场景 (Data-Breach)" value="data_breach" />
            <el-option label="网页篡改场景 (展示页+SSH处置)" value="web_deface" />
            <el-option label="邮件钓鱼场景 (Phishing)" value="phishing" />
            <el-option label="综合攻击场景 (多靶机配合·仅主机横向)" value="combo_lateral" />
          </el-select>
        </el-form-item>

        <el-form-item label="子场景唯一编码" required>
          <el-input v-model="form.code" placeholder="如 MAL-RANSOM-05" />
        </el-form-item>

        <el-form-item label="技术特征标签 (逗号分隔)">
          <el-input v-model="tagsInput" placeholder="如 第5快照·敲诈木马, RDP展示" />
        </el-form-item>
      </div>

      <el-form-item label="具体场景名称" required>
        <el-input v-model="form.title" placeholder="例如：永恒之蓝蠕虫扩散演练 / 财务系统勒索加密演练" />
      </el-form-item>

      <!-- 场景专属插图 -->
      <el-form-item label="场景封面插图（可点选主题或上传自定义图片）">
        <div class="cover-editor-row">
          <img :src="form.cover_url || getCategoryMeta(form.category).defaultCover" class="cover-thumb" alt="cover" />
          <div class="cover-editor-controls">
            <div class="preset-thumbs">
              <div
                v-for="c in PRESET_COVERS"
                :key="c.url"
                class="mini-thumb"
                :class="{ active: (form.cover_url || getCategoryMeta(form.category).defaultCover) === c.url }"
                :title="c.label"
                @click="form.cover_url = c.url"
              >
                <img :src="c.url" :alt="c.label" />
              </div>
            </div>
            <div class="cover-upload-line">
              <label class="mini-btn" style="display: inline-flex; align-items: center; gap: 5px; height: 29px">
                <input type="file" accept="image/*" hidden @change="onUploadCover" />
                <span>+ 上传本地插图</span>
              </label>
              <span class="sub-tip">保存后还可在详情页继续上传【配套资料、演练脚本、演练方案、工具包】</span>
            </div>
          </div>
        </div>
      </el-form-item>

      <el-form-item label="场景一句话摘要">
        <el-input v-model="form.summary" placeholder="简述该场景快照绑定靶机与核心交付点" />
      </el-form-item>

      <div class="grid-2">
        <el-form-item label="场景介绍（专门介绍本场景模拟的攻击背景与演练内容）">
          <el-input
            v-model="form.scenario_intro"
            type="textarea"
            :rows="3"
            placeholder="详细介绍本场景模拟的真实业务背景、受攻击后的现象表现及应急演练考察目标..."
          />
        </el-form-item>
        <el-form-item label="现场展示与应急处置操作步骤">
          <el-input
            v-model="form.attack_guide"
            type="textarea"
            :rows="3"
            placeholder="说明启动该快照后的展示方式及远程登录排查要点..."
          />
        </el-form-item>
      </div>

      <!-- ==================================================================
           模式 A：单靶机快照场景（Web漏洞 / 病毒木马 / 数据泄露 / 网页篡改 / 邮件钓鱼）
           按不同类别动态渲染专属配置项！
           ================================================================== -->
      <template v-if="form.category !== 'combo_lateral'">
        <div class="section-head">
          <div>
            <div class="section-title">承载靶机与场景快照绑定（一机多快照核心配置）</div>
            <div class="section-sub">选择该类别对应的 PVE 靶机，并指定启动本场景时要切换加载的快照名称</div>
          </div>
          <button
            v-if="singleNode.pve_vmid && singleNode.snapshot_name"
            type="button"
            class="btn-cyber emerald"
            style="height: 30px; font-size: 12px"
            :disabled="capturing"
            @click="captureSnapshotNow(singleNode)"
          >
            {{ capturing ? '正在拍摄快照...' : `📸 将 VM#${singleNode.pve_vmid} 当前状态保存为快照「${singleNode.snapshot_name}」` }}
          </button>
        </div>

        <div class="node-box">
          <div class="grid-3">
            <el-form-item label="选择 PVE 承载靶机 (VMID)" required>
              <el-select
                v-model="singleNode.pve_vmid"
                filterable
                allow-create
                default-first-option
                style="width: 100%"
                @change="fetchSnapshotsForVm(singleNode.pve_vmid)"
              >
                <el-option
                  v-for="vm in pveResources"
                  :key="vm.vmid"
                  :label="`#${vm.vmid} ${vm.name} (${vm.status})`"
                  :value="Number(vm.vmid)"
                />
              </el-select>
            </el-form-item>

            <el-form-item label="对应 PVE 场景快照名 (可下拉选已有或输入新名)" required>
              <el-select
                v-model="singleNode.snapshot_name"
                filterable
                allow-create
                default-first-option
                placeholder="如 snap_ransomware / snap_miner"
                style="width: 100%"
              >
                <el-option
                  v-for="sp in vmSnapshots"
                  :key="sp.name"
                  :label="`${sp.name}${sp.description ? ' — ' + sp.description : ''}`"
                  :value="sp.name"
                />
              </el-select>
            </el-form-item>

            <el-form-item v-if="form.category === 'web_deface'" label="靶机内展示网页目录">
              <el-input v-model="singleNode.deface_target_dir" placeholder="/var/www/html" />
            </el-form-item>
            <el-form-item v-else label="靶机显示备注名">
              <el-input v-model="singleNode.node_name" placeholder="如 病毒演练靶机" />
            </el-form-item>
          </div>

          <!-- 按类别差异化展示所需的连接参数 -->
          <div class="sub-bar">
            <span v-if="form.category === 'virus_malware'">
              🖥️ 病毒场景展示连接设置（Windows RDP 远程桌面展示与应急处置）：
            </span>
            <span v-else-if="form.category === 'web_deface'">
              🌐 网页篡改场景连接设置（同时输出【篡改页面 Web 展示地址】+【应急处置 SSH 登录地址】）：
            </span>
            <span v-else>
              🔗 启动后向现场人员输出的访问与处置连接方式：
            </span>
            <button type="button" class="mini-btn" @click="addAccess(singleNode)">+ 增加连接方式</button>
          </div>

          <div v-for="(acc, aIdx) in singleNode.access_methods" :key="aIdx" class="inline-row">
            <el-select v-model="acc.type" style="width: 120px" @change="onAccessTypeChange(acc)">
              <el-option label="Web 展示/入口" value="web" />
              <el-option label="Windows RDP" value="rdp" />
              <el-option label="Linux SSH" value="ssh" />
            </el-select>
            <el-input v-model="acc.label" placeholder="用途说明" style="width: 190px" />
            <el-input-number v-model="acc.port" :min="1" :max="65535" style="width: 120px" />
            <template v-if="acc.type === 'web'">
              <el-select v-model="acc.proto" style="width: 95px">
                <el-option label="http" value="http" />
                <el-option label="https" value="https" />
              </el-select>
              <el-input v-model="acc.path" placeholder="/访问路径" style="flex: 1" />
            </template>
            <template v-else>
              <el-input v-model="acc.username" placeholder="登录账号 (Administrator/root)" style="width: 165px" />
              <el-input v-model="acc.password" placeholder="登录密码" style="flex: 1" />
            </template>
            <button
              v-if="singleNode.access_methods.length > 1"
              type="button"
              class="mini-btn del"
              @click="singleNode.access_methods.splice(aIdx, 1)"
            >
              ×
            </button>
          </div>
        </div>
      </template>

      <!-- ==================================================================
           模式 B：综合攻击场景（多靶机配合：双网卡边界机 + vmbr10 仅主机内网靶机）
           ================================================================== -->
      <template v-else>
        <div class="section-head">
          <div>
            <div class="section-title">多靶机协同编组与仅主机内网 (`vmbr10`) 拓扑</div>
            <div class="section-sub">
              第 1 台边界系统分配双网卡（对外接客户演练口，对内接 `vmbr10` 仅主机虚拟网卡）；内网主机仅挂 `vmbr10` 内部通信
            </div>
          </div>
          <button type="button" class="btn-cyber" @click="addComboNode">+ 添加协同靶机</button>
        </div>

        <div v-for="(node, nIdx) in form.nodes_config" :key="nIdx" class="node-box">
          <div class="node-box-header">
            <span class="node-index">协同靶机 #{{ nIdx + 1 }} — {{ node.node_name }}</span>
            <button
              v-if="form.nodes_config.length > 1"
              type="button"
              class="mini-btn del"
              @click="form.nodes_config.splice(nIdx, 1)"
            >
              移除节点
            </button>
          </div>

          <div class="grid-3">
            <el-form-item label="角色名称">
              <el-input v-model="node.node_name" />
            </el-form-item>
            <el-form-item label="关联 PVE 靶机 VMID">
              <el-select v-model="node.pve_vmid" filterable allow-create style="width: 100%">
                <el-option
                  v-for="vm in pveResources"
                  :key="vm.vmid"
                  :label="`#${vm.vmid} ${vm.name}`"
                  :value="Number(vm.vmid)"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="该靶机对应快照名">
              <el-input v-model="node.snapshot_name" placeholder="如 snap_pivot / snap_internal" />
            </el-form-item>
          </div>

          <div class="sub-bar">
            <span>网卡分配（对外演练口 / `vmbr10` 仅主机内部通信虚拟网卡）</span>
            <button type="button" class="mini-btn" @click="addNic(node)">+ 添加网卡</button>
          </div>
          <div v-for="(nic, nicIdx) in node.nics" :key="nicIdx" class="inline-row">
            <el-input v-model="nic.iface" placeholder="net2" style="width: 85px" />
            <el-input v-model="nic.label" placeholder="说明" style="width: 165px" />
            <el-select v-model="nic.role" style="width: 195px">
              <el-option label="对外演练网卡 (口2静态/口3动态)" value="customer_ext" />
              <el-option label="仅主机内网网卡 (Host-Only)" value="internal_only" />
            </el-select>
            <el-select v-model="nic.bridge" style="width: 185px">
              <el-option label="vmbr2 (口3·演练动态)" value="vmbr2" />
              <el-option label="vmbr1 (口2·演练静态)" value="vmbr1" />
              <el-option label="vmbr10 (仅主机内网口)" value="vmbr10" />
            </el-select>
            <el-input
              v-if="nic.role === 'internal_only'"
              v-model="nic.ip"
              placeholder="内网IP 如 172.16.10.10/24"
              style="flex: 1"
            />
            <span v-else class="sub-tip" style="flex: 1">启动时自动按动态/静态口分配</span>
            <button v-if="node.nics.length > 1" type="button" class="mini-btn del" @click="node.nics.splice(nicIdx, 1)">×</button>
          </div>

          <div class="sub-bar" style="margin-top: 8px">
            <span>输出的连接地址</span>
            <button type="button" class="mini-btn" @click="addAccess(node)">+ 添加连接方式</button>
          </div>
          <div v-for="(acc, aIdx) in node.access_methods" :key="aIdx" class="inline-row">
            <el-select v-model="acc.type" style="width: 115px" @change="onAccessTypeChange(acc)">
              <el-option label="Web" value="web" />
              <el-option label="RDP" value="rdp" />
              <el-option label="SSH" value="ssh" />
            </el-select>
            <el-input v-model="acc.label" style="width: 165px" />
            <el-input-number v-model="acc.port" :min="1" :max="65535" style="width: 115px" />
            <template v-if="acc.type === 'web'">
              <el-select v-model="acc.proto" style="width: 90px">
                <el-option label="http" value="http" />
                <el-option label="https" value="https" />
              </el-select>
              <el-input v-model="acc.path" style="flex: 1" />
            </template>
            <template v-else>
              <el-input v-model="acc.username" placeholder="账号" style="width: 145px" />
              <el-input v-model="acc.password" placeholder="密码" style="flex: 1" />
            </template>
            <button type="button" class="mini-btn del" @click="node.access_methods.splice(aIdx, 1)">×</button>
          </div>
        </div>
      </template>
    </el-form>

    <template #footer>
      <div class="dlg-footer">
        <span class="sub-tip">提示：保存后即可在场景工作台上传该场景的【配套资料、演练脚本、演练方案、工具包】。</span>
        <div style="display: flex; gap: 10px">
          <button type="button" class="btn-cyber ghost" @click="emit('update:modelValue', false)">取消</button>
          <button type="button" class="btn-cyber primary" :disabled="saving" @click="submitForm">
            {{ saving ? '正在保存...' : '保存演练场景快照' }}
          </button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { PRESET_COVERS, getCategoryMeta } from '@/utils/rangeHelpers'

const props = defineProps<{
  modelValue: boolean
  editData?: any | null
  presetCategory?: string
  defaultVmid?: number | null
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'saved', data: any): void
}>()

const saving = ref(false)
const capturing = ref(false)
const tagsInput = ref('')
const pveResources = ref<any[]>([])
const vmSnapshots = ref<any[]>([])

const form = reactive({
  code: '',
  title: '',
  category: 'vulfocus',
  cover_url: '/covers/web_vuln.jpg',
  summary: '',
  scenario_intro: '',
  attack_guide: '',
  nodes_config: [] as any[]
})

const singleNode = computed(() => {
  if (!form.nodes_config.length) {
    form.nodes_config.push(buildCategoryDefaultNodes(form.category, props.defaultVmid)[0])
  }
  return form.nodes_config[0]
})

const CATEGORY_VM_DEFAULTS: Record<string, number> = {
  vulfocus: 101,
  virus_malware: 104,
  data_breach: 105,
  web_deface: 103,
  phishing: 106,
  combo_lateral: 101
}

function buildCategoryDefaultNodes(cat: string, customVmid?: number | null): any[] {
  const vmid = customVmid || CATEGORY_VM_DEFAULTS[cat] || 101
  if (cat === 'virus_malware') {
    return [
      {
        node_key: 'virus-win',
        node_name: '病毒与恶意软件靶机',
        engine: 'pve_qemu',
        pve_vmid: vmid,
        snapshot_name: 'snap_new_virus',
        deface_target_dir: '/var/www/html',
        nics: [{ iface: 'net0', role: 'customer_ext', bridge: 'vmbr2', ip: '', label: '演练网口' }],
        access_methods: [
          { type: 'rdp', port: 3389, username: 'Administrator', password: 'drill@123', proto: 'http', path: '/', label: 'Windows RDP 远程桌面展示与处置' }
        ]
      }
    ]
  }
  if (cat === 'web_deface') {
    return [
      {
        node_key: 'deface-vm',
        node_name: '网页篡改演练服务器',
        engine: 'pve_qemu',
        pve_vmid: vmid,
        snapshot_name: 'snap_deface',
        deface_target_dir: '/var/www/html',
        nics: [{ iface: 'net2', role: 'customer_ext', bridge: 'vmbr2', ip: '', label: '演练网口' }],
        access_methods: [
          { type: 'web', proto: 'http', port: 80, path: '/', username: '', password: '', label: '门户网站展示地址' },
          { type: 'ssh', port: 22, username: 'root', password: 'drill@123', proto: 'http', path: '/', label: '服务器 SSH 应急处置登录' }
        ]
      }
    ]
  }
  if (cat === 'combo_lateral') {
    return [
      {
        node_key: 'edge-pivot',
        node_name: '第1台：边界双网卡跳板机',
        engine: 'pve_qemu',
        pve_vmid: 101,
        snapshot_name: 'snap_pivot',
        nics: [
          { iface: 'net2', role: 'customer_ext', bridge: 'vmbr2', ip: '', label: '对外演练网卡' },
          { iface: 'net3', role: 'internal_only', bridge: 'vmbr10', ip: '172.16.10.10/24', label: '对内仅主机网卡(vmbr10)' }
        ],
        access_methods: [
          { type: 'web', proto: 'http', port: 80, path: '/', username: '', password: '', label: '边界 Web 入口' },
          { type: 'ssh', port: 22, username: 'root', password: 'drill@123', proto: 'http', path: '/', label: '边界机 SSH 登录' }
        ]
      },
      {
        node_key: 'internal-target',
        node_name: '第2台：内网单网卡目标机',
        engine: 'pve_qemu',
        pve_vmid: 203,
        snapshot_name: 'snap_internal',
        fallback_ip: '172.16.10.20',
        nics: [{ iface: 'net0', role: 'internal_only', bridge: 'vmbr10', ip: '172.16.10.20/24', label: '仅主机内网单网卡(vmbr10)' }],
        access_methods: [
          { type: 'rdp', port: 3389, username: 'Administrator', password: 'drill@123', proto: 'http', path: '/', label: '内网主机 RDP 桌面' }
        ]
      }
    ]
  }
  if (cat === 'data_breach') {
    return [
      {
        node_key: 'data-vm',
        node_name: '数据泄露演练靶机',
        engine: 'pve_qemu',
        pve_vmid: vmid,
        snapshot_name: 'snap_data',
        deface_target_dir: '/var/www/html',
        nics: [{ iface: 'net2', role: 'customer_ext', bridge: 'vmbr2', ip: '', label: '演练网口' }],
        access_methods: [
          { type: 'web', proto: 'http', port: 80, path: '/', username: '', password: '', label: '业务系统地址' },
          { type: 'rdp', port: 3389, username: 'Administrator', password: 'drill@123', proto: 'http', path: '/', label: 'RDP 溯源取证桌面' }
        ]
      }
    ]
  }
  return [
    {
      node_key: 'target-vm',
      node_name: cat === 'phishing' ? '邮件钓鱼演练靶机' : 'Web漏洞演练靶机',
      engine: 'pve_qemu',
      pve_vmid: vmid,
      snapshot_name: cat === 'phishing' ? 'snap_phishing' : 'snap_vuln',
      deface_target_dir: '/var/www/html',
      nics: [{ iface: 'net2', role: 'customer_ext', bridge: 'vmbr2', ip: '', label: '演练网口' }],
      access_methods: [
        { type: 'web', proto: 'http', port: cat === 'phishing' ? 3333 : 80, path: '/', username: '', password: '', label: '靶标 Web 访问地址' },
        { type: 'ssh', port: 22, username: 'root', password: 'drill@123', proto: 'http', path: '/', label: '靶机 SSH 远程处置' }
      ]
    }
  ]
}

async function loadInventory() {
  try {
    const { data } = await http.get('/range/inventory')
    const vms = data?.pve?.vms || []
    pveResources.value = vms.filter((x: any) => Number(x.vmid) !== 100)
  } catch {
    // ignore
  }
}

async function fetchSnapshotsForVm(vmid?: number) {
  if (!vmid) return
  try {
    const { data } = await http.get(`/range/pve-snapshots/${vmid}`)
    vmSnapshots.value = data?.snapshots || []
  } catch {
    vmSnapshots.value = []
  }
}

async function captureSnapshotNow(node: any) {
  if (!node.pve_vmid || !node.snapshot_name) return
  capturing.value = true
  try {
    const { data } = await http.post('/range/pve-snapshots/capture', {
      vmid: Number(node.pve_vmid),
      snapshot_name: node.snapshot_name,
      description: form.title || node.snapshot_name
    })
    vmSnapshots.value = data.snapshots || []
    ElMessage.success(`已将 VM #${node.pve_vmid} 当前状态保存为快照「${node.snapshot_name}」`)
  } finally {
    capturing.value = false
  }
}

function onCategorySwitch(newCat: string) {
  form.cover_url = getCategoryMeta(newCat).defaultCover
  form.nodes_config = buildCategoryDefaultNodes(newCat, null)
  if (form.nodes_config[0]?.pve_vmid) {
    fetchSnapshotsForVm(form.nodes_config[0].pve_vmid)
  }
}

async function onUploadCover(ev: Event) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try {
    const fd = new FormData()
    fd.append('file', file)
    const { data } = await http.post('/range/covers/upload', fd)
    form.cover_url = data.cover_url
    ElMessage.success('自定义插图上传成功')
  } finally {
    input.value = ''
  }
}

function addComboNode() {
  const idx = form.nodes_config.length + 1
  form.nodes_config.push({
    node_key: `internal-${idx}`,
    node_name: `第${idx}台：内网协同靶机`,
    engine: 'pve_qemu',
    pve_vmid: 204,
    snapshot_name: 'init',
    fallback_ip: `172.16.10.${10 + idx * 10}`,
    nics: [{ iface: 'net0', role: 'internal_only', bridge: 'vmbr10', ip: `172.16.10.${10 + idx * 10}/24`, label: '仅主机内网口(vmbr10)' }],
    access_methods: [{ type: 'rdp', port: 3389, username: 'Administrator', password: 'drill@123', proto: 'http', path: '/', label: '内网靶机远程桌面' }]
  })
}

function addNic(node: any) {
  const idx = node.nics.length
  node.nics.push({
    iface: `net${idx + 1}`,
    role: 'internal_only',
    bridge: 'vmbr10',
    ip: '172.16.10.10/24',
    label: '仅主机内网口(vmbr10)'
  })
}

function addAccess(node: any) {
  node.access_methods.push({
    type: 'ssh',
    proto: 'http',
    port: 22,
    path: '/',
    username: 'root',
    password: 'drill@123',
    label: 'SSH 应急处置连接'
  })
}

function onAccessTypeChange(acc: any) {
  if (acc.type === 'web') {
    acc.port = 80
    acc.proto = 'http'
    acc.path = '/'
    acc.label = 'Web 展示/访问地址'
  } else if (acc.type === 'rdp') {
    acc.port = 3389
    acc.username = acc.username || 'Administrator'
    acc.label = 'Windows RDP 远程桌面'
  } else {
    acc.port = 22
    acc.username = acc.username || 'root'
    acc.label = '服务器 SSH 应急处置'
  }
}

watch(
  () => props.modelValue,
  (val) => {
    if (!val) return
    loadInventory()
    if (props.editData?.id) {
      form.code = props.editData.code
      form.title = props.editData.title
      form.category = props.editData.category
      form.cover_url = props.editData.cover_url || getCategoryMeta(props.editData.category).defaultCover
      form.summary = props.editData.summary || ''
      form.scenario_intro = props.editData.scenario_intro || ''
      form.attack_guide = props.editData.attack_guide || ''
      tagsInput.value = (props.editData.tags || []).join(', ')
      form.nodes_config = JSON.parse(JSON.stringify(props.editData.nodes_config || []))
    } else {
      const cat = props.presetCategory || 'vulfocus'
      const rand = Math.floor(10 + Math.random() * 89)
      form.category = cat
      form.code = `${cat.slice(0, 4).toUpperCase()}-SNAP-${rand}`
      form.title = ''
      form.cover_url = getCategoryMeta(cat).defaultCover
      form.summary = ''
      form.scenario_intro = ''
      form.attack_guide = ''
      tagsInput.value = '快照秒切'
      form.nodes_config = buildCategoryDefaultNodes(cat, props.defaultVmid)
    }
    if (form.nodes_config[0]?.pve_vmid) {
      fetchSnapshotsForVm(form.nodes_config[0].pve_vmid)
    }
  }
)

async function submitForm() {
  if (!form.code.trim() || !form.title.trim()) {
    ElMessage.warning('请填写子场景编码与场景名称')
    return
  }
  saving.value = true
  try {
    const payload = {
      code: form.code.trim(),
      title: form.title.trim(),
      category: form.category,
      cover_url: form.cover_url || getCategoryMeta(form.category).defaultCover,
      summary: form.summary,
      scenario_intro: form.scenario_intro,
      attack_guide: form.attack_guide,
      tags: tagsInput.value
        .split(/[,，]/)
        .map((s) => s.trim())
        .filter(Boolean),
      nodes_config: form.nodes_config.map((n) => ({
        ...n,
        pve_vmid: n.pve_vmid ? Number(n.pve_vmid) : undefined
      }))
    }
    const resp = props.editData?.id
      ? await http.put(`/range/scenarios/${props.editData.id}`, payload)
      : await http.post('/range/scenarios', payload)
    ElMessage.success(props.editData?.id ? '场景配置已保存' : '已添加新场景快照')
    emit('saved', resp.data)
    emit('update:modelValue', false)
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.cat-hint-banner {
  padding: 10px 14px;
  border-radius: 10px;
  background: rgba(9, 14, 26, 0.78);
  border: 1px solid;
  margin-bottom: 16px;
}
.hint-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.hint-pill {
  font-size: 12px;
  font-weight: 700;
  padding: 2px 10px;
  border-radius: 6px;
}
.hint-text {
  font-size: 12px;
  color: #cbd5e1;
}

.editor-form {
  max-height: 67vh;
  overflow-y: auto;
  padding-right: 6px;
}
.grid-3 {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}
.grid-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.cover-editor-row {
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(8, 12, 22, 0.7);
  border: 1px solid rgba(148, 163, 184, 0.16);
}
.cover-thumb {
  width: 156px;
  height: 88px;
  object-fit: cover;
  border-radius: 8px;
  border: 1px solid rgba(34, 211, 238, 0.38);
  flex-shrink: 0;
}
.cover-editor-controls {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex: 1;
}
.preset-thumbs {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}
.mini-thumb {
  width: 68px;
  height: 38px;
  border-radius: 5px;
  overflow: hidden;
  border: 2px solid rgba(148, 163, 184, 0.2);
  cursor: pointer;
}
.mini-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.mini-thumb.active,
.mini-thumb:hover {
  border-color: #22d3ee;
}
.cover-upload-line {
  display: flex;
  align-items: center;
  gap: 10px;
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: 6px 0 10px;
  padding-top: 12px;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
}
.section-title {
  font-size: 14px;
  font-weight: 700;
  color: #f8fafc;
}
.section-sub {
  font-size: 12px;
  color: #7e8da4;
}

.node-box {
  background: rgba(8, 12, 22, 0.68);
  border: 1px solid rgba(56, 189, 248, 0.22);
  border-radius: 12px;
  padding: 15px;
  margin-bottom: 12px;
}
.node-box-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.node-index {
  font-size: 13px;
  font-weight: 700;
  color: #38bdf8;
}
.sub-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  font-weight: 600;
  color: #cbd5e1;
  margin-bottom: 8px;
}
.inline-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.sub-tip {
  font-size: 12px;
  color: #7e8da4;
}
.mini-btn {
  padding: 3px 10px;
  border-radius: 6px;
  font-size: 12px;
  background: rgba(6, 182, 212, 0.15);
  border: 1px solid rgba(34, 211, 238, 0.38);
  color: #22d3ee;
  cursor: pointer;
}
.mini-btn.del {
  background: rgba(244, 63, 94, 0.15);
  border-color: rgba(244, 63, 94, 0.35);
  color: #fb7185;
}
.dlg-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
