import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useSession } from './store'

const auth = () => import('./views/AuthView.vue')
const student = () => import('./views/StudentWork.vue')
const teacher = () => import('./views/TeacherWork.vue')
const admin = () => import('./views/AdminWork.vue')
const account = () => import('./views/AccountView.vue')
const status = () => import('./views/StatusView.vue')
const studentView = () => import('./views/StudentHome.vue')
const catalog = () => import('./views/CatalogView.vue')
const board = () => import('./views/BoardView.vue')
const routes: RouteRecordRaw[] = [
  { path: '/登录', redirect: '/login' },
  { path: '/login', component: auth, meta: { public: true } },
  { path: '/register', component: auth, meta: { public: true } },
  { path: '/403', component: status, meta: { title: '访问受限', code: 403, public: true } },
  {
    path: '/',
    component: () => import('./components/Workspace.vue'),
    children: [
      { path: '', redirect: '/home' },
      { path: 'home', redirect: () => `/${useSession().user?.role || 'student'}` },
      { path: 'student', component: studentView, meta: { title: '概览', role: 'student' } },
      {
        path: 'student/enrollments',
        component: student,
        meta: { title: '我的选课', role: 'student', view: 'enrollments' },
      },
      {
        path: 'student/timetable',
        component: student,
        meta: { title: '我的课表', role: 'student', view: 'timetable' },
      },
      {
        path: 'student/grades',
        component: student,
        meta: { title: '成绩中心', role: 'student', view: 'grades' },
      },
      { path: 'courses', component: catalog, meta: { title: '课程中心' } },
      { path: 'courses/:id', component: catalog, meta: { title: '课程详情' } },
      { path: 'teacher', component: board, meta: { title: '教学工作台', role: 'teacher' } },
      ...[
        ['offerings', '教学课程'],
        ['roster', '学生名单'],
        ['grades', '成绩管理'],
        ['analysis', '教学分析'],
        ['announcements', '课程通知'],
      ].map(([path, title]) => ({
        path: `teacher/${path}`,
        component: teacher,
        meta: { title, view: path, role: 'teacher' },
      })),
      { path: 'admin', component: board, meta: { title: '管理驾驶舱', role: 'admin' } },
      ...[
        ['users', '用户管理'],
        ['reference', '教务基础数据'],
        ['courses', '课程管理'],
        ['offerings', '教学班与排课'],
        ['enrollments', '选课与候补'],
        ['announcements', '全校公告'],
        ['system', '系统管理'],
      ].map(([path, title]) => ({
        path: `admin/${path}`,
        component: admin,
        meta: { title, view: path, role: 'admin' },
      })),
      ...[
        ['profile', '个人中心'],
        ['inbox', '消息中心'],
        ['announcements', '教务公告'],
      ].map(([path, title]) => ({ path, component: account, meta: { title, view: path } })),
    ],
  },
  { path: '/:pathMatch(.*)*', component: status, meta: { title: '页面不存在', code: 404, public: true } },
]
export const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    if (to.path === '/courses' && from.path === '/courses') {
      return to.query.page !== from.query.page && to.query.page ? { el: '#course-results', top: 75 } : false
    }
    return { top: 0 }
  },
})
router.beforeEach(async (to) => {
  const session = useSession()
  await session.check()
  if (to.meta.public)
    return session.user && ['/login', '/register'].includes(to.path) ? `/${session.user.role}` : true
  if (!session.user) return { path: '/login', query: { next: to.fullPath } }
  if (to.meta.role && to.meta.role !== session.user.role) return '/403'
  return true
})
router.afterEach((to) => {
  document.title = `${to.meta.title || '高校教务平台'} · CampusHub`
})
