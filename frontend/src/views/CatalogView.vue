<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  CalendarDays,
  Check,
  ChevronRight,
  CirclePlus,
  Clock3,
  Inbox,
  ListChecks,
  MapPin,
  Search,
  SlidersHorizontal,
  Star,
  UserRound,
  X,
} from 'lucide-vue-next'
import { api, cnDate, confirmed, courseColor, errorText, get, perform, weekDays } from '../api'
import { useSession } from '../store'
import StateView from '../components/StateView.vue'
import CourseSeats from '../components/CourseSeats.vue'

interface Offering {
  id: number
  course_id: number
  code: string
  name: string
  section: string
  kind: string
  credits: number | string
  teacher_name: string
  department_name: string
  semester_name: string
  enrollment_start: string
  enrollment_end: string
  is_current: boolean
  favorite: boolean
  selected: boolean
  queued: boolean
  archived: boolean
  enrolled: number
  remaining: number
  capacity: number
  waiting: number
}

interface CatalogItem extends Offering {
  schedule: string | null
}

interface CourseDetail extends Offering {
  description: string
  note: string
  prerequisites: { id: number; code: string; name: string }[]
  schedule: {
    id: number
    weekday: number
    starts_at: string
    ends_at: string
    start_period: number
    end_period: number
    start_week: number
    end_week: number
    room: string
  }[]
}

interface Lookup {
  id: number
  name: string
}

const kinds = ['必修', '选修', '通识']
const orders = ['code', 'remaining', 'popular', 'credits']
const pageSize = 12
const route = useRoute()
const router = useRouter()
const session = useSession()
const isStudent = computed(() => session.user?.role === 'student')
const isDetail = computed(() => Boolean(route.params.id))
const data = ref<{ items: CatalogItem[]; total: number }>({ items: [], total: 0 })
const detail = ref<CourseDetail>()
const lookups = ref<{
  departments: Lookup[]
  majors: (Lookup & { department_id: number })[]
  periods: { id: number }[]
  semesters: (Lookup & { is_current: boolean; enrollment_start: string; enrollment_end: string })[]
}>()
const busy = ref(true)
const saving = ref<number>()
const error = ref('')

function integer(value: unknown, max = Number.MAX_SAFE_INTEGER) {
  const number = Number(value)
  return Number.isInteger(number) && number >= 1 && number <= max ? number : undefined
}

function creditValue(value: unknown) {
  const number = Number(value)
  return Number.isFinite(number) && number >= 0.5 && number <= 20 ? number : undefined
}

const filters = reactive({
  q: '',
  department: undefined as number | undefined,
  major: undefined as number | undefined,
  kind: '',
  credits: undefined as number | undefined,
  weekday: undefined as number | undefined,
  period: undefined as number | undefined,
  available: false,
  favorite: false,
  sort: 'code',
  page: 1,
})
const moreFilters = ref(['major', 'credits', 'weekday', 'period'].some((key) => Boolean(route.query[key])))
const semester = computed(() => lookups.value?.semesters.find((term) => term.is_current))
const majors = computed(() =>
  lookups.value?.majors.filter((major) => !filters.department || major.department_id === filters.department),
)
const extraCount = computed(
  () => [filters.major, filters.credits, filters.weekday, filters.period].filter(Boolean).length,
)
const activeFilters = computed(() =>
  [
    { key: 'q', label: typeof route.query.q === 'string' && route.query.q ? `搜索：${route.query.q}` : '' },
    {
      key: 'department',
      label: lookups.value?.departments.find((item) => item.id === filters.department)?.name,
    },
    { key: 'major', label: lookups.value?.majors.find((item) => item.id === filters.major)?.name },
    { key: 'kind', label: filters.kind },
    { key: 'credits', label: filters.credits ? `${filters.credits} 学分` : '' },
    { key: 'weekday', label: filters.weekday ? weekDays[filters.weekday - 1] : '' },
    { key: 'period', label: filters.period ? `第 ${filters.period} 节` : '' },
    { key: 'available', label: filters.available ? '仅显示有余位' : '' },
  ].filter((item) => item.label),
)

