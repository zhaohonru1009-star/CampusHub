import { createApp } from 'vue'
import { createPinia } from 'pinia'
import {
  ElCheckbox,
  ElDialog,
  ElDropdown,
  ElDropdownItem,
  ElDropdownMenu,
  ElInput,
  ElInputNumber,
  ElOption,
  ElPagination,
  ElRadioButton,
  ElRadioGroup,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
} from 'element-plus'
import '@fontsource-variable/inter/wght.css'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import './style.css'
import App from './App.vue'
import { router } from './router'
import { api } from './api'
import { useSession } from './store'

const app = createApp(App)
const pinia = createPinia()
app.use(pinia).use(router)
for (const component of [
  ElCheckbox,
  ElDialog,
  ElDropdown,
  ElDropdownItem,
  ElDropdownMenu,
  ElInput,
  ElInputNumber,
  ElOption,
  ElPagination,
  ElRadioButton,
  ElRadioGroup,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
])
  app.component(component.name!, component)
const session = useSession(pinia)
session.applyTheme()
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && session.user) {
      session.user = null
      void router.push({ path: '/login', query: { next: router.currentRoute.value.fullPath } })
    }
    return Promise.reject(error)
  },
)
app.mount('#app')
