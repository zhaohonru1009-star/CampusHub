<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowDownToLine, Database, FileUp, Plus, Search, Settings2 } from 'lucide-vue-next'
import {
  api,
  cnDate,
  confirmed,
  download,
  errorText,
  get,
  operationName,
  perform,
  roleNames,
  statusNames,
  upload,
  type Page,
  type Role,
  type Row,
} from '../api'
import { catalogFields, catalogNames, type Field } from '../adminFields'
import StateView from '../components/StateView.vue'
const route = useRoute()
const view = String(route.meta.view)
const tabs: Record<string, string[]> = {
  reference: [
    'departments',
    'majors',
    'classes',
    'academic_years',
    'semesters',
    'buildings',
    'classrooms',
    'periods',
  ],
  courses: ['courses'],
  offerings: ['course_offerings', 'schedules'],
  system: ['database', 'operations', 'logins', 'exceptions'],
}
const systemNames: Record<string, string> = {
  database: '运行与参数',
  operations: '操作审计',
  logins: '登录日志',
  exceptions: '异常选课',
}
const table = ref(tabs[view]?.[0] || '')
const options = ref<Record<string, Row[]>>({})
const records = ref<Page>({ items: [], total: 0 })
const status = ref('all')
const role = ref<Role>()
const enabled = ref<boolean>()
const dep = ref<number>()
const semester = ref<number>()
const q = ref('')
const page = ref(1)
const busy = ref(true)
const working = ref(false)
const error = ref('')
const panel = ref<Row>()
const date = ref('')
const form = ref<Row>({})
const dialog = ref('')
const edited = ref<Row>()
const fileInput = ref<HTMLInputElement>()
const chosen = ref<Row>()
const isCatalog = computed(() => ['reference', 'courses', 'offerings'].includes(view))
const allowImport = ['users', 'courses'].includes(view)
const fields = computed<Field[]>(() => {
  const entries = catalogFields[table.value] || []
  return table.value === 'periods' && !edited.value
    ? [{ key: 'id', label: '节次编号（1–24）', type: 'number', required: true }, ...entries]
    : entries
})
const displayedFields = computed(() =>
  (catalogFields[table.value] || [])
    .filter((field) => field.type !== 'textarea' && field.type !== 'multiple')
    .slice(0, 6),
)
const accountRole = computed(() => String(edited.value?.role || form.value.role || 'student'))
const pendingFields = computed(() => ({
  q: q.value,
  role: role.value,
  enabled: enabled.value,
  department: dep.value,
  semester: semester.value,
  status: status.value,
  page: page.value,
}))
const display = (field: Field, value: unknown) =>
  field.type === 'boolean'
    ? value
      ? '是'
      : '否'
    : field.options
      ? options.value[field.options]?.find((item) => item.id === value)?.label || value || '—'
      : typeof value === 'string' && field.type === 'datetime-local'
        ? cnDate(value, true)
        : (value ?? '—')