function readFilters() {
  const params = route.query
  filters.q = typeof params.q === 'string' ? params.q.trim().slice(0, 100) : ''
  filters.department = integer(params.department)
  filters.major = integer(params.major)
  filters.kind = typeof params.kind === 'string' && kinds.includes(params.kind) ? params.kind : ''
  filters.credits = creditValue(params.credits)
  filters.weekday = integer(params.weekday, 7)
  filters.period = integer(params.period, 24)
  filters.available = params.available === '1'
  filters.favorite = isStudent.value && params.favorite === '1'
  filters.sort = typeof params.sort === 'string' && orders.includes(params.sort) ? params.sort : 'code'
  filters.page = integer(params.page, 100_000) ?? 1
}

let requestId = 0
async function load() {
  const currentRequest = ++requestId
  busy.value = true
  error.value = ''
  try {
    if (isDetail.value) {
      const result = await get<CourseDetail>(`/offerings/${route.params.id}`)
      if (currentRequest === requestId) detail.value = result
    } else {
      const result = await get<typeof data.value>('/offerings', {
        ...filters,
        kind: filters.kind || undefined,
        size: pageSize,
      })
      if (currentRequest !== requestId) return
      if (!result.items.length && filters.page > 1) {
        await applyFilters(Math.max(1, Math.ceil(result.total / pageSize)))
        return
      }
      data.value = result
    }
  } catch (exception) {
    if (currentRequest === requestId) error.value = errorText(exception)
  } finally {
    if (currentRequest === requestId) busy.value = false
  }
}

async function applyFilters(page = 1) {
  const query: LocationQueryRaw = {
    q: filters.q.trim() || undefined,
    department: integer(filters.department),
    major: integer(filters.major),
    kind: filters.kind || undefined,
    credits: creditValue(filters.credits),
    weekday: integer(filters.weekday, 7),
    period: integer(filters.period, 24),
    available: filters.available ? '1' : undefined,
    favorite: filters.favorite ? '1' : undefined,
    sort: filters.sort === 'code' ? undefined : filters.sort,
    page: page === 1 ? undefined : page,
  }
  const target = { path: '/courses', query }
  if (router.resolve(target).fullPath === route.fullPath) {
    await load()
  } else {
    await router.replace(target)
  }
}

function changeDepartment() {
  filters.major = undefined
  void applyFilters()
}

function showFavorites(value: boolean) {
  if (filters.favorite === value) return
  filters.favorite = value
  void applyFilters()
}

function clearFilter(key?: string) {
  if (key === 'department') {
    filters.department = undefined
    changeDepartment()
    return
  }
  if (key === 'q' || key === 'kind') filters[key] = ''
  else if (key === 'available') filters.available = false
  else if (key === 'major' || key === 'credits' || key === 'weekday' || key === 'period')
    filters[key] = undefined
  else if (!key) {
    filters.q = filters.kind = ''
    filters.department = filters.major = filters.credits = filters.weekday = filters.period = undefined
    filters.available = false
  }
  void applyFilters()
}

watch(
  () => route.query,
  () => {
    if (route.path !== '/courses') return
    readFilters()
    void load()
  },
)

onMounted(async () => {
  if (!isDetail.value) readFilters()
  void load()
  if (isDetail.value) return
  try {
    lookups.value = await get<NonNullable<typeof lookups.value>>('/lookups')
  } catch {
    // The catalog and search can still be used without reference data.
  }
})

function windowStatus(course: Pick<Offering, 'enrollment_start' | 'enrollment_end'>) {
  const now = Date.now()
  if (now < Date.parse(course.enrollment_start)) return '未开放'
  if (now > Date.parse(course.enrollment_end)) return '已结束'
  return '进行中'
}

function isOpen(course: Offering) {
  return course.is_current && !course.archived && windowStatus(course) === '进行中'
}

function courseStatus(course: Offering) {
  if (course.selected) return { text: '已选课程', tone: 'mint' }
  if (course.queued) return { text: '候补中', tone: 'amber' }
  if (!isOpen(course))
    return { text: course.is_current && !course.archived ? windowStatus(course) : '已关闭', tone: 'neutral' }
  return course.remaining > 0 ? { text: '开放选课', tone: 'mint' } : { text: '已满员', tone: 'amber' }
}

