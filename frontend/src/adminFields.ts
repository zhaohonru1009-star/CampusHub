export type Field = {
  key: string
  label: string
  type?: 'number' | 'boolean' | 'date' | 'datetime-local' | 'time' | 'textarea' | 'select' | 'multiple'
  options?: string
  choices?: string[]
  required?: boolean
}
const text = (key: string, label: string, required = true): Field => ({ key, label, required })
const n = (key: string, label: string): Field => ({ key, label, type: 'number', required: true })
const s = (key: string, label: string, options: string, required = true): Field => ({
  key,
  label,
  type: 'select',
  options,
  required,
})
const b = (key: string, label: string): Field => ({ key, label, type: 'boolean' })
const temporal = (key: string, label: string, type: 'date' | 'datetime-local' | 'time'): Field => ({
  key,
  label,
  type,
  required: true,
})
const base = [text('code', '编号'), text('name', '名称')]
export const catalogFields: Record<string, Field[]> = {
  departments: base,
  majors: [...base, s('department_id', '所属学院', 'departments')],
  classes: [...base, s('major_id', '所属专业', 'majors'), n('intake_year', '入学年份')],
  academic_years: [n('start_year', '学年起始年份')],
  semesters: [
    text('name', '学期名称'),
    s('academic_year_id', '学年', 'academic_years'),
    n('term', '学期序号'),
    temporal('start_date', '开学日期', 'date'),
    temporal('end_date', '结束日期', 'date'),
    n('credit_limit', '选课学分上限'),
    temporal('enrollment_start', '开放时间（北京时间）', 'datetime-local'),
    temporal('enrollment_end', '截止时间（北京时间）', 'datetime-local'),
    b('is_current', '设为当前学期'),
  ],
  buildings: [text('name', '教学楼名称')],
  classrooms: [s('building_id', '教学楼', 'buildings'), text('room', '教室号'), n('capacity', '教室容量')],
  periods: [temporal('starts_at', '开始时间', 'time'), temporal('ends_at', '结束时间', 'time')],
  courses: [
    ...base,
    s('department_id', '开课学院', 'departments'),
    { key: 'kind', label: '课程性质', type: 'select', choices: ['必修', '选修', '通识'], required: true },
    n('credits', '课程学分'),
    { key: 'description', label: '课程简介', type: 'textarea' },
    { key: 'prerequisite_ids', label: '先修课程', type: 'multiple', options: 'courses' },
    { key: 'major_ids', label: '适用专业', type: 'multiple', options: 'majors' },
    b('archived', '归档课程'),
  ],
  course_offerings: [
    s('course_id', '课程', 'courses'),
    s('semester_id', '学期', 'semesters'),
    s('teacher_id', '任课教师', 'teachers'),
    text('section', '班号'),
    n('capacity', '教学班容量'),
    s('eligible_major_id', '限选专业', 'majors', false),
    { key: 'note', label: '教学说明', type: 'textarea' },
  ],
  schedules: [
    s('offering_id', '教学班', 'course_offerings'),
    s('classroom_id', '教室', 'classrooms'),
    n('weekday', '星期（1–7）'),
    s('start_period', '开始节次', 'periods'),
    s('end_period', '结束节次', 'periods'),
    n('start_week', '开始周'),
    n('end_week', '结束周'),
  ],
}
export const catalogNames: Record<string, string> = {
  departments: '学院',
  majors: '专业',
  classes: '行政班',
  academic_years: '学年',
  semesters: '学期',
  buildings: '教学楼',
  classrooms: '教室',
  periods: '节次',
  courses: '课程',
  course_offerings: '教学班',
  schedules: '排课',
}
