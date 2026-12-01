<template>
  <div class="login-wrap">
    <div class="grid-backdrop"></div>

    <div class="login-panel range-panel">
      <div class="brand-row">
        <div class="logo-hex">
          <img src="/logo.png" alt="ZR Logo" class="login-logo-img" />
        </div>
        <div>
          <div class="eyebrow">PORTABLE CYBER RANGE APPLIANCE</div>
          <h1>网络安全实战靶场与应急演练平台</h1>
          <p>现场插线即用 · 一机多快照秒切 · 内置 WAF 实战防护演示</p>
        </div>
      </div>

      <div class="login-form">
        <label>账号</label>
        <el-input v-model="username" size="large" placeholder="请输入账号" prefix-icon="User" />

        <label style="margin-top: 16px">密码</label>
        <el-input
          v-model="password"
          size="large"
          type="password"
          show-password
          placeholder="请输入密码"
          prefix-icon="Lock"
          @keyup.enter="handleLogin"
        />

        <button class="btn-cyber primary submit-btn" :disabled="loading" @click="handleLogin">
          {{ loading ? '正在进入靶场控制台...' : '登录演练靶场平台' }}
        </button>
      </div>

      <div class="preset-bar">
        <span>🔒 全站 TLS 加密访问已启用</span>
        <div style="display: flex; gap: 14px; align-items: center">
          <a href="/zrxx-ca.crt" download="zrxx-ca.crt" class="quick-fill">⬇ HTTPS 根证书</a>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const username = ref(localStorage.getItem('drill_last_username') || 'admin')
const password = ref('')
const loading = ref(false)

async function handleLogin() {
  if (!username.value || !password.value) return
  loading.value = true
  try {
    await auth.login(username.value, password.value)
    ElMessage.success('登录成功')
    router.push('/scenarios')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrap {
  width: 100vw;
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: radial-gradient(circle at 50% 0%, rgba(6, 182, 212, 0.16), transparent 55%), #0b0f19;
  position: relative;
}
.grid-backdrop {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(148, 163, 184, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.04) 1px, transparent 1px);
  background-size: 36px 36px;
  pointer-events: none;
}
.login-panel {
  width: 470px;
  padding: 36px 38px;
  z-index: 2;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.55);
}
.brand-row {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  margin-bottom: 28px;
}
.logo-hex {
  width: 58px;
  height: 58px;
  border-radius: 14px;
  background: rgba(15, 23, 42, 0.85);
  border: 1px solid rgba(244, 63, 94, 0.35);
  box-shadow: 0 0 20px rgba(244, 63, 94, 0.18);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  padding: 5px;
}
.login-logo-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}
.eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 1.3px;
  color: #22d3ee;
}
.brand-row h1 {
  font-size: 19px;
  font-weight: 700;
  margin: 4px 0;
}
.brand-row p {
  font-size: 12px;
  color: #7e8da4;
}
.login-form label {
  display: block;
  font-size: 13px;
  color: #cbd5e1;
  margin-bottom: 6px;
}
.submit-btn {
  width: 100%;
  height: 42px;
  margin-top: 24px;
  font-size: 14px;
}
.preset-bar {
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #7e8da4;
}
.preset-bar code {
  color: #22d3ee;
}
.quick-fill {
  color: #22d3ee;
  cursor: pointer;
}
.quick-fill:hover {
  text-decoration: underline;
}
</style>