function courseLocation(id: number) {
  return { path: `/courses/${id}`, query: route.query }
}

async function toggleFavorite(course: Offering) {
  if (saving.value !== undefined) return
  saving.value = course.id
  const favorite = !course.favorite
  try {
    const updated = await perform(
      () => api.put(`/offerings/${course.id}/favorite`, null, { params: { enabled: favorite } }),
      favorite ? '已收藏课程' : '已取消收藏',
    )
    if (!updated) return
    course.favorite = favorite
    if (filters.favorite && !isDetail.value) await load()
  } finally {
    saving.value = undefined
  }
}

async function enroll(course: Offering, action: 'add' | 'drop' | 'cancel', fromList = false) {
  if (saving.value !== undefined) return
  saving.value = course.id
  const adding = action === 'add'
  const hasSeats = course.remaining > 0
  try {
    if (
      (!adding || fromList) &&
      !(await confirmed(
        adding ? (hasSeats ? '确认选课' : '确认候补') : action === 'drop' ? '确认退选' : '取消候补',
        adding
          ? `提交《${course.name}》第 ${course.section} 教学班的申请？选课结果以提交时的名额和资格为准。`
          : `确认${action === 'drop' ? '退选' : '取消候补'}《${course.name}》第 ${course.section} 教学班？`,
      ))
    )
      return
    const { data: result } = await api.post<{ status: 'enrolled' | 'waiting' | 'dropped' | 'cancelled' }>(
      `/offerings/${course.id}/enrollment/${action}`,
    )
    ElMessage.success(
      { enrolled: '选课成功', waiting: '已加入候补队列', dropped: '已退选', cancelled: '已取消候补' }[
        result.status
      ],
    )
    await load()
  } catch (exception) {
    ElMessage.error(errorText(exception))
  } finally {
    saving.value = undefined
  }
}
</script>

