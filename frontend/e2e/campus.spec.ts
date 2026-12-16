import { expect, test, type Page } from '@playwright/test'
import { existsSync, mkdirSync, readFileSync } from 'node:fs'

const envFile = existsSync('../.env') ? readFileSync('../.env', 'utf8') : ''
const envPassword = (key: string) =>
  process.env[key] || envFile.match(new RegExp(`^${key}=(.+)$`, 'm'))?.[1]?.trim()
const snapshots = process.env.CAMPUSHUB_SCREENSHOTS || '../docs/screenshots'
mkdirSync(snapshots, { recursive: true })

async function login(page: Page, username: string) {
  const key =
    username === 'admin'
      ? 'DEMO_ADMIN_PASSWORD'
      : username === 'teacher'
        ? 'DEMO_TEACHER_PASSWORD'
        : 'DEMO_PASSWORD'
  const password = process.env.CAMPUSHUB_TEST_PASSWORD || envPassword(key) || envPassword('DEMO_PASSWORD')
  expect(password, '本地 .env 或 CAMPUSHUB_TEST_PASSWORD').toBeTruthy()
  await page.goto('/login')
  await page.getByLabel('账号', { exact: true }).fill(username)
  await page.getByLabel('密码', { exact: true }).fill(password!)
  await page.getByRole('button', { name: '登录', exact: true }).click()
}

function issues(page: Page) {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error' && !/status of (401|403)\b/.test(message.text()))
      errors.push(message.text())
  })
  page.on('response', (response) => {
    if (
      response.url().includes('/api/') &&
      response.status() >= 400 &&
      ![401, 403].includes(response.status())
    )
      errors.push(`${response.status()} ${new URL(response.url()).pathname}`)
  })
  return errors
}

test('学生通过界面登录、查询课程、查看课表与成绩', async ({ page }) => {
  const errors = issues(page)
  await page.goto('/login')
  await expect(page.getByRole('heading', { name: '登录 CampusHub' })).toBeVisible()
  await page.screenshot({ path: `${snapshots}/login.png`, animations: 'disabled' })
  await login(page, 'student')
  await expect(page.getByRole('heading', { name: /你好，林晓彤/ })).toBeVisible()
  await expect(page.getByRole('heading', { name: /学年/ })).toBeVisible()
  await page.screenshot({ path: `${snapshots}/student.png`, animations: 'disabled', fullPage: true })
  await page.getByRole('link', { name: '浏览课程' }).click()
  await expect(page.locator('.offering-card')).toHaveCount(12)
  await page.screenshot({ path: `${snapshots}/catalog.png`, animations: 'disabled', fullPage: true })
  const fullCourse = page.locator('.offering-card').filter({ hasText: '计算机网络' })
  await expect(fullCourse.getByText('已满员')).toBeVisible()
  await fullCourse.getByRole('button', { name: '加入候补' }).click()
  await expect(page.getByRole('dialog')).toContainText('计算机网络')
  await page.getByRole('button', { name: '取消', exact: true }).click()
  await page.getByRole('button', { name: '更多筛选' }).click()
  await expect(page.getByRole('combobox', { name: '节次' })).toBeVisible()
  await page.getByRole('checkbox', { name: '仅显示有余位' }).check()
  await expect(page).toHaveURL(/available=1/)
  await page.getByRole('searchbox', { name: '搜索课程' }).fill('数据库系统原理')
  await page.getByRole('button', { name: '搜索', exact: true }).click()
  await expect(page.locator('.offering-card')).toHaveCount(2)
  await page.getByRole('button', { name: '选课', exact: true }).first().click()
  await expect(page.getByRole('dialog')).toContainText('数据库系统原理')
  await page.getByRole('button', { name: '取消', exact: true }).click()
  await page.getByRole('link', { name: '数据库系统原理', exact: true }).first().click()
  await expect(page.getByRole('heading', { name: '选课信息' })).toBeVisible()
  await page.screenshot({ path: `${snapshots}/catalog-detail.png`, animations: 'disabled', fullPage: true })
  const favorite = page.getByRole('button', { name: /^(取消收藏|收藏课程)$/ })
  const wasSaved = (await favorite.textContent())?.includes('取消收藏')
  await favorite.click()
  await expect(favorite).toHaveText(wasSaved ? /收藏课程/ : /取消收藏/)
  await favorite.click()
  await expect(favorite).toHaveText(wasSaved ? /取消收藏/ : /收藏课程/)
  await page.getByRole('link', { name: '返回课程中心' }).click()
  await expect(page.getByRole('searchbox', { name: '搜索课程' })).toHaveValue('数据库系统原理')
  await expect(page.getByRole('checkbox', { name: '仅显示有余位' })).toBeChecked()
  await page.getByRole('button', { name: '清除筛选', exact: true }).click()
  await expect(page.locator('.offering-card')).toHaveCount(12)
  await page.getByRole('region', { name: '课程搜索与筛选' }).getByRole('link', { name: '我的选课' }).click()
  await expect(page.getByRole('heading', { name: '我的选课' })).toBeVisible()
  await expect(page.getByRole('columnheader', { name: '结果' })).toBeVisible()
  await expect(page.locator('.el-message')).toHaveCount(0)
  await page.screenshot({ path: `${snapshots}/enrollment-history.png`, animations: 'disabled' })
  await page.getByRole('link', { name: '我的课表', exact: true }).click()
  await expect(page.getByRole('heading', { name: '我的课表' })).toBeVisible()
  await expect(page.getByText('周一', { exact: true })).toBeVisible()
  await page.screenshot({ path: `${snapshots}/timetable.png`, animations: 'disabled' })
  await page.getByRole('link', { name: '成绩中心', exact: true }).click()
  await expect(page.getByRole('heading', { name: '成绩分布' })).toBeVisible()
  await page.getByRole('button', { name: 'GPA 计算说明' }).click()
  await expect(page.getByRole('dialog')).toContainText('∑')
  await page.goto('/page-that-does-not-exist')
  await expect(page.getByRole('heading', { name: '页面不存在' })).toBeVisible()
  expect(errors).toEqual([])
})

