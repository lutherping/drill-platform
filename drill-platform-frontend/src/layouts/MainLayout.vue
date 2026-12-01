<template>
  <div class="shell-root">
    <!-- 顶部原创暗黑科技导航栏 -->
    <header class="topbar">
      <div class="topbar-left">
        <div class="brand" @click="router.push('/scenarios')">
          <img src="/logo.png" alt="ZR Logo" class="brand-logo" />
          <div>
            <div class="brand-name">便携式实战演练靶场</div>
            <div class="brand-sub">ON-SITE VULN & DRILL RANGE</div>
          </div>
        </div>

        <nav class="nav-links">
          <div
            class="nav-item"
            :class="{ active: route.path.startsWith('/scenarios') }"
            @click="router.push('/scenarios')"
          >
            <el-icon><Menu /></el-icon>
            <span>演练场景库</span>
          </div>

          <div
            class="nav-item"
            :class="{ active: route.path === '/running' }"
            @click="router.push('/running')"
          >
            <el-icon><VideoPlay /></el-icon>
            <span>运行中环境</span>
            <span v-if="runningCount > 0" class="count-pill">{{ runningCount }}</span>
          </div>

          <div
            class="nav-item"
            :class="{ active: route.path === '/waf' }"
            @click="router.push('/waf')"
          >
            <el-icon><Umbrella /></el-icon>
            <span>WAF 防护设备</span>
            <span class="waf-dot" :class="{ on: wafRunning }"></span>
          </div>

          <div
            class="nav-item"
            :class="{ active: route.path === '/infrastructure' }"
            @click="router.push('/infrastructure')"
          >
            <el-icon><Cpu /></el-icon>
            <span>虚拟机与网络底座</span>
          </div>
        </nav>
      </div>

      <div class="topbar-right">
        <a
          :href="pveConsoleDynamicUrl"
          target="_blank"
          rel="noopener noreferrer"
          class="host-pill clickable-pill"
          title="点击通过当前网络动态代理进入 PVE 管理后台 (3.3.3.1:8006)，无需插管理口"
        >
          <span class="status-dot running"></span>
          <span>PVE 控制台 ↗</span>
        </a>

        <el-dropdown trigger="click" @command="handleCmd">
          <div class="user-chip" title="点击修改账户密码或执行系统操作">
            <el-icon><UserFilled /></el-icon>
            <span>{{ auth.user?.username || 'admin' }}</span>
            <span class="acct-hint">账户设置</span>
            <el-icon><ArrowDown /></el-icon>
          </div>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="account">🔑 修改账户与密码</el-dropdown-item>
              <el-dropdown-item command="download-ca">🔒 下载平台 HTTPS 根证书</el-dropdown-item>
              <el-dropdown-item command="shutdown">⏻ 一键安全关机</el-dropdown-item>
              <el-dropdown-item divided command="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </header>

    <!-- 主内容滚动区 -->
    <main class="main-viewport">
      <div class="viewport-inner">
        <router-view @refresh-badges="fetchBadges" />
      </div>
    </main>

    <!-- 账户与密码管理弹窗 -->
    <AccountSettingsDialog v-model="acctDialogVisible" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import AccountSettingsDialog from '@/components/AccountSettingsDialog.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const runningCount = ref(0)
const wafRunning = ref(false)
const acctDialogVisible = ref(false)
const pveConsoleDynamicUrl = computed(() => `https://${window.location.hostname}:8006`)
let timer: number | null = null

async function fetchBadges() {
  if (document.hidden) return
  try {
    const { data } = await http.get('/range/badges')
    runningCount.value = Number(data?.running_count || 0)
    wafRunning.value = Boolean(data?.waf_running)
  } catch {
    // ignore
  }
}

