import { describe, expect, it } from 'vitest'
import { cnDate, courseColor, roleNames, statusNames } from './api'

describe('角色和业务展示', () => {
  it('展示三个角色的中文名称', () => {
    expect(Object.values(roleNames)).toEqual(['学生', '教师', '管理员'])
  })
  it('区分候补、递补、退选和拒绝', () => {
    expect(new Set(Object.values(statusNames)).size).toBe(6)
    expect(statusNames.waiting).toBe('候补中')
    expect(statusNames.promoted).toBe('已递补')
  })
  it('给相同课程稳定分配颜色', () => {
    expect(courseColor(1)).toBe(courseColor(7))
    expect(courseColor(1)).not.toBe(courseColor(2))
  })
  it('按北京时间展示跨日通知', () => {
    expect(cnDate('2026-12-01T18:30:00Z', true)).toContain('12/02')
    expect(cnDate('')).toBe('—')
  })
})
