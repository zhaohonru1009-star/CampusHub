<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, BookOpen, CalendarDays, GraduationCap, Moon, Sun } from 'lucide-vue-next'
import Brand from '../components/Brand.vue'
import { api, errorText } from '../api'
import { useSession } from '../store'
const route = useRoute()
const router = useRouter()
const session = useSession()
const register = computed(() => route.path === '/register')
const identifier = ref('')
const password = ref('')
const username = ref('')
const name = ref('')
const number = ref('')
const email = ref('')
const error = ref('')
const busy = ref(false)
const notice = ref('')
function clearMessages() {
  error.value = ''
  notice.value = ''
}
async function submit() {
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    if (register.value) {
      await api.post('/auth/register', {
        username: username.value,
        name: name.value,
        student_no: number.value,
        password: password.value,
        email: email.value || null,
      })
      identifier.value = username.value
      password.value = ''
      await router.push('/login')
      notice.value = '学生账号已创建，请登录。'
    } else {
      await session.login(identifier.value, password.value)
      const next =
        typeof route.query.next === 'string' && /^\/(?!\/)/.test(route.query.next)
          ? route.query.next
          : `/${session.user?.role}`
      await router.push(next)
    }
  } catch (exception) {
    error.value = errorText(exception)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <main class="auth-page">
    <div class="auth-panel">
      <div class="auth-top">
        <Brand /><button class="icon-btn" @click="session.toggleTheme()" aria-label="切换主题">
          <Sun v-if="session.dark" :size="20" /><Moon v-else :size="20" />
        </button>
      </div>
      <form class="auth-form" :key="route.path" @submit.prevent="submit">
        <h1>{{ register ? '创建学生账号' : '登录 CampusHub' }}</h1>
        <p class="muted">
          {{ register ? '填写个人信息后即可进入学生学习空间。' : '使用用户名、学号或教师工号登录。' }}
        </p>
        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        <p v-if="notice" class="form-success" role="status">{{ notice }}</p>
        <template v-if="register"
          ><label
            >姓名<input
              v-model="name"
              required
              maxlength="100"
              autocomplete="name"
              placeholder="输入姓名" /></label
          ><label
            >学号<input
              v-model="number"
              required
              inputmode="numeric"
              pattern="[0-9]{6,32}"
              placeholder="6–32 位数字" /></label
          ><label
            >用户名<input
              v-model="username"
              required
              minlength="3"
              maxlength="64"
              autocomplete="username"
              placeholder="英文字母、数字、点、连字符或下划线" /></label
          ><label
            >邮箱（选填）<input
              v-model="email"
              type="email"
              maxlength="160"
              autocomplete="email"
              placeholder="输入电子邮箱" /></label
        ></template>
        <label v-else
          >账号<input
            v-model="identifier"
            required
            maxlength="64"
            autocomplete="username"
            placeholder="用户名、学号或工号"
        /></label>
        <label
          >密码<input
            v-model="password"
            required
            type="password"
            :minlength="register ? 10 : 1"
            maxlength="128"
            :autocomplete="register ? 'new-password' : 'current-password'"
            :placeholder="register ? '至少 10 个字符' : '输入登录密码'"
        /></label>
        <button class="btn btn-primary auth-submit" :disabled="busy" type="submit">
          {{ busy ? '正在提交…' : register ? '注册学生账号' : '登录' }} <ArrowRight :size="17" />
        </button>
        <p class="auth-switch">
          <template v-if="register"
            >已有账号？ <RouterLink to="/login" @click="error = ''">返回登录</RouterLink></template
          ><template v-else
            >第一次使用？
            <RouterLink to="/register" @click="clearMessages">注册学生账号</RouterLink></template
          >
        </p>
      </form>
      <p class="auth-copyright">© CampusHub · 高校课程与选课管理系统</p>
    </div>
    <aside class="auth-art">
      <div class="art-grid"></div>
      <div class="art-orbit orbit-a"></div>
      <div class="art-orbit orbit-b"></div>
      <div class="art-orbit orbit-c"></div>
      <div class="auth-art-content">
        <div class="art-symbol"><GraduationCap :size="48" :stroke-width="1.35" /></div>
        <h2>高校课程与<br />选课管理系统</h2>
        <div class="art-features">
          <span><BookOpen :size="18" />课程中心</span><span><CalendarDays :size="18" />个人课表</span
          ><span><GraduationCap :size="18" />成绩管理</span>
        </div>
      </div>
    </aside>
  </main>
</template>
