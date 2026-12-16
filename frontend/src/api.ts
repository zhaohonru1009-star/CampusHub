import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'

export type Row = Record<string, any>
export type Role = 'student' | 'teacher' | 'admin'
export interface User extends Row {
  id: number
  role: Role
  name: string
  username: string
  avatar?: string
}
export interface Page {
  items: Row[]
  total: number
}
export const api = axios.create({ baseURL: '/api', timeout: 35000 })
export const errorText = (error: unknown) =>
  axios.isAxiosError(error)
    ? String(error.response?.data?.detail || '连接失败，请稍后重试')
    : '操作暂未完成，请稍后重试'
export const get = async <T = Row>(path: string, params?: Row) => (await api.get<T>(path, { params })).data
export async function perform(callback: () => Promise<unknown>, message = '保存成功') {
  try {
    await callback()
    ElMessage.success(message)
    return true
  } catch (error) {
    ElMessage.error(errorText(error))
    return false
  }
}
export async function confirmed(title: string, description: string) {
  try {
    await ElMessageBox.confirm(description, title, {
      confirmButtonText: '确认',
      cancelButtonText: '取消',
      type: 'warning',
    })
    return true
  } catch {
    return false
  }
}
export async function upload(path: string, file: File) {
  const data = new FormData()
  data.append('file', file)
  return api.post(path, data)
}
export function download(path: string, options: Row = {}) {
  const params = new URLSearchParams({ export: 'true' })
  for (const [key, value] of Object.entries(options))
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value))
  const anchor = document.createElement('a')
  anchor.href = `/api${path}?${params}`
  anchor.click()
}
export const roleNames: Record<Role, string> = { student: '学生', teacher: '教师', admin: '管理员' }
export const statusNames: Record<string, string> = {
  enrolled: '已选',
  dropped: '已退选',
  waiting: '候补中',
  promoted: '已递补',
  ineligible: '未通过',
  cancelled: '已取消',
}
export const weekDays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
export const cnDate = (value: string, time = false) =>
  value
    ? new Intl.DateTimeFormat('zh-CN', {
        timeZone: 'Asia/Shanghai',
        month: '2-digit',
        day: '2-digit',
        ...(time ? { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' } : {}),
      }).format(new Date(value))
    : '—'
export const courseColor = (id: number) =>
  ['indigo', 'blue', 'mint', 'amber', 'rose', 'purple'][Number(id) % 6]

const operationNames: Record<string, string> = {
  'demo.seed': '初始化演示数据',
  'demo.credentials_rotate': '更新演示凭据',
  'student.register': '注册学生账号',
  'profile.update': '更新个人资料',
  'password.change': '修改密码',
  'user.create': '创建账号',
  'user.update': '修改账号',
  'user.password_reset': '重置密码',
  'user.import': '导入账号',
  'user.role_change': '变更角色',
  'catalog.create': '新增教务数据',
  'catalog.update': '更新教务数据',
  'catalog.delete': '删除教务数据',
  'catalog.archive': '归档课程',
  'course.import': '导入课程',
  'enrollment.add': '选课',
  'enrollment.drop': '退课',
  'enrollment.promote': '候补递补',
  'enrollment.reject': '拒绝选课申请',
  'waitlist.join': '加入候补',
  'waitlist.cancel': '取消候补',
  'waitlist.refill': '检查候补递补',
  'favorite.update': '更新收藏',
  'offering.note': '修改教学说明',
  'announcement.create': '发布公告',
  'announcement.edit': '修改公告',
  'announcement.delete': '删除公告',
  'grade.save': '保存成绩草稿',
  'grade.publish': '发布成绩',
  'settings.update': '修改系统参数',
}
export const operationName = (name: string) => operationNames[name] ?? name
