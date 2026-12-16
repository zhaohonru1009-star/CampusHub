<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  ArrowDownToLine,
  BellPlus,
  BookOpen,
  Check,
  FileUp,
  History,
  Save,
  Search,
  Send,
} from 'lucide-vue-next'
import { api, cnDate, confirmed, download, errorText, get, perform, upload, type Row } from '../api'
import ChartBox from '../components/ChartBox.vue'
import StateView from '../components/StateView.vue'
const route = useRoute()
const view = String(route.meta.view)
const gradeActions: Record<string, string> = { INSERT: '新录入', UPDATE: '更新', DELETE: '删除' }
const semester = ref<number>()
const oid = ref<number>()
const lookups = ref<Row>({})
const courses = ref<Row[]>([])
const items = ref<Row[]>([])
const logs = ref<Row[]>([])
const drafts = ref<Record<number, number | undefined>>({})
const q = ref('')
const busy = ref(true)
const working = ref(false)
const error = ref('')
const dialog = ref('')
const fileInput = ref<HTMLInputElement>()
const edited = ref<Row>({})
const form = ref({ title: '', body: '', note: '' })
const offering = computed(() => courses.value.find((row) => row.id === oid.value))
const comparison = computed(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 45, right: 18, top: 22, bottom: 50 },
  xAxis: {
    type: 'category',
    data: items.value.map((row) => `${row.name} ${row.section}`),
    axisLabel: { overflow: 'truncate', width: 120 },
  },
  yAxis: { type: 'value', max: 100 },
  series: [
    {
      type: 'bar',
      data: items.value.map((row) => row.average),
      barMaxWidth: 46,
      itemStyle: { borderRadius: [6, 6, 0, 0] },
    },
  ],
}))
const histogram = computed(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 42, right: 18, top: 22, bottom: 48 },
  xAxis: { type: 'category', data: ['<60', '60–69', '70–79', '80–89', '90–100'] },
  yAxis: { type: 'value', minInterval: 1 },
  series: [
    {
      type: 'bar',
      data: [0, 1, 2, 3, 4].map((i) => items.value.reduce((n, row) => n + Number(row[`b${i}`]), 0)),
      barMaxWidth: 42,
    },
  ],
}))
async function load(reloadClasses = false) {
  busy.value = true
  error.value = ''
  try {
    if (reloadClasses) {
      courses.value = await get<Row[]>('/teacher/offerings', { semester: semester.value })
      if (!courses.value.some((row) => row.id === oid.value)) oid.value = courses.value[0]?.id
    }
    if (view === 'roster' || view === 'grades') {
      items.value = oid.value
        ? await get<Row[]>(`/teacher/offerings/${oid.value}/roster`, { q: q.value })
        : []
      drafts.value = {}
    }
    if (view === 'analysis') items.value = await get<Row[]>('/teacher/analysis', { semester: semester.value })
    if (view === 'announcements') items.value = await get<Row[]>('/teacher/announcements')
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
onMounted(async () => {
  try {
    lookups.value = await get('/lookups')
  } catch {
    /* 下方展示业务请求状态 */
  }
  await load(true)
})
async function transact(callback: () => Promise<unknown>, text: string, reload = false) {
  if (working.value) return false
  working.value = true
  const ok = await perform(callback, text)
  if (ok) await load(reload)
  working.value = false
  return ok
}
async function saveScores() {
  const scores = Object.fromEntries(
    Object.entries(drafts.value).filter(([, value]) => typeof value === 'number'),
  )
  if (!Object.keys(scores).length) return
  await transact(() => api.put(`/teacher/offerings/${oid.value}/grades`, { scores }), '成绩草稿已保存')
}
async function publish() {
  if (
    Object.keys(drafts.value).length &&
    !(await confirmed('当前有未保存分数', '继续将发布已保存的草稿，并放弃当前未保存的分数。'))
  )
    return
  if (await confirmed('发布成绩', '已发布的成绩将向学生公开，并锁定修改。'))
    await transact(() => api.post(`/teacher/offerings/${oid.value}/grades/publish`), '成绩已发布')
}
async function importGrades(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file)
    await transact(() => upload(`/teacher/offerings/${oid.value}/grades/import`, file), '成绩已导入为草稿')
  input.value = ''
}
async function showLogs() {
  await perform(async () => {
    logs.value = await get<Row[]>(`/teacher/offerings/${oid.value}/grade-logs`)
    dialog.value = 'logs'
  }, '已载入成绩日志')
}
function edit(which: string, item: Row = {}) {
  edited.value = item
  form.value = { title: item.title || '', body: item.body || '', note: item.note || '' }
  dialog.value = which
}
async function saveForm() {
  if (dialog.value === 'note') {
    if (
      await transact(
        () => api.patch(`/teacher/offerings/${edited.value.id}`, { note: form.value.note }),
        '教学说明已更新',
        true,
      )
    )
      dialog.value = ''
    return
  }
  const { title, body } = form.value
  const old = edited.value.id
  const endpoint = old ? `/teacher/announcements/${old}` : `/teacher/offerings/${oid.value}/announcements`
  if (
    await transact(
      () => (old ? api.patch(endpoint, { title, body }) : api.post(endpoint, { title, body })),
      old ? '课程通知已更新' : '课程通知已发送',
    )
  )
    dialog.value = ''
}
async function remove(item: Row) {
  if (await confirmed('删除课程通知', `将删除《${item.title}》及对应站内消息。`))
    await transact(() => api.delete(`/teacher/announcements/${item.id}`), '已删除课程通知')
}
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <h1>{{ route.meta.title }}</h1>
        <p>
          {{
            {
              offerings: '查看本人负责的教学班及课堂容量。',
              roster: '搜索和导出教学班学生名单。',
              grades: '录入、导入并发布教学班成绩。',
              analysis: '对比已发布成绩、分布和通过率。',
              announcements: '向本人教学班的学生发送课程通知。',
            }[view]
          }}
        </p>
      </div>
      <button
        v-if="view === 'announcements'"
        class="btn btn-primary"
        :disabled="!oid"
        @click="edit('announcement')"
      >
        <BellPlus :size="17" /> 发布课程通知
      </button>
    </div>
    <div class="card toolbar">
      <el-select
        v-model="semester"
        clearable
        style="max-width: 230px"
        placeholder="当前学期"
        aria-label="学期"
        @change="load(true)"
        ><el-option
          v-for="item in lookups.semesters"
          :key="item.id"
          :value="item.id"
          :label="item.name" /></el-select
      ><el-select
        v-if="['roster', 'grades', 'announcements'].includes(view)"
        v-model="oid"
        placeholder="选择教学班"
        aria-label="教学班"
        style="max-width: 240px"
        @change="load()"
        ><el-option
          v-for="item in courses"
          :key="item.id"
          :value="item.id"
          :label="`${item.name} · ${item.section} 班`"
      /></el-select>
      <form v-if="view === 'roster'" class="inline-actions" @submit.prevent="load()">
        <el-input v-model="q" clearable placeholder="姓名或学号" /><button class="btn btn-outline">
          <Search :size="16" /> 搜索
        </button>
      </form>
      <button
        v-if="view === 'roster' && oid"
        class="btn btn-outline"
        @click="download(`/teacher/offerings/${oid}/roster`, { q })"
      >
        <ArrowDownToLine :size="16" /> 导出名单
      </button>
    </div>
    <StateView :loading="busy" :error="error" @retry="load(true)">
      <div v-if="view === 'offerings'" class="card table-panel">
        <el-table :data="courses" empty-text="该学期暂无教学班"
          ><el-table-column prop="code" label="编号" width="100" /><el-table-column
            label="教学班"
            min-width="165"
            ><template #default="{ row }"
              ><RouterLink class="text-link" :to="`/courses/${row.id}`"
                ><BookOpen :size="15" />{{ row.name }} · {{ row.section }}班</RouterLink
              ></template
            ></el-table-column
          ><el-table-column prop="capacity" label="容量" width="90" /><el-table-column
            prop="enrolled"
            label="已选"
            width="90"
          /><el-table-column prop="waiting" label="候补" width="90" /><el-table-column
            label="操作"
            width="150"
            ><template #default="{ row }"
              ><button class="btn btn-text" @click="edit('note', row)">编辑教学说明</button></template
            ></el-table-column
          ></el-table
        >
      </div>
      <div v-if="view === 'grades' && oid" class="card toolbar">
        <button
          class="btn btn-primary"
          :disabled="working || !Object.keys(drafts).length"
          @click="saveScores"
        >
          <Save :size="16" /> 保存草稿</button
        ><button class="btn btn-outline" :disabled="working" @click="publish">
          <Send :size="16" /> 发布成绩</button
        ><button class="btn btn-outline" :disabled="working" @click="fileInput?.click()">
          <FileUp :size="16" /> 导入 Excel / CSV</button
        ><input
          ref="fileInput"
          class="visually-hidden"
          type="file"
          accept=".xlsx,.csv"
          @change="importGrades"
        /><button class="btn btn-outline" @click="download(`/teacher/offerings/${oid}/roster`)">
          <ArrowDownToLine :size="16" /> 成绩导入表</button
        ><button class="btn btn-outline" @click="showLogs"><History :size="16" /> 修改日志</button>
      </div>
      <div v-if="view === 'grades' || view === 'roster'" class="card table-panel">
        <el-table :data="items" empty-text="暂无已选学生" stripe
          ><el-table-column prop="student_no" label="学号" min-width="125" /><el-table-column
            prop="name"
            label="姓名"
            min-width="95"
          /><el-table-column prop="class_name" label="行政班" min-width="165" /><el-table-column
            prop="email"
            label="邮箱"
            min-width="150"
            v-if="view === 'roster'"
          /><el-table-column label="成绩" width="170" v-if="view === 'grades'"
            ><template #default="{ row }"
              ><strong v-if="row.published_at">{{ row.score }}</strong
              ><el-input-number
                v-else
                :model-value="drafts[row.id] ?? (row.score == null ? undefined : Number(row.score))"
                :min="0"
                :max="100"
                :precision="2"
                :controls="false"
                :aria-label="`${row.name}成绩`"
                @change="
                  (value: number | undefined) => (drafts[row.id] = value)
                " /></template></el-table-column
          ><el-table-column label="状态" width="135" v-if="view === 'grades'"
            ><template #default="{ row }"
              ><span
                class="status-chip"
                :class="row.published_at ? 'mint' : row.score == null ? 'neutral' : 'amber'"
                ><Check v-if="row.published_at" :size="13" />{{
                  row.published_at ? '已发布' : row.score == null ? '待录入' : '草稿'
                }}</span
              ></template
            ></el-table-column
          ></el-table
        >
      </div>
      <template v-if="view === 'analysis'"
        ><div class="home-columns">
          <section class="card panel">
            <h2>教学班平均分对比</h2>
            <ChartBox :option="comparison" label="教学班平均分对比" />
          </section>
          <section class="card panel">
            <h2>成绩分布</h2>
            <ChartBox :option="histogram" label="已发布成绩分布" />
          </section>
        </div>
        <div class="card table-panel">
          <el-table :data="items" empty-text="暂无教学统计"
            ><el-table-column prop="name" label="课程" min-width="145" /><el-table-column
              prop="section"
              label="班号"
              min-width="70"
            /><el-table-column
              v-for="field in [
                { k: 'graded', label: '已发布' },
                { k: 'average', label: '均分' },
                { k: 'highest', label: '最高分' },
                { k: 'lowest', label: '最低分' },
                { k: 'deviation', label: '标准差' },
                { k: 'pass_rate', label: '及格率' },
                { k: 'excellent_rate', label: '优秀率' },
              ]"
              :key="field.k"
              :label="field.label"
              min-width="75"
              ><template #default="{ row }"
                >{{ row[field.k] ?? '—'
                }}{{ field.k.endsWith('rate') && row[field.k] != null ? '%' : '' }}</template
              ></el-table-column
            ></el-table
          >
        </div></template
      >
      <div v-if="view === 'announcements'" class="card table-panel">
        <el-table :data="items" empty-text="尚未发布课程通知"
          ><el-table-column prop="title" label="标题" min-width="150" /><el-table-column
            prop="course"
            label="课程"
            min-width="130"
          /><el-table-column label="发布时间" min-width="110"
            ><template #default="{ row }">{{ cnDate(row.created_at, true) }}</template></el-table-column
          ><el-table-column label="操作" width="150"
            ><template #default="{ row }"
              ><button class="btn btn-text" @click="edit('announcement', row)">编辑</button
              ><button class="btn btn-text danger" @click="remove(row)">删除</button></template
            ></el-table-column
          ></el-table
        >
      </div>
    </StateView>
    <el-dialog
      :model-value="!!dialog"
      :title="
        dialog === 'note'
          ? '编辑教学说明'
          : dialog === 'logs'
            ? '成绩修改日志'
            : edited.id
              ? '编辑课程通知'
              : `发布通知 · ${offering?.name || ''}`
      "
      width="min(92vw, 680px)"
      @close="dialog = ''"
    >
      <el-table v-if="dialog === 'logs'" :data="logs" empty-text="暂无成绩记录"
        ><el-table-column prop="name" label="学生" /><el-table-column
          prop="old_score"
          label="原成绩"
        /><el-table-column prop="new_score" label="新成绩" /><el-table-column label="操作"
          ><template #default="{ row }">{{
            gradeActions[row.action] || row.action
          }}</template></el-table-column
        ><el-table-column label="时间" min-width="115"
          ><template #default="{ row }">{{ cnDate(row.created_at, true) }}</template></el-table-column
        ></el-table
      >
      <form v-else class="form-stack" @submit.prevent="saveForm">
        <label v-if="dialog === 'note'"
          >教学说明<textarea v-model="form.note" rows="6" maxlength="5000" /></label
        ><template v-else
          ><label>标题<input v-model="form.title" required maxlength="160" /></label
          ><label
            >通知正文<textarea v-model="form.body" required rows="6" maxlength="12000" /></label></template
        ><button class="btn btn-primary" :disabled="working">保存</button>
      </form>
    </el-dialog>
  </div>
</template>
