<template>
  <el-dialog
    :model-value="modelValue"
    title="系统账户与密码管理"
    width="680px"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <el-tabs v-model="activeTab" class="acct-tabs">
      <!-- ==================== Tab 1: 修改当前登录账号与密码 ==================== -->
      <el-tab-pane label="🔑 修改当前账户与密码" name="mine">
        <div class="tip-banner">
          可同时或单独修改您的<strong>登录账号名</strong>、<strong>显示姓名</strong>与<strong>登录密码</strong>（若仅修改账号名或姓名，新密码留空即可）。
        </div>

        <el-form label-position="top" style="margin-top: 14px">
          <div class="form-2col">
            <el-form-item label="登录账号名 (Username)" required>
              <el-input v-model="myForm.username" placeholder="如 admin" />
            </el-form-item>
            <el-form-item label="显示姓名 / 备注">
              <el-input v-model="myForm.full_name" placeholder="如 平台超级管理员" />
            </el-form-item>
          </div>

          <el-form-item label="当前原密码 (必填，用于身份校验)" required>
            <el-input
              v-model="myForm.current_password"
              type="password"
              show-password
              placeholder="请输入当前正在使用的登录密码"
            />
          </el-form-item>

          <div class="form-2col">
            <el-form-item label="新登录密码 (不少于6位，留空则不改密码)">
              <el-input
                v-model="myForm.new_password"
                type="password"
                show-password
                placeholder="输入新密码，留空保持原密码"
              />
            </el-form-item>
            <el-form-item label="确认新登录密码">
              <el-input
                v-model="myForm.confirm_password"
                type="password"
                show-password
                placeholder="再次输入新密码"
              />
            </el-form-item>
          </div>

          <div class="dialog-btns">
            <button type="button" class="btn-cyber ghost" @click="emit('update:modelValue', false)">取消</button>
            <button type="button" class="btn-cyber primary" :disabled="savingMine" @click="saveMyProfile">
              {{ savingMine ? '正在保存...' : '保存账户与密码修改' }}
            </button>
          </div>
        </el-form>
      </el-tab-pane>

      <!-- ==================== Tab 2: 管理员平台多账号管理 ==================== -->
      <el-tab-pane v-if="isAdmin" label="👥 平台账号列表与密码重置" name="users">
        <div class="users-toolbar">
          <span class="ut-hint">管理员可在此新增演练操作员账号，或直接重置任意账号的登录密码</span>
          <button type="button" class="btn-cyber primary sm" @click="openCreateUser">
            + 新增平台账号
          </button>
        </div>

        <div v-loading="loadingUsers" class="users-list">
          <div v-for="u in userList" :key="u.id" class="user-row">
            <div class="ur-left">
              <span class="ur-uname">{{ u.username }}</span>
              <span class="ur-role" :class="u.role">{{ roleLabel(u.role) }}</span>
              <span v-if="!u.is_active" class="ur-disabled">已禁用</span>
              <span class="ur-fname">{{ u.full_name || '-' }}</span>
            </div>
            <div class="ur-actions">
              <button type="button" class="btn-cyber ghost sm" @click="openEditUser(u)">
                编辑 / 重置密码
              </button>
              <button
                v-if="u.id !== auth.user?.id"
                type="button"
                class="btn-cyber danger sm"
                @click="removeUser(u)"
              >
                删除
              </button>
            </div>
          </div>
        </div>

        <!-- 内嵌账号新增/编辑卡片 -->
        <div v-if="editingUserForm" class="sub-editor">
          <div class="se-title">
            {{ editingUserForm.id ? `编辑账号「${editingUserForm.origName}」` : '新增平台登录账号' }}
          </div>
          <div class="form-2col">
            <el-form-item label="登录账号名" style="margin-bottom: 10px">
              <el-input v-model="editingUserForm.username" placeholder="登录用户名" />
            </el-form-item>
            <el-form-item label="姓名 / 岗位说明" style="margin-bottom: 10px">
              <el-input v-model="editingUserForm.full_name" placeholder="如 现场演练工程师" />
            </el-form-item>
          </div>
          <div class="form-2col">
            <el-form-item label="账号角色" style="margin-bottom: 10px">
              <el-select
                v-model="editingUserForm.role"
                :disabled="editingUserForm.id === auth.user?.id"
                style="width: 100%"
              >
                <el-option label="超级管理员 (admin)" value="admin" />
                <el-option label="演练导调长 (director)" value="director" />
                <el-option label="应急操作员 (operator)" value="operator" />
              </el-select>
            </el-form-item>
            <el-form-item
              :label="editingUserForm.id ? '重置新密码 (留空则不改)' : '初始登录密码 (不少于6位)'"
              style="margin-bottom: 10px"
            >
              <el-input
                v-model="editingUserForm.password"
                type="password"
                show-password
                :placeholder="editingUserForm.id ? '留空保持原密码不变' : '请输入至少6位密码'"
              />
            </el-form-item>
          </div>
          <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 6px">
            <el-switch
              v-model="editingUserForm.is_active"
              :disabled="editingUserForm.id === auth.user?.id"
              active-text="账号启用"
              inactive-text="禁用"
            />
            <div style="display: flex; gap: 8px">
              <button type="button" class="btn-cyber ghost sm" @click="editingUserForm = null">收起</button>
              <button type="button" class="btn-cyber primary sm" :disabled="savingUser" @click="submitUserForm">
                {{ savingUser ? '保存中...' : '确认保存账号' }}
              </button>
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: boolean): void }>()

const auth = useAuthStore()
const isAdmin = computed(() => auth.user?.role === 'admin')