<template>
  <div v-if="!isDetail" class="catalog-page">
    <header class="catalog-hero enrollment-banner">
      <div class="catalog-hero-copy">
        <p v-if="semester" class="hero-semester"><CalendarDays :size="15" /> {{ semester.name }}</p>
        <h1>课程中心</h1>
        <p>按课程、教师或上课时间查找教学班，查看名额并提交选课。</p>
      </div>
      <div v-if="semester" class="enrollment-window">
        <span class="window-indicator" :class="{ 'window-live': windowStatus(semester) === '进行中' }"
          ><Clock3 :size="18"
        /></span>
        <div>
          <strong>选课{{ windowStatus(semester) }}</strong>
          <p>
            {{
              windowStatus(semester) === '未开放'
                ? `开放 ${cnDate(semester.enrollment_start, true)}`
                : `截止 ${cnDate(semester.enrollment_end, true)}`
            }}
          </p>
        </div>
      </div>
    </header>

    <section class="card catalog-controls" aria-label="课程搜索与筛选">
      <div v-if="isStudent" class="catalog-control-heading">
        <div class="catalog-tabs" role="group" aria-label="课程范围">
          <button type="button" :aria-pressed="!filters.favorite" @click="showFavorites(false)">
            <BookOpen :size="15" /> 全部教学班
          </button>
          <button type="button" :aria-pressed="filters.favorite" @click="showFavorites(true)">
            <Star :size="15" /> 我的收藏
          </button>
        </div>
        <RouterLink class="catalog-record-link" to="/student/enrollments"
          ><ListChecks :size="16" /> 我的选课 <ChevronRight :size="14"
        /></RouterLink>
      </div>

      <form class="catalog-search" @submit.prevent="applyFilters()">
        <label class="catalog-search-field">
          <Search :size="18" aria-hidden="true" />
          <input
            v-model="filters.q"
            type="search"
            placeholder="输入课程名称、编号或教师"
            aria-label="搜索课程"
            maxlength="100"
          />
        </label>
        <button class="btn btn-primary" type="submit">搜索</button>
      </form>
      <div class="catalog-filters">
        <el-select
          v-model="filters.department"
          :disabled="!lookups"
          clearable
          filterable
          placeholder="全部学院"
          aria-label="学院"
          @change="changeDepartment"
        >
          <el-option
            v-for="item in lookups?.departments"
            :key="item.id"
            :label="item.name"
            :value="item.id"
          />
        </el-select>
        <el-select
          v-model="filters.kind"
          clearable
          placeholder="课程性质"
          aria-label="课程性质"
          @change="applyFilters()"
        >
          <el-option v-for="kind in kinds" :key="kind" :label="kind" :value="kind" />
        </el-select>
        <label class="seat-filter"
          ><input v-model="filters.available" type="checkbox" @change="applyFilters()" />仅显示有余位</label
        >
        <button
          type="button"
          class="btn btn-outline advanced-toggle"
          :aria-expanded="moreFilters"
          aria-controls="course-extra-filters"
          @click="moreFilters = !moreFilters"
        >
          <SlidersHorizontal :size="16" /> 更多筛选
          <span v-if="extraCount" class="filter-count">{{ extraCount }}</span>
        </button>
      </div>
      <div v-if="moreFilters" id="course-extra-filters" class="catalog-more">
        <label
          >专业<el-select
            v-model="filters.major"
            :disabled="!lookups"
            clearable
            filterable
            placeholder="全部专业"
            aria-label="专业"
            @change="applyFilters()"
          >
            <el-option
              v-for="item in majors"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            /> </el-select
        ></label>
        <label
          >学分<el-input-number
            v-model="filters.credits"
            :min="0.5"
            :max="20"
            :step="0.5"
            :controls="false"
            placeholder="不限"
            aria-label="学分"
            @change="applyFilters()"
        /></label>
        <label
          >星期<el-select
            v-model="filters.weekday"
            clearable
            placeholder="不限"
            aria-label="星期"
            @change="applyFilters()"
          >
            <el-option
              v-for="(day, index) in weekDays"
              :key="day"
              :label="day"
              :value="index + 1"
            /> </el-select
        ></label>
        <label
          >节次<el-select
            v-model="filters.period"
            :disabled="!lookups"
            clearable
            placeholder="不限"
            aria-label="节次"
            @change="applyFilters()"
          >
            <el-option
              v-for="item in lookups?.periods"
              :key="item.id"
              :label="`第 ${item.id} 节`"
              :value="item.id"
            /> </el-select
        ></label>
      </div>
      <div v-if="activeFilters.length" class="filter-chips" aria-label="已应用的筛选">
        <button
          v-for="item in activeFilters"
          :key="item.key"
          class="filter-chip"
          type="button"
          :aria-label="`移除筛选 ${item.label}`"
          @click="clearFilter(item.key)"
        >
          <span>{{ item.label }}</span
          ><X :size="13" />
        </button>
        <button class="btn btn-text" type="button" @click="clearFilter()">清除筛选</button>
      </div>
    </section>

    <section id="course-results" class="catalog-results" aria-label="教学班列表" :aria-busy="busy">
      <div class="result-toolbar">
        <p aria-live="polite">
          <template v-if="busy">正在查找教学班…</template
          ><template v-else-if="!error"
            >共 <strong>{{ data.total }}</strong> 个教学班</template
          >
        </p>
        <label class="course-sort"
          >排序
          <el-select v-model="filters.sort" aria-label="排序" @change="applyFilters()">
            <el-option label="课程编号" value="code" />
            <el-option label="剩余名额" value="remaining" />
            <el-option label="选课热度" value="popular" />
            <el-option label="学分从高到低" value="credits" />
          </el-select>
        </label>
      </div>
      <div v-if="busy" class="offering-grid" aria-hidden="true">
        <div v-for="i in 3" :key="i" class="card course-skeleton"><i></i><i></i><i></i><i></i></div>
      </div>
      <StateView v-else-if="error" :error="error" @retry="load" />
      <div v-else-if="!data.items.length" class="card catalog-empty" role="status">
        <Inbox :size="27" />
        <h2>{{ filters.favorite && !activeFilters.length ? '还没有收藏教学班' : '没有符合条件的教学班' }}</h2>
        <button v-if="activeFilters.length" class="btn btn-outline" type="button" @click="clearFilter()">
          清除筛选
        </button>
        <button
          v-else-if="filters.favorite"
          class="btn btn-outline"
          type="button"
          @click="showFavorites(false)"
        >
          浏览教学班
        </button>
      </div>
      <template v-else>
        <div class="offering-grid">
          <article
            v-for="course in data.items"
            :key="course.id"
            class="card offering-card"
            :class="{ 'course-selected': course.selected }"
          >
            <div class="course-card-top">
              <span class="metric-icon" :class="courseColor(course.course_id)"><BookOpen :size="18" /></span>
              <span class="course-state" :class="courseStatus(course).tone"
                ><i></i>{{ courseStatus(course).text }}</span
              >
              <button
                v-if="isStudent"
                type="button"
                class="icon-btn course-star"
                :class="{ saved: course.favorite }"
                :aria-pressed="course.favorite"
                :aria-label="course.favorite ? '取消收藏' : '收藏课程'"
                :disabled="saving !== undefined"
                @click="toggleFavorite(course)"
              >
                <Star :size="17" />
              </button>
            </div>
            <div class="course-main">
              <p class="course-code">{{ course.code }} <span>·</span> 教学班 {{ course.section }}</p>
              <h2>
                <RouterLink :to="courseLocation(course.id)">{{ course.name }}</RouterLink>
              </h2>
              <div class="course-tags">
                <span class="status-chip indigo">{{ course.kind }}</span
                ><span class="status-chip neutral">{{ course.credits }} 学分</span>
              </div>
            </div>
            <div class="course-meta">
              <p>
                <UserRound :size="15" /><span
                  >{{ course.teacher_name }}<span class="meta-divider">·</span
                  >{{ course.department_name }}</span
                >
              </p>
              <p>
                <CalendarDays :size="15" /><span>{{ course.schedule || '上课时间待公布' }}</span>
              </p>
            </div>
            <CourseSeats
              :enrolled="course.enrolled"
              :capacity="course.capacity"
              :remaining="course.remaining"
            />
            <div class="course-card-actions">
              <RouterLink class="course-details-link" :to="courseLocation(course.id)"
                >课程详情 <ChevronRight :size="16"
              /></RouterLink>
              <button
                v-if="isStudent && isOpen(course) && !course.selected && !course.queued"
                type="button"
                class="btn"
                :class="course.remaining ? 'quick-select' : 'quick-wait'"
                :disabled="saving !== undefined"
                @click="enroll(course, 'add', true)"
              >
                <CirclePlus :size="15" /> {{ course.remaining ? '选课' : '加入候补' }}
              </button>
              <RouterLink
                v-else-if="isStudent && (course.selected || course.queued)"
                to="/student/enrollments"
                class="btn btn-outline"
                >查看选课</RouterLink
              >
            </div>
          </article>
        </div>
        <div v-if="data.total > pageSize" class="pagination catalog-pagination">
          <el-pagination
            :current-page="filters.page"
            background
            layout="prev, pager, next"
            :pager-count="5"
            :page-size="pageSize"
            :total="data.total"
            @update:current-page="applyFilters"
          />
        </div>
      </template>
    </section>
  </div>

  <div v-else class="offering-detail">
    <RouterLink class="back-to-catalog" :to="{ path: '/courses', query: route.query }"
      ><ArrowLeft :size="17" /> 返回课程中心</RouterLink
    >
    <StateView :loading="busy && !detail" :error="detail ? '' : error" @retry="load">
      <template v-if="detail">
        <header class="catalog-hero enrollment-banner detail-hero">
          <div class="detail-hero-icon metric-icon" :class="courseColor(detail.course_id)">
            <BookOpen :size="27" />
          </div>
          <div class="catalog-hero-copy">
            <p class="course-code">{{ detail.code }} <span>·</span> 教学班 {{ detail.section }}</p>
            <h1>{{ detail.name }}</h1>
            <p>{{ detail.semester_name }} <span class="meta-divider">·</span> {{ detail.department_name }}</p>
            <div class="course-tags">
              <span class="status-chip indigo">{{ detail.kind }}</span
              ><span class="status-chip neutral">{{ detail.credits }} 学分</span>
            </div>
          </div>
          <button
            v-if="isStudent"
            class="btn btn-outline detail-favorite"
            type="button"
            :aria-pressed="detail.favorite"
            :disabled="saving !== undefined"
            @click="toggleFavorite(detail)"
          >
            <Star :size="17" :class="{ 'favorite-icon': detail.favorite }" />
            {{ detail.favorite ? '取消收藏' : '收藏课程' }}
          </button>
        </header>
        <p v-if="error" class="detail-error" role="alert">
          选课信息暂未刷新。<button class="btn btn-text" type="button" @click="load">重新加载</button>
        </p>
        <div class="course-detail-grid">
          <div class="detail-content">
            <section class="card course-panel">
              <h2><CalendarDays :size="19" /> 上课安排</h2>
              <div v-for="slot in detail.schedule" :key="slot.id" class="schedule-slot">
                <div class="schedule-day">{{ weekDays[slot.weekday - 1] }}</div>
                <div>
                  <strong>{{ slot.starts_at.slice(0, 5) }}–{{ slot.ends_at.slice(0, 5) }}</strong>
                  <p>
                    第 {{ slot.start_period }}–{{ slot.end_period }} 节 · 第 {{ slot.start_week }}–{{
                      slot.end_week
                    }}
                    周
                  </p>
                </div>
                <span class="schedule-room"><MapPin :size="15" /> {{ slot.room }}</span>
              </div>
              <p v-if="!detail.schedule.length" class="muted">上课安排待公布</p>
            </section>
            <section class="card course-panel">
              <h2><BookOpen :size="19" /> 课程介绍</h2>
              <p class="long-text">{{ detail.description || '暂未填写课程介绍。' }}</p>
              <p v-if="detail.note" class="course-note long-text">{{ detail.note }}</p>
            </section>
            <section class="card course-panel">
              <h2><ListChecks :size="19" /> 先修课程</h2>
              <p v-if="!detail.prerequisites.length" class="muted">无先修要求</p>
              <ul v-else class="prerequisite-list">
                <li v-for="course in detail.prerequisites" :key="course.id">
                  <span class="course-code">{{ course.code }}</span
                  >{{ course.name }}
                </li>
              </ul>
            </section>
          </div>
          <aside class="card course-panel course-enrollment" :aria-busy="busy">
            <div class="detail-enrollment-heading">
              <h2>选课信息</h2>
              <span class="course-state" :class="courseStatus(detail).tone"
                ><i></i>{{ courseStatus(detail).text }}</span
              >
            </div>
            <CourseSeats
              :enrolled="detail.enrolled"
              :capacity="detail.capacity"
              :remaining="detail.remaining"
            />
            <dl class="course-facts">
              <div>
                <dt>任课教师</dt>
                <dd>{{ detail.teacher_name }}</dd>
              </div>
              <div>
                <dt>候补人数</dt>
                <dd>{{ detail.waiting }} 人</dd>
              </div>
              <div>
                <dt>选课开放</dt>
                <dd>{{ cnDate(detail.enrollment_start, true) }}</dd>
              </div>
              <div>
                <dt>选课截止</dt>
                <dd>{{ cnDate(detail.enrollment_end, true) }}</dd>
              </div>
            </dl>
            <div v-if="isStudent" class="detail-action-group">
              <button
                v-if="detail.selected && isOpen(detail)"
                class="btn btn-outline"
                type="button"
                :disabled="saving !== undefined || busy"
                @click="enroll(detail, 'drop')"
              >
                退选课程
              </button>
              <button
                v-else-if="detail.queued"
                class="btn btn-outline"
                type="button"
                :disabled="saving !== undefined || busy"
                @click="enroll(detail, 'cancel')"
              >
                取消候补
              </button>
              <button
                v-else-if="!detail.selected && isOpen(detail)"
                class="btn btn-primary"
                type="button"
                :disabled="saving !== undefined || busy"
                @click="enroll(detail, 'add')"
              >
                <CirclePlus :size="17" /> {{ detail.remaining ? '选择课程' : '加入候补' }}
              </button>
              <RouterLink to="/student/enrollments" class="course-details-link"
                ><Check :size="16" /> 查看选课结果 <ArrowRight :size="16"
              /></RouterLink>
            </div>
          </aside>
        </div>
      </template>
    </StateView>
  </div>
</template>

<style scoped src="./catalog.css"></style>
