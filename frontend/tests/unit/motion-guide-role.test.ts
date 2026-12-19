import { beforeEach, describe, expect, it, vi } from 'vitest'
import { canChangeSettings, canEdit, canSeeCosts } from '@/composables/useRole'

describe('the motion switch', () => {
  beforeEach(() => {
    vi.resetModules()
    localStorage.clear()
    delete document.documentElement.dataset.motion
  })

  it('starts On, sets data-motion and remembers Off', async () => {
    const { applySavedMotion, useMotion } = await import('@/composables/useMotion')
    applySavedMotion()
    expect(document.documentElement.dataset.motion).toBe('on')
    useMotion().toggle()
    expect(document.documentElement.dataset.motion).toBe('off')
    expect(localStorage.getItem('motion')).toBe('off')
  })

  it('starts Off when the device asks for reduced motion', async () => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduce') }))
    const { applySavedMotion, motionAllowed } = await import('@/composables/useMotion')
    applySavedMotion()
    expect(document.documentElement.dataset.motion).toBe('off')
    expect(motionAllowed()).toBe(false)
    vi.unstubAllGlobals()
  })
})

describe('the guide switch', () => {
  beforeEach(() => localStorage.clear())

  it('is On for a new user, and the choice is kept per app', async () => {
    const { useGuide } = await import('@/composables/useGuide')
    const guide = useGuide('app-a')
    expect(guide.isOn.value).toBe(true)
    guide.toggle()
    expect(useGuide('app-a').isOn.value).toBe(false)
    expect(useGuide('app-b').isOn.value).toBe(true)
  })
})

describe('roles', () => {
  it('show rates and costs, and let settings change, to PowerUser and Admin only', () => {
    expect(['reader', 'creator', 'poweruser', 'admin'].filter(r => canSeeCosts(r as never))).toEqual(['poweruser', 'admin'])
    expect(['reader', 'creator', 'poweruser', 'admin'].filter(r => canChangeSettings(r as never))).toEqual(['poweruser', 'admin'])
    expect(canEdit('reader')).toBe(false)
    expect(canEdit('creator')).toBe(true)
  })
})