const activeTab = ref('mine')
const savingMine = ref(false)

const myForm = reactive({
  username: '',
  full_name: '',
  current_password: '',
  new_password: '',
  confirm_password: ''
})

const loadingUsers = ref(false)
const savingUser = ref(false)
const userList = ref<any[]>([])
const editingUserForm = ref<any | null>(null)

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return
    activeTab.value = 'mine'
    myForm.username = auth.user?.username || ''
    myForm.full_name = auth.user?.full_name || ''
    myForm.current_password = ''
    myForm.new_password = ''
    myForm.confirm_password = ''
    editingUserForm.value = null
    if (isAdmin.value) {
      fetchUsers()
    }
  }
)

function roleLabel(role: string) {
  if (role === 'admin') return '管理员'
  if (role === 'director') return '导调长'
  return '操作员'
}

async function saveMyProfile() {
  if (!myForm.username.trim()) {
    ElMessage.warning('请输入登录账号名')
    return
  }
  if (!myForm.current_password) {
    ElMessage.warning('请输入当前原密码进行验证')
    return
  }
  if (myForm.new_password) {
    if (myForm.new_password.length < 6) {
      ElMessage.warning('新密码长度不能少于 6 位')
      return
    }
    if (myForm.new_password !== myForm.confirm_password) {
      ElMessage.warning('两次输入的新密码不一致')
      return
    }
  }

  savingMine.value = true
  try {
    const { data } = await http.put('/auth/profile', {
      username: myForm.username.trim(),
      full_name: myForm.full_name.trim(),
      current_password: myForm.current_password,
      new_password: myForm.new_password
    })
    auth.setSession(data.access_token, data.user)
    ElMessage.success('账户信息与密码已更新生效！')
    emit('update:modelValue', false)
  } finally {
    savingMine.value = false
  }
}

async function fetchUsers() {
  loadingUsers.value = true
  try {
    const { data } = await http.get('/auth/users')
    userList.value = data || []
  } finally {
    loadingUsers.value = false
  }
}

function openCreateUser() {
  editingUserForm.value = {
    id: null,
    origName: '',
    username: '',
    full_name: '',
    role: 'operator',
    password: '',
    is_active: true
  }
}

function openEditUser(u: any) {
  editingUserForm.value = {
    id: u.id,
    origName: u.username,
    username: u.username,
    full_name: u.full_name || '',
    role: u.role || 'operator',
    password: '',
    is_active: u.is_active !== false
  }
}

async function submitUserForm() {
  const f = editingUserForm.value
  if (!f) return
  if (!f.username.trim()) {
    ElMessage.warning('请填写登录账号名')
    return
  }
  if (!f.id && (!f.password || f.password.length < 6)) {
    ElMessage.warning('新增账号请设置不少于 6 位的初始密码')
    return
  }

  savingUser.value = true
  try {
    if (!f.id) {
      await http.post('/auth/users', {
        username: f.username.trim(),
        full_name: f.full_name.trim(),
        role: f.role,
        password: f.password,
        is_active: f.is_active
      })
      ElMessage.success(`已新增账号「${f.username}」`)
    } else {
      const { data } = await http.put(`/auth/users/${f.id}`, {
        username: f.username.trim(),
        full_name: f.full_name.trim(),
        role: f.role,
        new_password: f.password,
        is_active: f.is_active
      })
      if (f.id === auth.user?.id && auth.token) {
        auth.setSession(auth.token, data)
      }
      ElMessage.success(`已更新账号「${data.username}」`)
    }
    editingUserForm.value = null
    await fetchUsers()
  } finally {
    savingUser.value = false
  }
}

async function removeUser(u: any) {
  await ElMessageBox.confirm(`确认删除平台账号「${u.username}」吗？`, '删除账号确认', { type: 'warning' })
  await http.delete(`/auth/users/${u.id}`)
  ElMessage.success('账号已删除')
  fetchUsers()
}
</script>

<style scoped>
.tip-banner {
  font-size: 12.5px;
  color: #cbd5e1;
  background: rgba(6, 182, 212, 0.1);
  border: 1px solid rgba(34, 211, 238, 0.28);
  border-radius: 9px;
  padding: 10px 14px;
  line-height: 1.55;
}
.form-2col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}
.dialog-btns {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 10px;
}

.users-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}
.ut-hint {
  font-size: 12px;
  color: #94a3b8;
}
.users-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 240px;
  overflow-y: auto;
}
.user-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 14px;
  border-radius: 9px;
  background: rgba(9, 13, 24, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.16);
}
.ur-left {
  display: flex;
  align-items: center;
  gap: 10px;
}
.ur-uname {
  font-family: Consolas, monospace;
  font-size: 14px;
  font-weight: 700;
  color: #f8fafc;
}
.ur-role {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 5px;
  font-weight: 700;
  background: rgba(56, 189, 248, 0.15);
  color: #38bdf8;
}
.ur-role.admin {
  background: rgba(16, 185, 129, 0.16);
  color: #34d399;
}
.ur-disabled {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 5px;
  background: rgba(239, 68, 68, 0.18);
  color: #f87171;
}
.ur-fname {
  font-size: 12px;
  color: #94a3b8;
}
.ur-actions {
  display: flex;
  gap: 8px;
}

.sub-editor {
  margin-top: 14px;
  padding: 14px 16px;
  border-radius: 10px;
  background: rgba(15, 23, 42, 0.9);
  border: 1px solid rgba(34, 211, 238, 0.34);
}
.se-title {
  font-size: 13px;
  font-weight: 700;
  color: #22d3ee;
  margin-bottom: 10px;
}
</style>