test('教师名单和成绩界面，以及管理员驾驶舱和用户管理', async ({ browser, baseURL }) => {
  const teacher = await browser.newPage({ baseURL })
  const errors = issues(teacher)
  await login(teacher, 'teacher')
  await expect(teacher.getByRole('heading', { name: '教学工作台' })).toBeVisible()
  await teacher.getByRole('link', { name: '成绩管理', exact: true }).click()
  await expect(teacher.getByRole('button', { name: '导入 Excel / CSV' })).toBeVisible()
  await expect(teacher.getByRole('columnheader', { name: '学号' })).toBeVisible()
  await teacher.screenshot({ path: `${snapshots}/teacher-grades.png`, animations: 'disabled' })
  await teacher.goto('/admin')
  await expect(teacher.getByRole('heading', { name: '访问受限' })).toBeVisible()
  expect(errors).toEqual([])
  await teacher.close()
  const admin = await browser.newPage({ baseURL })
  const adminErrors = issues(admin)
  await login(admin, 'admin')
  await expect(admin.getByRole('heading', { name: '管理驾驶舱' })).toBeVisible()
  await expect(admin.getByRole('heading', { name: '热门课程排行' })).toBeVisible()
  await admin.screenshot({ path: `${snapshots}/admin.png`, animations: 'disabled', fullPage: true })
  await admin.getByRole('link', { name: '用户管理', exact: true }).click()
  await expect(admin.getByRole('columnheader', { name: '用户名' })).toBeVisible()
  await admin.getByRole('link', { name: '课程管理', exact: true }).click()
  await admin.getByRole('button', { name: '新增课程' }).click()
  await expect(admin.getByRole('dialog')).toContainText('课程学分')
  expect(adminErrors).toEqual([])
  await admin.close()
})

test('手机视口的导航、课表与深色模式', async ({ page }) => {
  const errors = issues(page)
  await page.setViewportSize({ width: 390, height: 844 })
  await login(page, 'student')
  await expect(page.getByRole('heading', { name: /你好，林晓彤/ })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await expect(page.getByRole('heading', { name: /学年/ })).toBeVisible()
  await page.screenshot({ path: `${snapshots}/mobile.png`, animations: 'disabled', fullPage: true })
  await page.getByRole('link', { name: '浏览课程' }).click()
  await expect(page.locator('.offering-card')).toHaveCount(12)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.screenshot({ path: `${snapshots}/catalog-mobile.png`, animations: 'disabled' })
  await page.locator('.offering-card').first().getByRole('link', { name: '课程详情' }).click()
  await expect(page.getByRole('heading', { name: '选课信息' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.getByRole('button', { name: '打开菜单' }).click()
  await page.getByRole('link', { name: '我的课表', exact: true }).click()
  await page.getByText('日课表', { exact: true }).click()
  await page.getByRole('button', { name: '切换深色模式' }).click()
  await expect(page.locator('html')).toHaveClass('dark')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.goto('/courses')
  await expect(page.locator('.offering-card')).toHaveCount(12)
  await expect(page.locator('html')).toHaveClass('dark')
  const getCatalogTint = () =>
    page
      .locator('.catalog-hero')
      .evaluate((hero) => getComputedStyle(hero).getPropertyValue('--catalog-tint'))
  const darkTint = await getCatalogTint()
  await page.getByRole('button', { name: '切换浅色模式' }).click()
  expect(await getCatalogTint()).not.toEqual(darkTint)
  expect(errors).toEqual([])
})
