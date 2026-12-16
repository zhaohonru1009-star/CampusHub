<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  LayoutGrid,
  BookOpen,
  CalendarDays,
  ClipboardCheck,
  GraduationCap,
  Bell,
  UserRound,
  Search,
  ChevronDown,
  ChevronsUpDown,
  ChevronRight,
  PanelLeftClose,
  PanelLeftOpen,
  Menu,
  X,
  Moon,
  Sun,
  LogOut,
  UsersRound,
  ListChecks,
  ChartNoAxesCombined,
  Megaphone,
  Settings,
  Building2,
  CalendarRange,
  LibraryBig,
} from 'lucide-vue-next'
import { get, perform, roleNames } from '../api'
import { useSession } from '../store'
import Brand from './Brand.vue'

const session = useSession()
const route = useRoute()
const router = useRouter()
const collapsed = ref(false)
const drawer = ref(false)
const searchOpen = ref(false)
const search = ref('')
const unread = ref(0)
const studentNav = [
  { title: '概览', path: '/student', icon: LayoutGrid },
  { title: '课程中心', path: '/courses', icon: BookOpen },
  { title: '我的选课', path: '/student/enrollments', icon: ClipboardCheck },
  { title: '我的课表', path: '/student/timetable', icon: CalendarDays },
  { title: '成绩中心', path: '/student/grades', icon: GraduationCap },
]
const teacherNav = [
  { title: '教学工作台', path: '/teacher', icon: LayoutGrid },
  { title: '教学课程', path: '/teacher/offerings', icon: BookOpen },
  { title: '学生名单', path: '/teacher/roster', icon: UsersRound },
  { title: '成绩管理', path: '/teacher/grades', icon: ClipboardCheck },
  { title: '教学分析', path: '/teacher/analysis', icon: ChartNoAxesCombined },
  { title: '课程通知', path: '/teacher/announcements', icon: Megaphone },
]
const adminNav = [
  { title: '管理驾驶舱', path: '/admin', icon: LayoutGrid },
  { title: '用户管理', path: '/admin/users', icon: UsersRound },
  { title: '教务基础数据', path: '/admin/reference', icon: Building2 },
  { title: '课程管理', path: '/admin/courses', icon: LibraryBig },
  { title: '教学班与排课', path: '/admin/offerings', icon: CalendarRange },
  { title: '选课与候补', path: '/admin/enrollments', icon: ListChecks },
  { title: '全校公告', path: '/admin/announcements', icon: Megaphone },
  { title: '系统管理', path: '/admin/system', icon: Settings },
]
const secondary = [
  { title: '消息中心', path: '/inbox', icon: Bell },
  { title: '个人中心', path: '/profile', icon: UserRound },
]
const primary = computed(() =>
  session.user?.role === 'admin' ? adminNav : session.user?.role === 'teacher' ? teacherNav : studentNav,
)
const groups = computed(() => [
  {
    title:
      session.user?.role === 'teacher'
        ? '教学管理'
        : session.user?.role === 'admin'
          ? '教务管理'
          : '学习空间',
    items: primary.value,
  },
  { title: '个人账户', items: secondary },
])
const matches = computed(() =>
  [...primary.value, ...secondary]
    .filter((item) => !search.value || item.title.includes(search.value))
    .slice(0, 8),
)
function active(path: string) {
  return route.path === path || (path === '/courses' && route.path.startsWith('/courses/'))
}
async function updateUnread() {
  if (session.user)
    try {
      unread.value = (await get('/auth/notifications')).unread
    } catch {
      unread.value = 0
    }
}
function keydown(event: KeyboardEvent) {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    searchOpen.value = true
  }
}
let timer: ReturnType<typeof setInterval>
onMounted(() => {
  void updateUnread()
  timer = setInterval(updateUnread, 30000)
  window.addEventListener('keydown', keydown)
  window.addEventListener('inbox-change', updateUnread)
})
onUnmounted(() => {
  clearInterval(timer)
  window.removeEventListener('keydown', keydown)
  window.removeEventListener('inbox-change', updateUnread)
})
watch(
  () => route.fullPath,
  () => {
    drawer.value = false
    searchOpen.value = false
    void updateUnread()
  },
)
async function openTarget(path: string) {
  searchOpen.value = false
  await router.push(path)
  search.value = ''
}
async function searchCourses() {
  if (search.value.trim()) await openTarget(`/courses?q=${encodeURIComponent(search.value.trim())}`)
}
async function signOut() {
  if (await perform(() => session.logout(), '已退出登录')) await router.push('/login')
}
</script>
<template>
  <div v-if="session.user" class="workspace" :class="{ compact: collapsed, 'drawer-open': drawer }">
    <button v-if="drawer" class="mobile-scrim" aria-label="关闭菜单" @click="drawer = false"></button>
    <aside class="sidebar">
      <div class="sidebar-brand">
        <RouterLink :to="`/${session.user.role}`"><Brand :compact="collapsed" /></RouterLink
        ><button class="icon-btn mobile-close" aria-label="关闭菜单" @click="drawer = false">
          <X :size="19" />
        </button>
      </div>
      <div class="workspace-nav">
        <div v-for="group in groups" :key="group.title" class="nav-group">
          <p>{{ group.title }}</p>
          <RouterLink
            v-for="item in group.items"
            :key="item.path"
            :to="item.path"
            :title="item.title"
            :class="{ 'nav-active': active(item.path) }"
            ><component :is="item.icon" :size="18" :stroke-width="1.85" /><span>{{ item.title }}</span
            ><i v-if="item.path === '/inbox' && unread" class="nav-dot"></i
          ></RouterLink>
        </div>
      </div>
      <div class="side-footer">
        <button
          class="collapse-btn"
          @click="collapsed = !collapsed"
          :title="collapsed ? '展开侧边栏' : '收起侧边栏'"
        >
          <PanelLeftOpen v-if="collapsed" :size="18" /><PanelLeftClose v-else :size="18" /><span
            >收起侧边栏</span
          >
        </button>
        <el-dropdown trigger="click" placement="top-start"
          ><button class="side-user">
            <span class="avatar"
              ><img v-if="session.user.avatar" :src="session.user.avatar" alt="" /><template v-else>{{
                session.user.name.slice(0, 1)
              }}</template></span
            ><span class="side-user-copy"
              ><strong>{{ session.user.name }}</strong
              ><small>{{ roleNames[session.user.role] }}账号</small></span
            ><ChevronsUpDown :size="15" class="side-user-arrows" /></button
          ><template #dropdown
            ><el-dropdown-menu
              ><el-dropdown-item @click="openTarget('/profile')"
                ><UserRound :size="15" /> 个人中心</el-dropdown-item
              ><el-dropdown-item divided @click="signOut"
                ><LogOut :size="15" /> 退出登录</el-dropdown-item
              ></el-dropdown-menu
            ></template
          ></el-dropdown
        >
      </div>
    </aside>
    <div class="workspace-main">
      <header class="topbar">
        <div class="breadcrumbs">
          <button class="icon-btn mobile-menu" aria-label="打开菜单" @click="drawer = true">
            <Menu :size="22" /></button
          ><RouterLink :to="`/${session.user.role}`">教务平台</RouterLink
          ><ChevronRight :size="14" /><strong>{{ route.meta.title }}</strong>
        </div>
        <div class="top-actions">
          <button class="top-search" @click="searchOpen = true">
            <Search :size="16" /><span>搜索课程或功能</span><kbd>Ctrl K</kbd></button
          ><button
            class="icon-btn theme-button"
            @click="session.toggleTheme()"
            :aria-label="session.dark ? '切换浅色模式' : '切换深色模式'"
          >
            <Sun v-if="session.dark" :size="19" /><Moon v-else :size="18" /></button
          ><RouterLink class="icon-btn bell-button" to="/inbox" aria-label="消息中心"
            ><Bell :size="19" /><i v-if="unread"></i></RouterLink
          ><el-dropdown trigger="click"
            ><button class="top-user" aria-label="账号菜单">
              <span class="avatar"
                ><img v-if="session.user.avatar" :src="session.user.avatar" alt="" /><template v-else>{{
                  session.user.name.slice(0, 1)
                }}</template></span
              ><ChevronDown :size="13" /></button
            ><template #dropdown
              ><el-dropdown-menu
                ><el-dropdown-item @click="openTarget('/profile')">个人中心</el-dropdown-item
                ><el-dropdown-item divided @click="signOut">退出登录</el-dropdown-item></el-dropdown-menu
              ></template
            ></el-dropdown
          >
        </div>
      </header>
      <main class="main-content"><RouterView :key="route.path" /></main>
      <footer class="main-footer">
        <span>CampusHub 高校教务平台</span><RouterLink to="/announcements">教务公告</RouterLink>
      </footer>
    </div>
    <el-dialog v-model="searchOpen" title="全局搜索" width="min(92vw, 520px)"
      ><el-input v-model="search" placeholder="输入课程名称、编号、教师或功能" @keyup.enter="searchCourses"
        ><template #prefix><Search :size="17" /></template
      ></el-input>
      <div class="search-results">
        <button v-if="search.trim()" @click="searchCourses">
          <Search :size="16" /> 搜索课程 “{{ search }}” <ChevronRight :size="15" /></button
        ><button v-for="item in matches" :key="item.path" @click="openTarget(item.path)">
          <component :is="item.icon" :size="16" /> {{ item.title }} <ChevronRight :size="15" />
        </button></div
    ></el-dialog>
  </div>
</template>