let loadId = 0
async function load() {
  const id = ++loadId
  busy.value = true
  error.value = ''
  try {
    if (view === 'system' && table.value === 'database') {
      const data = await get('/admin/system')
      if (id === loadId) {
        panel.value = data
        date.value = new Date().toLocaleString('zh-CN')
      }
    } else if (view === 'announcements') {
      const data = await get<Row[]>('/announcements')
      if (id === loadId) {
        const items = data.filter((item) => !item.offering_id)
        records.value = { items, total: items.length }
      }
    } else {
      const endpoint = isCatalog.value
        ? `/admin/catalog/${table.value}`
        : view === 'system'
          ? `/admin/logs/${table.value}`
          : `/admin/${view}`
      const data = await get<Page>(endpoint, pendingFields.value)
      if (id === loadId) records.value = data
    }
  } catch (e) {
    if (id === loadId) error.value = errorText(e)
  } finally {
    if (id === loadId) busy.value = false
  }
}
async function reloadOptions() {
  options.value = await get<Record<string, Row[]>>('/admin/options')
}
onMounted(async () => {
  void load()
  try {
    await reloadOptions()
  } catch {
    /* 业务请求独立显示状态 */
  }
})
function filter() {
  page.value = 1
  void load()
}
function selectTab(key: string) {
  table.value = key
  q.value = ''
  filter()
}
function open(which: string, row?: Row) {
  edited.value = row
  chosen.value = undefined
  dialog.value = which
  if (which === 'catalog')
    form.value = Object.fromEntries(
      fields.value.map((field) => {
        let value = row?.[field.key]
        if (field.type === 'datetime-local' && value) value = String(value).slice(0, 16)
        if (field.type === 'number' && value != null) value = Number(value)
        return [
          field.key,
          value ??
            (field.type === 'boolean' ? false : field.type === 'multiple' ? [] : field.required ? '' : null),
        ]
      }),
    )
  else if (which === 'user')
    form.value = row
      ? {
          name: row.name,
          email: row.email,
          enabled: row.enabled,
          eligible: row.eligible ?? true,
          class_id: row.class_id,
          department_id: row.teacher_department_id,
        }
      : {
          role: 'student',
          username: '',
          name: '',
          number: '',
          password: '',
          department_id: null,
          class_id: null,
          email: null,
        }
  else if (which === 'role') form.value = { role: row?.role, number: '', class_id: null, department_id: null }
  else if (which === 'password') form.value = { password: '' }
  else if (which === 'announcement') form.value = { title: row?.title || '', body: row?.body || '' }
  else if (which === 'settings')
    form.value = {
      graduation_credits: panel.value?.settings.graduation_credits,
      gpa_scale: JSON.stringify(panel.value?.settings.gpa_scale, null, 2),
    }
  else if (which === 'adjust')
    form.value = {
      offering_id: row?.offering_id || null,
      student_id: row?.student_id || null,
      action: row?.status === 'waiting' ? 'cancel' : row?.status === 'enrolled' ? 'drop' : 'add',
    }
}
async function operate(callback: () => Promise<unknown>, message: string, refresh = false) {
  if (working.value) return false
  working.value = true
  const ok = await perform(callback, message)
  if (ok) {
    dialog.value = ''
    if (refresh)
      try {
        await reloadOptions()
      } catch {
        /* 表格仍可以刷新 */
      }
    await load()
  }
  working.value = false
  return ok
}
async function submit() {
  const id = edited.value?.id
  const body = { ...form.value }
  switch (dialog.value) {
    case 'catalog':
      for (const field of fields.value)
        if (field.type === 'datetime-local' && body[field.key])
          body[field.key] = `${body[field.key]}:00+08:00`
      await operate(
        () =>
          id
            ? api.put(`/admin/catalog/${table.value}/${id}`, body)
            : api.post(`/admin/catalog/${table.value}`, body),
        '教务数据已保存',
        true,
      )
      break
    case 'user':
      await operate(
        () => (id ? api.patch(`/admin/users/${id}`, body) : api.post('/admin/users', body)),
        '账号资料已保存',
        true,
      )
      break
    case 'role':
      if (await confirmed('变更账号角色', '保存后该账号需要重新登录。'))
        await operate(() => api.put(`/admin/users/${id}/role`, body), '账号角色已更新', true)
      break
    case 'password':
      await operate(() => api.post(`/admin/users/${id}/reset-password`, body), '已重置密码')
      break
    case 'announcement':
      await operate(
        () => (id ? api.patch(`/admin/announcements/${id}`, body) : api.post('/admin/announcements', body)),
        '公告已保存',
      )
      break
    case 'adjust':
      await operate(
        () => api.post(`/admin/enrollments/${body.offering_id}/${body.student_id}/${body.action}`),
        '选课记录已处理',
      )
      break
    case 'settings':
      try {
        body.gpa_scale = JSON.parse(body.gpa_scale)
        await operate(() => api.put('/admin/system/settings', body), '系统参数已更新')
      } catch {
        await perform(async () => {
          throw new Error('invalid JSON')
        })
      }
      break
  }
}
async function remove(row: Row) {
  const archive = table.value === 'courses' && isCatalog.value
  if (
    await confirmed(
      archive ? '归档课程' : '删除记录',
      `确认${archive ? '归档' : '删除'}「${row.label || row.title}」？`,
    )
  )
    await operate(
      () =>
        api.delete(
          isCatalog.value ? `/admin/catalog/${table.value}/${row.id}` : `/admin/announcements/${row.id}`,
        ),
      archive ? '课程已归档' : '记录已删除',
      isCatalog.value,
    )
}
async function fileChanged(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) chosen.value = { file }
  target.value = ''
}
async function runImport() {
  if (chosen.value && (await confirmed('确认导入', '导入将作为一个事务保存，请检查表格内容。')))
    await operate(() => upload(`/admin/${view}/import`, chosen.value?.file), '已导入数据', true)
}
async function promote(row: Row) {
  await operate(() => api.post(`/admin/waitlists/${row.offering_id}/promote`), '已检查候补队列')
}
const title = computed(() => String(route.meta.title))
</script>
<template>
  <div class="admin-work">
    <div class="page-heading">
      <div>
        <h1>{{ title }}</h1>
        <p>
          {{
            {
              users: '管理学生、教师与管理员账号。',
              reference: '维护学院、学期和教学场所等基础数据。',
              courses: '维护课程性质、学分、适用专业与先修关系。',
              offerings: '开设教学班，管理容量、教师和教室安排。',
              enrollments: '检索选课历史和候补名单，处理特殊选课申请。',
              announcements: '向全校用户发布教务公告。',
              system: '查看 PostgreSQL 状态、审计和备份记录。',
            }[view]
          }}
        </p>
      </div>
      <div class="inline-actions">
        <button v-if="allowImport" class="btn btn-outline" @click="open('import')">
          <FileUp :size="16" /> 批量导入</button
        ><button
          v-if="view !== 'system'"
          class="btn btn-primary"
          @click="
            open(
              isCatalog
                ? 'catalog'
                : view === 'users'
                  ? 'user'
                  : view === 'enrollments'
                    ? 'adjust'
                    : 'announcement',
            )
          "
        >
          <Plus :size="17" />{{
            isCatalog
              ? `新增${catalogNames[table]}`
              : view === 'users'
                ? '新增账号'
                : view === 'enrollments'
                  ? '调整选课'
                  : '发布公告'
          }}
        </button>
      </div>
    </div>
    <nav v-if="(tabs[view]?.length || 0) > 1" class="tab-bar" aria-label="管理分类">
      <button v-for="key in tabs[view]" :key="key" :class="{ active: key === table }" @click="selectTab(key)">
        {{ catalogNames[key] || systemNames[key] }}
      </button>
    </nav>
    <form
      v-if="isCatalog || view === 'users' || view === 'enrollments'"
      class="card toolbar"
      @submit.prevent="filter"
    >
      <el-input
        v-model="q"
        clearable
        :placeholder="
          view === 'users'
            ? '姓名、用户名、学号或工号'
            : view === 'enrollments'
              ? '课程、姓名或学号'
              : '搜索编号或名称'
        "
        style="max-width: 285px"
      /><el-select
        v-if="view === 'users'"
        v-model="role"
        clearable
        style="max-width: 123px"
        placeholder="所有角色"
        @change="filter"
        ><el-option v-for="(label, key) in roleNames" :key="key" :value="key" :label="label" /></el-select
      ><el-select
        v-if="view === 'users'"
        v-model="enabled"
        clearable
        style="max-width: 115px"
        placeholder="账号状态"
        @change="filter"
        ><el-option :value="true" label="已启用" /><el-option :value="false" label="已停用" /></el-select
      ><el-select
        v-if="view === 'users'"
        v-model="dep"
        clearable
        style="max-width: 170px"
        placeholder="全部学院"
        @change="filter"
        ><el-option
          v-for="item in options.departments"
          :key="item.id"
          :value="item.id"
          :label="item.label" /></el-select
      ><el-select
        v-if="view === 'enrollments'"
        v-model="status"
        style="max-width: 140px"
        placeholder="筛选状态"
        @change="filter"
        ><el-option label="所有结果" value="all" /><el-option
          v-for="(label, key) in statusNames"
          :key="key"
          :label="label"
          :value="key" /></el-select
      ><el-select
        v-if="view === 'enrollments'"
        v-model="semester"
        clearable
        style="max-width: 210px"
        placeholder="全部学期"
        @change="filter"
        ><el-option
          v-for="item in options.semesters"
          :key="item.id"
          :value="item.id"
          :label="item.label" /></el-select
      ><button class="btn btn-outline"><Search :size="16" /> 搜索</button
      ><button
        v-if="['users', 'enrollments'].includes(view)"
        type="button"
        class="btn btn-outline"
        @click="download(`/admin/${view}`, pendingFields)"
      >
        <ArrowDownToLine :size="16" /> 导出数据
      </button>
    </form>
    <StateView :loading="busy" :error="error" @retry="load">
      <template v-if="view === 'system' && table === 'database' && panel"
        ><div class="metric-grid three">
          <div
            v-for="item in [
              { label: 'PostgreSQL 版本', value: panel.database.version },
              { label: '数据库大小', value: `${(panel.database.size / 1048576).toFixed(1)} MB` },
              { label: '当前数据库连接', value: panel.database.connections },
            ]"
            :key="item.label"
            class="card metric"
          >
            <span class="metric-icon indigo"><Database :size="18" /></span
            ><span class="metric-label">{{ item.label }}</span
            ><strong>{{ item.value }}</strong>
          </div>
        </div>
        <div class="home-columns">
          <section class="card panel stack">
            <h2>系统参数</h2>
            <p class="muted">业务表与迁移表 {{ panel.database.tables }} 张 · {{ date }}</p>
            <p>毕业目标学分 {{ panel.settings.graduation_credits }}</p>
            <button class="btn btn-outline" @click="open('settings')">
              <Settings2 :size="16" /> 修改学分与 GPA 参数
            </button>
          </section>
          <section class="card panel">
            <h2>数据库备份</h2>
            <el-table :data="panel.backups" empty-text="暂无备份记录"
              ><el-table-column prop="filename" label="文件" min-width="145" /><el-table-column
                label="时间"
                min-width="105"
                ><template #default="{ row }">{{ cnDate(row.created_at, true) }}</template></el-table-column
              ><el-table-column label="大小" min-width="80"
                ><template #default="{ row }"
                  >{{ (row.size_bytes / 1024).toFixed(1) }} KB</template
                ></el-table-column
              ></el-table
            >
          </section>
        </div></template
      >
      <div v-else class="card table-panel">
        <el-table :data="records.items" empty-text="暂无符合条件的记录" stripe :key="table || view">
          <template v-if="isCatalog"
            ><el-table-column prop="id" label="ID" width="65" /><el-table-column
              v-for="field in displayedFields"
              :key="field.key"
              :label="field.label"
              min-width="110"
              ><template #default="{ row }">{{ display(field, row[field.key]) }}</template></el-table-column
            ><el-table-column label="操作" width="130"
              ><template #default="{ row }"
                ><button class="btn btn-text" @click="open('catalog', row)">编辑</button
                ><button v-if="!row.archived" class="btn btn-text danger" @click="remove(row)">
                  {{ table === 'courses' ? '归档' : '删除' }}
                </button></template
              ></el-table-column
            ></template
          >
          <template v-else-if="view === 'users'"
            ><el-table-column prop="name" label="姓名" min-width="100" /><el-table-column
              prop="username"
              label="用户名"
              min-width="115"
            /><el-table-column label="角色" min-width="93"
              ><template #default="{ row }"
                ><span class="status-chip indigo">{{ roleNames[row.role as Role] }}</span></template
              ></el-table-column
            ><el-table-column prop="department_name" label="学院" min-width="145" /><el-table-column
              label="状态"
              width="92"
              ><template #default="{ row }"
                ><span class="status-chip" :class="row.enabled ? 'mint' : 'neutral'">{{
                  row.enabled ? '已启用' : '已停用'
                }}</span></template
              ></el-table-column
            ><el-table-column label="操作" width="200"
              ><template #default="{ row }"
                ><button class="btn btn-text" @click="open('user', row)">编辑</button
                ><button class="btn btn-text" @click="open('role', row)">角色</button
                ><button class="btn btn-text" @click="open('password', row)">重置密码</button></template
              ></el-table-column
            ></template
          >
          <template v-else-if="view === 'enrollments'"
            ><el-table-column prop="student_id" label="用户 ID" width="85" /><el-table-column
              prop="student_no"
              label="学号"
              min-width="115"
            /><el-table-column prop="name" label="学生" min-width="90" /><el-table-column
              prop="course"
              label="课程"
              min-width="140"
            /><el-table-column prop="semester_name" label="学期" min-width="140" /><el-table-column
              label="状态"
              width="95"
              ><template #default="{ row }"
                ><span class="status-chip" :class="row.status === 'waiting' ? 'amber' : 'indigo'">{{
                  statusNames[row.status]
                }}</span></template
              ></el-table-column
            ><el-table-column label="操作" width="150"
              ><template #default="{ row }"
                ><button class="btn btn-text" @click="open('adjust', row)">调整</button
                ><button v-if="row.status === 'waiting'" class="btn btn-text" @click="promote(row)">
                  递补
                </button></template
              ></el-table-column
            ></template
          >
          <template v-else-if="view === 'announcements'"
            ><el-table-column prop="title" label="标题" min-width="150" /><el-table-column
              prop="author"
              label="发布人"
              min-width="100"
            /><el-table-column label="时间" min-width="110"
              ><template #default="{ row }">{{ cnDate(row.created_at, true) }}</template></el-table-column
            ><el-table-column label="操作" width="155"
              ><template #default="{ row }"
                ><button class="btn btn-text" @click="open('announcement', row)">编辑</button
                ><button class="btn btn-text danger" @click="remove(row)">删除</button></template
              ></el-table-column
            ></template
          >
          <template v-else
            ><el-table-column label="账号" min-width="95"
              ><template #default="{ row }">{{ row.name || '系统 / 未识别' }}</template></el-table-column
            ><el-table-column label="时间" min-width="105"
              ><template #default="{ row }">{{ cnDate(row.created_at, true) }}</template></el-table-column
            ><el-table-column v-if="table === 'logins'" label="结果" min-width="92"
              ><template #default="{ row }">{{ row.success ? '通过' : '拒绝' }}</template></el-table-column
            ><el-table-column v-else label="操作" min-width="150"
              ><template #default="{ row }">{{ operationName(row.action) }}</template></el-table-column
            ><el-table-column v-if="table === 'exceptions'" label="拒绝原因" min-width="200"
              ><template #default="{ row }">{{ row.detail?.reason }}</template></el-table-column
            ><el-table-column v-if="table === 'operations'" prop="entity" label="实体" min-width="150"
          /></template>
        </el-table>
        <div v-if="records.total > 20 && view !== 'announcements'" class="pagination">
          <el-pagination
            v-model:current-page="page"
            layout="prev, pager, next"
            :total="records.total"
            :page-size="20"
            @current-change="load"
          />
        </div>
      </div>
    </StateView>
    <el-dialog
      :model-value="!!dialog"
      :title="
        dialog === 'catalog'
          ? `${edited ? '编辑' : '新增'}${catalogNames[table]}`
          : {
              user: edited ? '编辑账号' : '新增账号',
              password: '重置密码',
              role: '变更账号角色',
              announcement: '编辑全校公告',
              settings: '修改系统参数',
              adjust: '调整选课结果',
              import: '导入 Excel / CSV',
            }[dialog] || ''
      "
      width="min(93vw, 630px)"
      @close="dialog = ''"
    >
      <div v-if="dialog === 'import'" class="form-stack">
        <p>首行使用以下列名。每次最多导入 500 行。</p>
        <code>{{
          view === 'users'
            ? 'username, name, password, role, number, class_id, department_id, email'
            : 'code, name, department_id, kind, credits, description'
        }}</code>
        <p class="muted">
          {{
            view === 'users'
              ? '必填列为 username、name、password、role、number。教师需要学院 ID。'
              : '必填列为 code、name、department_id、kind、credits。'
          }}
        </p>
        <input
          ref="fileInput"
          type="file"
          accept=".xlsx,.csv"
          @change="fileChanged"
          class="visually-hidden"
        /><button class="btn btn-outline" @click="fileInput?.click()">
          <FileUp :size="16" /> {{ chosen?.file.name || '选择表格' }}</button
        ><button class="btn btn-primary" :disabled="!chosen || working" @click="runImport">提交导入</button>
      </div>
      <form v-else class="form-stack" @submit.prevent="submit">
        <div v-if="dialog === 'catalog'" class="form-grid">
          <label
            v-for="field in fields"
            :key="field.key"
            :class="{ wide: field.type === 'textarea' || field.type === 'multiple' }"
            >{{ field.label
            }}<el-switch v-if="field.type === 'boolean'" v-model="form[field.key]" /><el-select
              v-else-if="field.type === 'multiple' || field.type === 'select'"
              v-model="form[field.key]"
              filterable
              :multiple="field.type === 'multiple'"
              :clearable="!field.required"
              :placeholder="`选择${field.label}`"
              ><el-option
                v-for="item in field.options
                  ? options[field.options] || []
                  : (field.choices || []).map((x) => ({ id: x, label: x }))"
                :key="item.id"
                :value="item.id"
                :label="item.label" /></el-select
            ><textarea v-else-if="field.type === 'textarea'" v-model="form[field.key]" rows="4" /><input
              v-else-if="field.type === 'number'"
              type="number"
              step="any"
              v-model.number="form[field.key]"
              :required="field.required" /><input
              v-else
              :type="field.type || 'text'"
              v-model="form[field.key]"
              :required="field.required"
          /></label>
        </div>
        <div v-if="dialog === 'user'" class="form-grid">
          <label v-if="!edited">用户名<input v-model="form.username" required minlength="3" /></label
          ><label>姓名<input v-model="form.name" required maxlength="100" /></label
          ><label v-if="!edited"
            >角色<el-select v-model="form.role"
              ><el-option
                v-for="(label, key) in roleNames"
                :key="key"
                :label="label"
                :value="key" /></el-select></label
          ><label v-if="!edited && accountRole !== 'admin'"
            >{{ accountRole === 'student' ? '学号' : '工号（t + 数字）'
            }}<input v-model="form.number" required /></label
          ><label>邮箱<input v-model="form.email" type="email" maxlength="160" /></label
          ><label v-if="!edited"
            >初始密码<input
              v-model="form.password"
              type="password"
              minlength="10"
              required
              autocomplete="new-password" /></label
          ><label v-if="accountRole === 'student'"
            >行政班<el-select v-model="form.class_id" clearable filterable
              ><el-option
                v-for="item in options.classes"
                :key="item.id"
                :value="item.id"
                :label="item.label" /></el-select></label
          ><label v-if="accountRole === 'teacher'"
            >学院<el-select v-model="form.department_id" filterable
              ><el-option
                v-for="item in options.departments"
                :key="item.id"
                :value="item.id"
                :label="item.label" /></el-select></label
          ><label v-if="edited">启用账号<el-switch v-model="form.enabled" /></label
          ><label v-if="edited && accountRole === 'student'"
            >允许选课<el-switch v-model="form.eligible"
          /></label>
        </div>
        <template v-if="dialog === 'role'"
          ><p class="muted">仅无选课、收藏、候补或授课记录的账号可以变更角色。</p>
          <label
            >角色<el-select v-model="form.role"
              ><el-option
                v-for="(label, key) in roleNames"
                :key="key"
                :label="label"
                :value="key" /></el-select></label
          ><label v-if="form.role !== 'admin' && form.role !== edited?.role"
            >{{ form.role === 'student' ? '学号' : '工号（t + 数字）'
            }}<input v-model="form.number" required /></label
          ><label v-if="form.role === 'student' && form.role !== edited?.role"
            >行政班<el-select v-model="form.class_id" clearable filterable
              ><el-option
                v-for="item in options.classes"
                :key="item.id"
                :value="item.id"
                :label="item.label" /></el-select></label
          ><label v-if="form.role === 'teacher' && form.role !== edited?.role"
            >学院<el-select v-model="form.department_id" filterable
              ><el-option
                v-for="item in options.departments"
                :key="item.id"
                :value="item.id"
                :label="item.label" /></el-select></label
        ></template>
        <label v-if="dialog === 'password'"
          >新密码<input
            v-model="form.password"
            type="password"
            minlength="10"
            required
            autocomplete="new-password"
        /></label>
        <template v-if="dialog === 'announcement'"
          ><label>标题<input v-model="form.title" required maxlength="160" /></label
          ><label>正文<textarea v-model="form.body" rows="6" required maxlength="12000" /></label
        ></template>
        <template v-if="dialog === 'settings'"
          ><label
            >毕业目标学分<input
              v-model.number="form.graduation_credits"
              type="number"
              step="0.5"
              min="0.5"
              max="500"
              required /></label
          ><label
            >GPA 分段（JSON 数组，每项为 [最低分, 绩点]）<textarea
              v-model="form.gpa_scale"
              rows="10"
              required
            /></label
        ></template>
        <template v-if="dialog === 'adjust'"
          ><label
            >教学班<el-select v-model="form.offering_id" filterable
              ><el-option
                v-for="item in options.course_offerings"
                :key="item.id"
                :value="item.id"
                :label="item.label" /></el-select></label
          ><label>学生用户 ID<input v-model.number="form.student_id" type="number" min="1" required /></label
          ><label
            >调整操作<el-select v-model="form.action"
              ><el-option label="选课或加入候补" value="add" /><el-option
                label="退课并检查递补"
                value="drop" /><el-option label="取消候补" value="cancel" /></el-select></label
        ></template>
        <button class="btn btn-primary" :disabled="working">保存</button>
      </form>
    </el-dialog>
  </div>
</template>
