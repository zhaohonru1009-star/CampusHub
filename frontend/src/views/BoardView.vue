<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  ArrowUpRight,
  BookOpen,
  CalendarDays,
  ClipboardList,
  GraduationCap,
  Layers3,
  UsersRound,
} from 'lucide-vue-next'
import { cnDate, errorText, get, operationName, type Row } from '../api'
import { useSession } from '../store'
import ChartBox from '../components/ChartBox.vue'
import StateView from '../components/StateView.vue'
const session = useSession()
const admin = session.user?.role === 'admin'
const data = ref<Row>()
const error = ref('')
const busy = ref(true)
const metrics = computed(() =>
  admin
    ? [
        { key: 'students', label: '学生总数', icon: UsersRound, path: '/admin/users', color: 'indigo' },
        { key: 'teachers', label: '教师总数', icon: GraduationCap, path: '/admin/users', color: 'blue' },
        { key: 'courses', label: '课程总数', icon: BookOpen, path: '/admin/courses', color: 'amber' },
        { key: 'offerings', label: '教学班数量', icon: Layers3, path: '/admin/offerings', color: 'mint' },
        {
          key: 'active_students',
          label: '本学期选课学生',
          icon: UsersRound,
          path: '/admin/enrollments',
          color: 'blue',
        },
        {
          key: 'enrollments',
          label: '累计选课记录',
          icon: ClipboardList,
          path: '/admin/enrollments',
          color: 'indigo',
        },
        {
          key: 'utilization',
          label: '课程容量利用率',
          icon: CalendarDays,
          path: '/admin/offerings',
          color: 'mint',
          unit: '%',
        },
      ]
    : [
        {
          key: 'courses',
          label: '本学期教学班',
          icon: BookOpen,
          path: '/teacher/offerings',
          color: 'indigo',
        },
        { key: 'students', label: '授课学生数', icon: UsersRound, path: '/teacher/roster', color: 'blue' },
        { key: 'pending', label: '待发布成绩', icon: ClipboardList, path: '/teacher/grades', color: 'amber' },
      ],
)
const trend = computed(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 45, right: 22, top: 26, bottom: 43 },
  xAxis: { type: 'category', data: (data.value?.trend || []).map((item: Row) => cnDate(item.day)) },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    {
      type: 'line',
      data: (data.value?.trend || []).map((item: Row) => item.total),
      smooth: true,
      areaStyle: { opacity: 0.13 },
    },
  ],
}))
const departments = computed(() => ({
  tooltip: { trigger: 'axis' },
  legend: { bottom: 0, data: ['学生人数', '课程门数'] },
  grid: { left: 50, right: 15, top: 20, bottom: 68 },
  xAxis: {
    type: 'category',
    data: (data.value?.departments || []).map((item: Row) => item.name.replace('学院', '')),
    axisLabel: { width: 60, overflow: 'truncate', rotate: 30 },
  },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    {
      name: '学生人数',
      type: 'bar',
      data: (data.value?.departments || []).map((item: Row) => item.students),
      barMaxWidth: 22,
    },
    {
      name: '课程门数',
      type: 'bar',
      data: (data.value?.departments || []).map((item: Row) => item.courses),
      barMaxWidth: 22,
    },
  ],
}))
async function load() {
  busy.value = true
  error.value = ''
  try {
    data.value = await get(admin ? '/admin/dashboard' : '/teacher/dashboard')
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
onMounted(load)
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <h1>{{ admin ? '管理驾驶舱' : '教学工作台' }}</h1>
        <p>
          {{
            admin
              ? '查看教务规模、选课趋势和系统活动。'
              : `你好，${session.user?.name}老师。查看本学期的教学工作进度。`
          }}
        </p>
      </div>
      <RouterLink :to="admin ? '/admin/enrollments' : '/teacher/grades'" class="btn btn-primary"
        >{{ admin ? '查看选课记录' : '进入成绩管理' }} <ArrowUpRight :size="16"
      /></RouterLink>
    </div>
    <StateView :loading="busy" :error="error" @retry="load"
      ><template v-if="data"
        ><div class="metric-grid" :class="{ three: !admin }">
          <RouterLink v-for="item in metrics" :key="item.key" :to="item.path" class="card metric"
            ><span class="metric-icon" :class="item.color"><component :is="item.icon" :size="20" /></span
            ><ArrowUpRight class="metric-arrow" :size="16" /><span class="metric-label">{{ item.label }}</span
            ><strong
              >{{ data.stats[item.key] ?? '—' }}{{ data.stats[item.key] !== null ? item.unit : '' }}</strong
            ></RouterLink
          >
        </div>
        <template v-if="admin"
          ><div class="home-columns">
            <section class="card panel">
              <h2>近两周选课趋势</h2>
              <ChartBox :option="trend" label="近两周选课趋势" />
            </section>
            <section class="card panel">
              <h2>各学院学生与课程</h2>
              <ChartBox :option="departments" label="各学院学生和课程分布" />
            </section>
          </div>
          <div class="home-columns">
            <section class="card panel">
              <h2>热门课程排行</h2>
              <div class="rank-list">
                <div v-for="(item, i) in data.popular" :key="item.name">
                  <span>{{ i + 1 }}</span
                  ><strong>{{ item.name }}</strong
                  ><small>{{ item.total }} 人次</small>
                </div>
                <p v-if="!data.popular.length" class="muted">当前学期暂无选课数据</p>
              </div>
            </section>
            <section class="card panel">
              <h2>近期操作</h2>
              <div class="rank-list">
                <div v-for="item in data.operations" :key="item.id">
                  <strong>{{ item.name || '系统' }}</strong
                  ><span>{{ operationName(item.action) }}</span
                  ><small>{{ cnDate(item.created_at, true) }}</small>
                </div>
                <p v-if="!data.operations.length" class="muted">暂无操作记录</p>
              </div>
            </section>
          </div></template
        >
        <template v-else
          ><div class="home-columns">
            <section class="card panel">
              <h2>今日教学安排</h2>
              <p v-if="!data.today.length" class="muted">今天没有教学安排</p>
              <RouterLink
                v-for="slot in data.today"
                :key="slot.id"
                :to="`/courses/${slot.offering_id}`"
                class="daily-row indigo"
                ><strong>{{ slot.name }} · {{ slot.section }} 班</strong
                ><span
                  >{{ slot.starts_at.slice(0, 5) }}–{{ slot.ends_at.slice(0, 5) }} · {{ slot.room }}</span
                ></RouterLink
              >
            </section>
            <section class="card panel">
              <h2>教学班成绩统计</h2>
              <div class="rank-list">
                <div v-for="item in data.analysis" :key="item.id">
                  <strong>{{ item.name }} · {{ item.section }} 班</strong
                  ><small>{{ item.graded }} 份已发布</small>
                </div>
                <p v-if="!data.analysis.length" class="muted">本学期暂无教学班</p>
              </div>
              <RouterLink class="text-link" to="/teacher/analysis">查看教学分析</RouterLink>
            </section>
          </div></template
        >
      </template></StateView
    >
  </div>
</template>
