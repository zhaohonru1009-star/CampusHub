<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  ArrowDownToLine,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock3,
  MapPin,
  Printer,
  TrendingUp,
} from 'lucide-vue-next'
import {
  api,
  cnDate,
  confirmed,
  courseColor,
  download,
  errorText,
  get,
  perform,
  statusNames,
  type Page,
  type Row,
  weekDays,
} from '../api'
import ChartBox from '../components/ChartBox.vue'
import StateView from '../components/StateView.vue'
const route = useRoute()
const view = String(route.meta.view)
const state = ref<Row>()
const busy = ref(true)
const error = ref('')
const lookups = ref<Row>({})
const semester = ref<number>()
const week = ref(1)
const page = ref(1)
const mode = ref('week')
const day = ref(1)
const explanation = ref(false)
const exporting = ref(false)
const timetable = ref<Row[]>([])
const history = ref<Page>({ items: [], total: 0 })
const selectedSemester = computed(
  () =>
    (lookups.value.semesters || []).find((item: Row) => item.id === semester.value) ||
    (lookups.value.semesters || []).find((item: Row) => item.is_current),
)
const maxWeek = computed(() =>
  selectedSemester.value
    ? Math.min(
        52,
        Math.max(
          1,
          Math.ceil(
            (Date.parse(selectedSemester.value.end_date) -
              Date.parse(selectedSemester.value.start_date) +
              86400000) /
              604800000,
          ),
        ),
      )
    : 18,
)
const displayed = computed(() =>
  mode.value === 'day' ? timetable.value.filter((slot) => slot.weekday === day.value) : timetable.value,
)
const distribution = computed(() => {
  const bins = [0, 0, 0, 0, 0]
  for (const row of state.value?.items || []) {
    const score = Number(row.score)
    const index = score < 60 ? 0 : score < 70 ? 1 : score < 80 ? 2 : score < 90 ? 3 : 4
    bins[index] = (bins[index] || 0) + 1
  }
  return bins
})
const trendChart = computed(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 40, right: 22, top: 25, bottom: 46 },
  xAxis: {
    type: 'category',
    data: (state.value?.trend || []).map((item: Row) => item.name),
    axisLabel: { overflow: 'truncate', width: 135 },
  },
  yAxis: { type: 'value', min: 0, max: 100 },
  series: [
    {
      type: 'line',
      data: (state.value?.trend || []).map((item: Row) => item.average),
      smooth: true,
      areaStyle: { opacity: 0.08 },
    },
  ],
}))
const scoreChart = computed(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 40, right: 18, top: 20, bottom: 42 },
  xAxis: { type: 'category', data: ['<60', '60–69', '70–79', '80–89', '90–100'] },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    { type: 'bar', data: distribution.value, barMaxWidth: 36, itemStyle: { borderRadius: [6, 6, 0, 0] } },
  ],
}))
async function load() {
  busy.value = true
  error.value = ''
  try {
    if (view === 'enrollments') history.value = await get<Page>('/student/enrollments', { page: page.value })
    if (view === 'grades') state.value = await get('/student/grades', { semester: semester.value })
    if (view === 'timetable')
      timetable.value = await get<Row[]>('/student/timetable', { semester: semester.value, week: week.value })
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
function weekOfCurrentSemester() {
  const raw = selectedSemester.value?.start_date
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Shanghai', dateStyle: 'short' }).format(
    new Date(),
  )
  return raw
    ? Math.max(
        1,
        Math.min(maxWeek.value, Math.floor((Date.parse(today) - Date.parse(raw)) / 604800000) + 1 || 1),
      )
    : 1
}
onMounted(async () => {
  if (view !== 'enrollments')
    try {
      lookups.value = await get('/lookups')
    } catch {
      /* 主数据请求会报告错误 */
    }
  if (view === 'timetable') {
    week.value = weekOfCurrentSemester()
    day.value =
      Number(
        new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Shanghai', weekday: 'short' })
          .format(new Date())
          .replace(/.*/, (match) =>
            String(['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].indexOf(match) + 1),
          ),
      ) || 1
  }
  await load()
})
function setWeek(value: number) {
  week.value = Math.max(1, Math.min(maxWeek.value, value))
  void load()
}
async function change(row: Row) {
  const action = row.status === 'waiting' ? 'cancel' : 'drop'
  if (
    (await confirmed(action === 'drop' ? '确认退课' : '取消候补', `确认处理《${row.name}》？`)) &&
    (await perform(() => api.post(`/offerings/${row.offering_id}/enrollment/${action}`), '已更新选课结果'))
  )
    await load()
}
function printSchedule() {
  exporting.value = true
  window.setTimeout(() => {
    window.print()
    exporting.value = false
  }, 50)
}
</script>
<template>
  <div>
    <div class="page-heading" :class="{ 'enrollment-banner enrollment-record-heading': view === 'enrollments' }">
      <div>
        <h1>{{ route.meta.title }}</h1>
        <p>
          {{
            view === 'timetable'
              ? '按教学周查看课程的时间、教师和教室。'
              : view === 'grades'
                ? '查询已发布成绩、学分与加权绩点。'
                : '查看已选课程、候补队列与历史记录。'
          }}
        </p>
      </div>
      <div v-if="view !== 'enrollments'" class="inline-actions">
        <button
          v-if="view === 'timetable'"
          class="btn btn-outline"
          :disabled="exporting"
          @click="printSchedule"
        >
          <Printer :size="17" /> 打印</button
        ><button
          class="btn btn-outline"
          @click="download(`/student/${view}`, { semester, week: view === 'timetable' ? week : undefined })"
        >
          <ArrowDownToLine :size="17" /> 导出 CSV
        </button>
      </div>
    </div>
    <div v-if="view === 'timetable' || view === 'grades'" class="card toolbar">
      <el-select
        v-model="semester"
        clearable
        style="max-width: 235px"
        :placeholder="view === 'grades' ? '全部学期' : '当前学期'"
        aria-label="学期"
        @change="view === 'timetable' ? setWeek(1) : load()"
        ><el-option
          v-for="item in lookups.semesters"
          :key="item.id"
          :label="item.name"
          :value="item.id" /></el-select
      ><template v-if="view === 'timetable'"
        ><div class="week-controls">
          <button class="icon-btn" :disabled="week <= 1" aria-label="上一周" @click="setWeek(week - 1)">
            <ChevronLeft :size="19" /></button
          ><el-select :model-value="week" style="width: 112px" aria-label="教学周" @change="setWeek"
            ><el-option v-for="i in maxWeek" :key="i" :label="`第 ${i} 周`" :value="i" /></el-select
          ><button
            class="icon-btn"
            :disabled="week >= maxWeek"
            aria-label="下一周"
            @click="setWeek(week + 1)"
          >
            <ChevronRight :size="19" />
          </button>
        </div>
        <el-radio-group v-model="mode"
          ><el-radio-button value="week">周课表</el-radio-button
          ><el-radio-button value="day">日课表</el-radio-button></el-radio-group
        ><el-select v-if="mode === 'day'" v-model="day" style="width: 100px" aria-label="星期"
          ><el-option
            v-for="(label, i) in weekDays"
            :key="label"
            :label="label"
            :value="i + 1" /></el-select></template
      ><button v-if="view === 'grades'" class="btn btn-text" @click="explanation = true">GPA 计算说明</button>
    </div>
    <StateView :loading="busy" :error="error" @retry="load">
      <template v-if="view === 'enrollments'"
        ><div class="card table-panel enrollment-records">
          <el-table :data="history.items" empty-text="暂无选课记录" stripe
            ><el-table-column label="课程" min-width="160"
              ><template #default="{ row }"
                ><RouterLink class="text-link" :to="`/courses/${row.offering_id}`">{{ row.name }}</RouterLink
                ><small class="table-muted">{{ row.code }} · {{ row.teacher_name }}</small></template
              ></el-table-column
            ><el-table-column prop="semester_name" label="学期" min-width="175" /><el-table-column
              prop="credits"
              label="学分"
              width="65"
            /><el-table-column label="结果" min-width="115"
              ><template #default="{ row }"
                ><span
                  class="status-chip"
                  :class="row.status === 'enrolled' ? 'mint' : row.status === 'waiting' ? 'amber' : 'neutral'"
                  >{{ statusNames[row.status] }}</span
                ><small v-if="row.position" class="table-muted">排队第 {{ row.position }} 位</small></template
              ></el-table-column
            ><el-table-column label="时间" width="110"
              ><template #default="{ row }">{{ cnDate(row.time, true) }}</template></el-table-column
            ><el-table-column label="操作" width="105"
              ><template #default="{ row }"
                ><button
                  v-if="row.status === 'waiting' || (row.status === 'enrolled' && row.is_current && row.open)"
                  class="btn btn-text"
                  @click="change(row)"
                >
                  {{ row.status === 'waiting' ? '取消候补' : '退选' }}
                </button></template
              ></el-table-column
            ></el-table
          >
          <div v-if="history.total > 20" class="pagination">
            <el-pagination
              v-model:current-page="page"
              layout="prev, pager, next"
              :total="history.total"
              :page-size="20"
              @current-change="load"
            />
          </div></div
      ></template>
      <template v-if="view === 'timetable'"
        ><div v-if="mode === 'week'" class="card timetable-wrap">
          <div
            class="timetable-grid"
            :style="{ gridTemplateRows: `42px repeat(${lookups.periods?.length || 10},65px)` }"
          >
            <div class="time-cell time-head"><CalendarDays :size="16" /></div>
            <div v-for="label in weekDays" :key="label" class="time-cell time-head">{{ label }}</div>
            <template v-for="period in lookups.periods" :key="period.id"
              ><div class="time-cell time-label" :style="{ gridRow: period.id + 1 }">
                <strong>第 {{ period.id }} 节</strong><small>{{ period.starts_at.slice(0, 5) }}</small>
              </div>
              <div
                v-for="n in 7"
                :key="n"
                class="time-cell slot-cell"
                :style="{ gridRow: period.id + 1, gridColumn: n + 1 }"
              ></div></template
            ><RouterLink
              v-for="slot in timetable"
              :key="slot.id"
              class="timetable-item"
              :class="courseColor(slot.offering_id)"
              :style="{
                gridColumn: slot.weekday + 1,
                gridRow: `${slot.start_period + 1} / ${slot.end_period + 2}`,
              }"
              :to="`/courses/${slot.offering_id}`"
              ><strong>{{ slot.name }}</strong
              ><span>{{ slot.teacher_name }}</span
              ><span>{{ slot.room }}</span
              ><small>{{ slot.starts_at.slice(0, 5) }}–{{ slot.ends_at.slice(0, 5) }}</small></RouterLink
            >
          </div>
        </div>
        <div v-if="mode === 'day'" class="card panel stack">
          <h2>{{ weekDays[day - 1] }}</h2>
          <p v-if="!displayed.length" class="muted">当天没有课程安排</p>
          <RouterLink
            v-for="slot in displayed"
            :key="slot.id"
            class="daily-row"
            :class="courseColor(slot.offering_id)"
            :to="`/courses/${slot.offering_id}`"
            ><strong>{{ slot.name }}</strong
            ><span
              ><Clock3 :size="15" /> {{ slot.starts_at.slice(0, 5) }}–{{ slot.ends_at.slice(0, 5) }} ·
              {{ slot.teacher_name }}</span
            ><span><MapPin :size="15" /> {{ slot.room }}</span></RouterLink
          >
        </div></template
      >
      <template v-if="view === 'grades' && state"
        ><div class="metric-grid three">
          <div
            v-for="entry in [
              { label: '加权平均分', value: state.average },
              { label: '加权 GPA', value: state.gpa },
              { label: '已发布成绩学分', value: state.credits },
            ]"
            :key="entry.label"
            class="card metric"
          >
            <span class="metric-icon indigo"><TrendingUp :size="19" /></span
            ><span class="metric-label">{{ entry.label }}</span
            ><strong>{{ entry.value ?? '—' }}</strong>
          </div>
        </div>
        <div class="home-columns">
          <section class="card panel">
            <h2>学期成绩趋势</h2>
            <ChartBox :option="trendChart" label="学期成绩趋势折线图" />
          </section>
          <section class="card panel">
            <h2>成绩分布</h2>
            <ChartBox :option="scoreChart" label="成绩分布柱状图" />
          </section>
        </div>
        <div class="card table-panel">
          <el-table :data="state.items" empty-text="暂无已发布成绩"
            ><el-table-column prop="code" label="课程编号" min-width="100" /><el-table-column
              prop="name"
              label="课程名称"
              min-width="150" /><el-table-column
              prop="semester_name"
              label="学期"
              min-width="180" /><el-table-column prop="credits" label="学分" width="75" /><el-table-column
              prop="score"
              label="成绩"
              width="75" /><el-table-column prop="gpa" label="绩点" width="75"
          /></el-table></div
      ></template>
    </StateView>
    <el-dialog v-model="explanation" title="GPA 计算说明" width="min(92vw, 560px)"
      ><p>
        加权 GPA = ∑（课程绩点 × 学分）÷
        ∑学分。加权平均分使用原始分数替代课程绩点。只计入已发布的成绩，未及格课程也计入分母。
      </p>
      <div class="gpa-rules">
        <div v-for="item in state?.scale" :key="item[0]">
          ≥ {{ item[0] }} 分 <strong>{{ Number(item[1]).toFixed(1) }}</strong>
        </div>
      </div></el-dialog
    >
  </div>
</template>
