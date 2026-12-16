<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  ArrowRight,
  ArrowUpRight,
  Bell,
  BookOpen,
  CalendarDays,
  CalendarRange,
  ChevronRight,
  Clock3,
  GraduationCap,
  ClipboardList as ClipboardIcon,
  Layers3,
  Megaphone,
  MapPin,
  MoveRight,
  Timer,
  UserRound,
  X,
} from 'lucide-vue-next'
import { cnDate, courseColor, errorText, get, type Row, weekDays } from '../api'
import { useSession } from '../store'
import StateView from '../components/StateView.vue'

const session = useSession()
const data = ref<Row>()
const busy = ref(true)
const error = ref('')
const selected = ref<Row>()
const dateLabel = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai',
  month: 'long',
  day: 'numeric',
  weekday: 'long',
}).format(new Date())
const percent = computed(() =>
  Math.min(
    100,
    Math.round(
      (Number(data.value?.stats.completed || 0) * 100) / Number(data.value?.stats.credit_goal || 160),
    ),
  ),
)
const metrics = computed(() => [
  {
    label: '已选课程',
    value: data.value?.stats.courses,
    unit: '门',
    icon: BookOpen,
    color: 'indigo',
    to: '/student/enrollments',
  },
  {
    label: '本学期学分',
    value: data.value?.stats.credits,
    unit: '学分',
    icon: Layers3,
    color: 'blue',
    to: '/student/enrollments',
  },
  {
    label: '候补课程',
    value: data.value?.stats.waiting,
    unit: '门',
    icon: Timer,
    color: 'amber',
    to: '/student/enrollments',
  },
  { label: '未读消息', value: data.value?.stats.unread, unit: '条', icon: Bell, color: 'mint', to: '/inbox' },
])
async function load() {
  busy.value = true
  error.value = ''
  try {
    data.value = await get('/student/dashboard')
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
onMounted(load)
</script>
<template>
  <div class="student-home">
    <div class="home-heading">
      <div>
        <div class="greeting-kicker"><span></span> 学生工作台</div>
        <h1>你好，{{ session.user?.name }}<span class="greeting-period">。</span></h1>
        <p>查看本学期的课程、选课进度与校园动态。</p>
      </div>
      <span class="today-pill"><CalendarDays :size="16" /> {{ dateLabel }}</span>
    </div>
    <StateView :loading="busy" :error="error" @retry="load">
      <template v-if="data">
        <section class="semester-hero">
          <div class="hero-rings"><i></i><i></i><i></i></div>
          <div class="hero-cross cross-a">+</div>
          <div class="hero-cross cross-b">+</div>
          <div class="hero-cross cross-c">+</div>
          <div class="hero-copy">
            <div class="hero-kicker"><CalendarRange :size="15" /> 当前学期</div>
            <h2>{{ data.semester?.name || '暂未设置当前学期' }}</h2>
            <div class="hero-meta">
              <span class="hero-status"
                ><i :class="{ closed: !data.semester?.open }"></i
                >{{ data.semester?.open ? '选课进行中' : '选课未开放' }}</span
              ><span v-if="data.semester">第 {{ data.week }} 教学周</span>
            </div>
          </div>
          <RouterLink class="hero-link" to="/courses">浏览课程 <ArrowRight :size="17" /></RouterLink>
        </section>
        <div class="metric-grid">
          <RouterLink v-for="item in metrics" :key="item.label" :to="item.to" class="metric card"
            ><span class="metric-icon" :class="item.color"
              ><component :is="item.icon" :size="19" :stroke-width="1.85" /></span
            ><ArrowUpRight class="metric-arrow" :size="16" /><span class="metric-label">{{
              item.label
            }}</span>
            <div>
              <strong>{{ item.value ?? '—' }}</strong
              ><small>{{ item.unit }}</small>
            </div></RouterLink
          >
        </div>
        <div class="home-columns">
          <section class="card home-card schedule-card">
            <header class="card-heading">
              <div>
                <h2><CalendarDays :size="18" /> 今日课程</h2>
                <p>{{ dateLabel }} · 第 {{ data.week }} 周</p>
              </div>
              <RouterLink class="text-link" to="/student/timetable"
                >完整课表 <ChevronRight :size="15"
              /></RouterLink>
            </header>
            <div v-if="data.today.length" class="agenda-list">
              <RouterLink
                v-for="item in data.today"
                :key="item.id"
                :to="`/courses/${item.offering_id}`"
                class="agenda-row"
                ><span class="agenda-time"
                  ><strong>{{ item.starts_at.slice(0, 5) }}</strong
                  ><small>{{ item.ends_at.slice(0, 5) }}</small></span
                ><i :class="courseColor(item.offering_id)"></i
                ><span class="agenda-description"
                  ><strong>{{ item.name }}</strong
                  ><small
                    ><MapPin :size="13" />{{ item.room }}<span>·</span>{{ item.teacher_name }}</small
                  ></span
                ><ChevronRight :size="16"
              /></RouterLink>
            </div>
            <div v-else class="panel-empty"><Clock3 :size="22" /> 今天没有课程安排</div>
            <RouterLink v-if="data.next" :to="`/courses/${data.next.offering_id}`" class="next-class"
              ><span>下一节</span><strong>{{ data.next.name }}</strong
              ><small>{{ weekDays[data.next.weekday - 1] }} {{ data.next.starts_at.slice(0, 5) }}</small
              ><MoveRight :size="16"
            /></RouterLink>
          </section>
          <section class="card home-card">
            <header class="card-heading">
              <div>
                <h2><Megaphone :size="18" /> 最新通知</h2>
                <p>教务公告与课程动态</p>
              </div>
              <RouterLink class="text-link" to="/announcements"
                >全部通知 <ChevronRight :size="15"
              /></RouterLink>
            </header>
            <div class="notice-list">
              <button
                v-for="item in data.announcements.slice(0, 3)"
                :key="item.id"
                class="notice-row"
                @click="selected = item"
              >
                <span class="notice-icon"><Megaphone :size="16" /></span
                ><span
                  ><strong>{{ item.title }}</strong
                  ><small>{{ item.author }} · {{ cnDate(item.created_at) }}</small></span
                ><ChevronRight :size="15" />
              </button>
              <div v-if="!data.announcements.length" class="panel-empty">暂无新通知</div>
            </div>
          </section>
        </div>
        <div class="home-columns lower-panels">
          <section class="card home-card">
            <header class="card-heading">
              <div>
                <h2><GraduationCap :size="19" /> 学分完成进度</h2>
                <p>按已通过的课程计算</p>
              </div>
              <span class="status-chip indigo">{{ percent }}%</span>
            </header>
            <div class="progress-content">
              <strong
                >{{ data.stats.completed }} <small>/ {{ data.stats.credit_goal }} 学分</small></strong
              >
              <div class="progress-track"><i :style="{ width: `${percent}%` }"></i></div>
              <RouterLink class="text-link" to="/student/grades"
                >查看成绩与学分 <ChevronRight :size="15"
              /></RouterLink>
            </div>
          </section>
          <section class="card home-card">
            <header class="card-heading">
              <div>
                <h2><ClipboardIcon :size="18" /> 近期成绩</h2>
                <p>已发布课程成绩</p>
              </div>
              <RouterLink class="text-link" to="/student/grades"
                >全部成绩 <ChevronRight :size="15"
              /></RouterLink>
            </header>
            <div class="recent-grades">
              <div v-for="item in data.grades.slice(0, 3)" :key="item.enrollment_id">
                <span>{{ item.name }}</span
                ><strong>{{ item.score }} 分</strong>
              </div>
              <p v-if="!data.grades.length" class="muted">暂无已发布成绩</p>
            </div>
          </section>
        </div>
      </template>
    </StateView>
    <el-dialog
      :model-value="!!selected"
      @close="selected = undefined"
      title="通知详情"
      width="min(92vw, 580px)"
      ><template v-if="selected"
        ><h2>{{ selected.title }}</h2>
        <p class="muted">
          <UserRound :size="14" /> {{ selected.author }} · {{ cnDate(selected.created_at, true) }}
        </p>
        <p class="long-text">{{ selected.body }}</p></template
      ><template #footer
        ><button class="btn btn-outline" @click="selected = undefined">
          <X :size="15" /> 关闭
        </button></template
      ></el-dialog
    >
  </div>
</template>
