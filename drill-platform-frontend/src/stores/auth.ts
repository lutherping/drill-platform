import { defineStore } from 'pinia'
import { ref } from 'vue'
import http from '@/api/http'

export interface UserInfo {
  id: number
  username: string
  full_name: string
  role: string
  is_active?: boolean
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(localStorage.getItem('drill_token') || '')
  const rawUser = localStorage.getItem('drill_user')
  const user = ref<UserInfo | null>(rawUser ? JSON.parse(rawUser) : null)

  function setSession(accessToken: string, userInfo: UserInfo) {
    token.value = accessToken
    user.value = userInfo
    localStorage.setItem('drill_token', accessToken)
    localStorage.setItem('drill_user', JSON.stringify(userInfo))
    localStorage.setItem('drill_last_username', userInfo.username)
  }

  async function login(username: string, password: string) {
    const { data } = await http.post('/auth/login', { username, password })
    setSession(data.access_token, data.user)
  }

  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem('drill_token')
    localStorage.removeItem('drill_user')
  }

  return { token, user, setSession, login, logout }
})
