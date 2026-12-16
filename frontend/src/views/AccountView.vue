<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Bell, CheckCheck, KeyRound, Mail, Megaphone, UserRound } from 'lucide-vue-next'
import { api, cnDate, errorText, get, perform, roleNames, type Row, type User } from '../api'
import { useSession } from '../store'
import StateView from '../components/StateView.vue'
const route = useRoute()
const router = useRouter()
const session = useSession()
const view = String(route.meta.view)
const busy = ref(false)
const error = ref('')
const items = ref<Row[]>([])
const selected = ref<Row>()
const passwordOpen = ref(false)
const profile = ref({
  name: session.user?.name || '',
  email: session.user?.email || '',
  phone: session.user?.phone || '',
  avatar: session.user?.avatar || '',
})
const oldPassword = ref('')
const newPassword = ref('')
async function load() {
  if (view === 'profile') return
  busy.value = true
  error.value = ''
  try {
    items.value =
      view === 'inbox' ? (await get('/auth/notifications')).items : await get<Row[]>('/announcements')
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
onMounted(load)
async function mark(id?: number) {
  try {
    await api.post('/auth/notifications/read', null, { params: { notification_id: id } })
    window.dispatchEvent(new Event('inbox-change'))
    await load()
  } catch (e) {
    error.value = errorText(e)
  }
}
async function show(item: Row) {
  selected.value = item
  if (view === 'inbox' && !item.read_at) await mark(item.id)
}
async function save() {
  await perform(async () => {
    session.user = (await api.patch<User>('/auth/me', profile.value)).data
  })
}
async function password() {
  if (
    await perform(
      () =>
        api.post('/auth/password', { current_password: oldPassword.value, new_password: newPassword.value }),
      '密码已更新，请重新登录',
    )
  ) {
    session.user = null
    await router.push('/login')
  }
}
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <h1>{{ route.meta.title }}</h1>
        <p>
          {{
            view === 'profile'
              ? '管理个人资料、联系方式与账号安全。'
              : view === 'inbox'
                ? '查看选课、成绩及课程通知。'
                : '查看教务处和任课教师发布的公告。'
          }}
        </p>
      </div>
      <button
        v-if="view === 'inbox' && items.some((item) => !item.read_at)"
        class="btn btn-outline"
        @click="mark()"
      >
        <CheckCheck :size="17" /> 全部标为已读
      </button>
    </div>
    <div v-if="view === 'profile' && session.user" class="detail-columns">
      <form class="card panel form-stack" @submit.prevent="save">
        <h2><UserRound :size="18" /> 个人资料</h2>
        <label>姓名<input v-model="profile.name" required maxlength="100" /></label
        ><label
          >邮箱<input
            v-model="profile.email"
            type="email"
            maxlength="160"
            placeholder="输入电子邮箱" /></label
        ><label
          >联系方式<input
            v-model="profile.phone"
            type="tel"
            maxlength="32"
            placeholder="输入联系电话" /></label
        ><label
          >头像地址<input v-model="profile.avatar" type="url" maxlength="512" placeholder="https://" /></label
        ><button class="btn btn-primary" type="submit">保存资料</button>
      </form>
      <section class="card panel detail-aside">
        <h2>账号信息</h2>
        <dl class="detail-list">
          <div>
            <dt>用户名</dt>
            <dd>{{ session.user.username }}</dd>
          </div>
          <div>
            <dt>角色</dt>
            <dd>{{ roleNames[session.user.role] }}</dd>
          </div>
          <div v-if="session.user.student_no">
            <dt>学号</dt>
            <dd>{{ session.user.student_no }}</dd>
          </div>
          <div v-if="session.user.employee_no">
            <dt>工号</dt>
            <dd>{{ session.user.employee_no }}</dd>
          </div>
          <div>
            <dt>学院</dt>
            <dd>{{ session.user.department_name || '未分配' }}</dd>
          </div>
          <div v-if="session.user.role === 'student'">
            <dt>专业 / 班级</dt>
            <dd>{{ session.user.major_name || '未分配' }} / {{ session.user.class_name || '未分配' }}</dd>
          </div>
        </dl>
        <button class="btn btn-outline" @click="passwordOpen = true"><KeyRound :size="17" /> 修改密码</button>
      </section>
    </div>
    <StateView v-else :loading="busy" :error="error" :empty="!items.length" text="暂无消息" @retry="load"
      ><section class="card notice-list account-notices">
        <button v-for="item in items" :key="item.id" class="notice-row" @click="show(item)">
          <span class="notice-icon"
            ><Bell v-if="view === 'inbox'" :size="18" /><Megaphone v-else :size="18" /></span
          ><span
            ><strong>{{ item.title }}</strong
            ><small>{{ item.author || item.course || '' }} {{ cnDate(item.created_at, true) }}</small></span
          ><span v-if="view === 'inbox' && !item.read_at" class="status-chip indigo">未读</span>
        </button>
      </section></StateView
    >
    <el-dialog
      :model-value="!!selected"
      title="消息详情"
      width="min(92vw, 600px)"
      @close="selected = undefined"
      ><template v-if="selected"
        ><h2>{{ selected.title }}</h2>
        <p class="muted"><Mail :size="15" /> {{ cnDate(selected.created_at, true) }}</p>
        <p class="long-text">{{ selected.body }}</p></template
      ></el-dialog
    >
    <el-dialog v-model="passwordOpen" title="修改密码" width="min(92vw, 450px)"
      ><form class="form-stack" @submit.prevent="password">
        <label
          >当前密码<input
            v-model="oldPassword"
            required
            type="password"
            autocomplete="current-password" /></label
        ><label
          >新密码<input
            v-model="newPassword"
            required
            type="password"
            minlength="10"
            maxlength="128"
            autocomplete="new-password"
            placeholder="至少 10 个字符" /></label
        ><button class="btn btn-primary">更新密码</button>
      </form></el-dialog
    >
  </div>
</template>
