import { defineStore } from 'pinia'
import { authApi } from '../api/auth'

const TOKEN_KEY = 'wms_token'
const USER_KEY = 'wms_user'
const LAST_ACTIVE_KEY = 'wms_last_active'
const TIMEOUT_MS = 30 * 60 * 1000  // 30 分钟无操作自动退出

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem(TOKEN_KEY) || '',
    user: JSON.parse(localStorage.getItem(USER_KEY) || 'null'),
  }),

  getters: {
    isLoggedIn: (state) => !!state.token,
  },

  actions: {
    async refreshUser() {
      const res = await authApi.me()
      this.user = res.data
      localStorage.setItem(USER_KEY, JSON.stringify(this.user))
    },
    async login(username, password) {
      const res = await authApi.login(username, password)
      this.token = res.data.token
      this.user = res.data.user
      localStorage.setItem(TOKEN_KEY, this.token)
      localStorage.setItem(USER_KEY, JSON.stringify(this.user))
      this.updateActive()
      await this.refreshUser()
    },

    async register(username, password, displayName) {
      const res = await authApi.register(username, password, displayName)
      this.token = res.data.token
      this.user = res.data.user
      localStorage.setItem(TOKEN_KEY, this.token)
      localStorage.setItem(USER_KEY, JSON.stringify(this.user))
      this.updateActive()
    },

    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
      localStorage.removeItem(LAST_ACTIVE_KEY)
    },

    updateActive() {
      localStorage.setItem(LAST_ACTIVE_KEY, Date.now().toString())
    },

    checkTimeout() {
      if (!this.token) return false
      const last = parseInt(localStorage.getItem(LAST_ACTIVE_KEY) || '0')
      if (last && Date.now() - last > TIMEOUT_MS) {
        this.logout()
        return true  // 已超时
      }
      return false
    },
  },
})
