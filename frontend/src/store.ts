import { defineStore } from 'pinia'
import { api, get, type User } from './api'

export const useSession = defineStore('session', {
  state: () => ({
    user: null as User | null,
    checked: false,
    dark: localStorage.getItem('campushub.theme') === 'dark',
  }),
  actions: {
    async check() {
      if (this.checked) return
      try {
        this.user = await get<User>('/auth/me')
      } catch {
        this.user = null
      }
      this.checked = true
    },
    async login(identifier: string, password: string) {
      this.user = (await api.post<User>('/auth/login', { identifier, password })).data
      this.checked = true
    },
    async logout() {
      await api.post('/auth/logout')
      this.user = null
      this.checked = true
    },
    applyTheme() {
      document.documentElement.classList.toggle('dark', this.dark)
    },
    toggleTheme() {
      this.dark = !this.dark
      localStorage.setItem('campushub.theme', this.dark ? 'dark' : 'light')
      this.applyTheme()
    },
  },
})