async function handleCmd(cmd: string) {
  if (cmd === 'account') {
    acctDialogVisible.value = true
    return
  }
  if (cmd === 'download-ca') {
    const a = document.createElement('a')
    a.href = '/zrxx-ca.crt'
    a.download = 'zrxx-ca.crt'
    a.click()
    return
  }
  if (cmd === 'logout') {
    auth.logout()
    router.push('/login')
  } else if (cmd === 'shutdown') {
    await ElMessageBox.confirm(
      '确认向 PVE 演练一体机下发安全关机指令吗？请等待主机电源指示灯熄灭后再拔除电源。',
      '安全关机确认',
      { type: 'warning' }
    )
    const { data } = await http.post('/sync/safe-shutdown')
    ElMessage.success(data.message)
  }
}

onMounted(() => {
  fetchBadges()
  timer = window.setInterval(fetchBadges, 15000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
.shell-root {
  width: 100vw;
  height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: #070b14;
  background-image:
    radial-gradient(ellipse 65% 45% at 18% -8%, rgba(6, 182, 212, 0.16), transparent 65%),
    radial-gradient(ellipse 55% 40% at 85% -5%, rgba(99, 102, 241, 0.13), transparent 65%),
    linear-gradient(rgba(56, 189, 248, 0.025) 1px, transparent 1px),
    linear-gradient(90deg, rgba(56, 189, 248, 0.025) 1px, transparent 1px);
  background-size: 100% 100%, 100% 100%, 36px 36px, 36px 36px;
}

.topbar {
  height: 62px;
  padding: 0 28px;
  background: #0e1525;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-shrink: 0;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 36px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 11px;
  cursor: pointer;
}
.brand-logo {
  width: 38px;
  height: 38px;
  object-fit: contain;
  filter: drop-shadow(0 0 8px rgba(239, 68, 68, 0.35));
}
.brand-name {
  font-size: 16px;
  font-weight: 800;
  color: #f8fafc;
  letter-spacing: 0.4px;
}
.brand-sub {
  font-size: 10px;
  color: #22d3ee;
  letter-spacing: 1.1px;
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 8px;
}
.nav-item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 38px;
  padding: 0 16px;
  border-radius: 9px;
  font-size: 14px;
  font-weight: 600;
  color: #94a3b8;
  cursor: pointer;
  transition: all 0.2s;
}
.nav-item:hover {
  color: #e2e8f0;
  background: rgba(255, 255, 255, 0.04);
}
.nav-item.active {
  color: #22d3ee;
  background: rgba(6, 182, 212, 0.13);
  box-shadow: inset 0 0 0 1px rgba(34, 211, 238, 0.32);
}

.count-pill {
  background: #10b981;
  color: #041b11;
  font-size: 11px;
  font-weight: 800;
  padding: 0 7px;
  border-radius: 100px;
  line-height: 18px;
}
.waf-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #475569;
}
.waf-dot.on {
  background: #10b981;
  box-shadow: 0 0 8px #10b981;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 14px;
}
.host-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 12px;
  border-radius: 100px;
  background: rgba(16, 185, 129, 0.08);
  border: 1px solid rgba(16, 185, 129, 0.25);
  font-size: 12px;
  color: #a7f3d0;
  text-decoration: none;
  transition: all 0.2s;
}
.clickable-pill:hover {
  background: rgba(16, 185, 129, 0.2);
  border-color: rgba(52, 211, 153, 0.55);
  color: #ecfdf5;
  transform: translateY(-1px);
}
.user-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(148, 163, 184, 0.16);
  color: #e2e8f0;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}
.user-chip:hover {
  border-color: rgba(34, 211, 238, 0.45);
  background: rgba(6, 182, 212, 0.1);
}
.acct-hint {
  font-size: 11px;
  color: #22d3ee;
  background: rgba(6, 182, 212, 0.14);
  padding: 1px 6px;
  border-radius: 4px;
}

.main-viewport {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px 40px;
}
.viewport-inner {
  max-width: 1440px;
  margin: 0 auto;
}
</style>
