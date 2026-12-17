import type { Page } from '@playwright/test'

export type Rgb = [number, number, number]

export interface Bar {
  kind: 'main' | 'comparison' | 'selected' | 'bad'
  x: number
  y: number
  // How tall the bar was really drawn, in canvas pixels.
  height: number
  // Pixels at the bar's right edge, where an outline would be, as they look on the card.
  edge: Rgb[]
}

export async function token(page: Page, name: string) {
  return page.evaluate(n => getComputedStyle(document.documentElement).getPropertyValue(n).trim(), name)
}

// The build shortens #ffffff to #fff, so both forms come back from the tokens.
export function hexToRgb(hex: string): Rgb {
  const full = hex.length === 4 ? `#${[...hex.slice(1)].map(digit => digit + digit).join('')}` : hex
  return [1, 3, 5].map(i => Number.parseInt(full.slice(i, i + 2), 16)) as Rgb
}

export function asCssRgb(hex: string) {
  return `rgb(${hexToRgb(hex).join(', ')})`
}

// WCAG 2.2's contrast ratio and relative luminance, https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio and
// https://www.w3.org/TR/WCAG22/#dfn-relative-luminance (retrieved 2026-11-11). 0.03928 is the threshold WCAG used
// before May 2021; it now gives 0.04045 and says the change has no practical effect. No 8-bit channel value
// (0 to 255, divided by 255) falls between the two, so the result is the same.
export function contrast(a: Rgb, b: Rgb) {
  const luminance = (color: Rgb) => {
    const [r, g, b] = color.map((value) => {
      const channel = value / 255
      return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
    }) as Rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
  }
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number]
  return (high + 0.05) / (low + 0.05)
}

// Reads the bars from the pixels the chart really drew, left to right, using the tokens' colors. A chart that didn't
// redraw from the tokens returns nothing here.
export async function readBars(page: Page, expected: number): Promise<Bar[]> {
  return page.locator('canvas').evaluate((canvas: HTMLCanvasElement, count) => {
    const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim()
    const rgb = (hex: string) => {
      const full = hex.length === 4 ? `#${[...hex.slice(1)].map(digit => digit + digit).join('')}` : hex
      return [1, 3, 5].map(i => Number.parseInt(full.slice(i, i + 2), 16))
    }
    const palette = {
      main: rgb(css('--chart-1')),
      comparison: rgb(css('--chart-2')),
      selected: rgb(css('--primary')),
      bad: rgb(css('--destructive')),
    }
    const card = rgb(css('--card'))
    const { width, height } = canvas
    const { data } = canvas.getContext('2d')!.getImageData(0, 0, width, height)
    const at = (x: number, y: number) => [...data.slice((y * width + x) * 4, (y * width + x) * 4 + 4)]
    // The canvas is transparent, and a bare pixel reads back as black. Show each pixel over the card behind it.
    const onCard = (x: number, y: number) => {
      const [r, g, b, a] = at(x, y) as [number, number, number, number]
      return [r, g, b].map((value, i) => Math.round((value * a + card[i]! * (255 - a)) / 255))
    }
    const kindAt = (x: number, y: number) => {
      const pixel = onCard(x, y)
      const hit = Object.entries(palette).find(([, c]) => c.every((v, i) => Math.abs(v - pixel[i]!) <= 2))
      return hit?.[0] ?? null
    }
    const box = canvas.getBoundingClientRect()
    for (let y = height - 1; y >= 0; y -= 1) {
      const runs: { kind: string, start: number, end: number }[] = []
      for (let x = 0; x < width; x += 1) {
        const kind = kindAt(x, y)
        const last = runs[runs.length - 1]
        if (kind && last?.kind === kind && last.end === x - 1)
          last.end = x
        else if (kind)
          runs.push({ kind, start: x, end: x })
      }
      const bars = runs.filter(run => run.end - run.start >= 4)
      if (bars.length === count) {
        return bars.map(bar => ({
          kind: bar.kind,
          height: (() => {
            const middle = Math.round((bar.start + bar.end) / 2)
            let top = y
            while (top > 0 && kindAt(middle, top - 1) === bar.kind)
              top -= 1
            return y - top + 1
          })(),
          x: ((bar.start + bar.end) / 2) * (box.width / width),
          y: (y - 6) * (box.height / height),
          // The right edge: on this side no neighboring bar can stand in for an outline.
          edge: [1, 2, 3].map(offset => onCard(bar.end + offset, y - 6)),
        }))
      }
    }
    return []
  }, expected) as Promise<Bar[]>
}

// Counts canvas pixels drawn in exactly a token's color, optionally only above a height in CSS pixels.
export async function countPixels(page: Page, name: string, above?: number): Promise<number> {
  return page.locator('canvas').evaluate((canvas: HTMLCanvasElement, [tokenName, limit]) => {
    const hex = getComputedStyle(document.documentElement).getPropertyValue(tokenName as string).trim()
    const full = hex.length === 4 ? `#${[...hex.slice(1)].map(digit => digit + digit).join('')}` : hex
    const color = [1, 3, 5].map(i => Number.parseInt(full.slice(i, i + 2), 16))
    const { width, height } = canvas
    const rows = limit === null ? height : Math.min(height, Math.round((limit as number) * (height / canvas.getBoundingClientRect().height)))
    const { data } = canvas.getContext('2d')!.getImageData(0, 0, width, rows)
    let count = 0
    for (let i = 0; i < data.length; i += 4) {
      if (data[i + 3]! > 250 && color.every((value, c) => Math.abs(value - data[i + c]!) <= 2))
        count += 1
    }
    return count
  }, [name, above ?? null] as const)
}

// Finds a spot inside the first patch drawn in a token's color, above a height in CSS pixels.
export async function locatePixel(page: Page, name: string, above: number) {
  return page.locator('canvas').evaluate((canvas: HTMLCanvasElement, [tokenName, limit]) => {
    const hex = getComputedStyle(document.documentElement).getPropertyValue(tokenName as string).trim()
    const full = hex.length === 4 ? `#${[...hex.slice(1)].map(digit => digit + digit).join('')}` : hex
    const color = [1, 3, 5].map(i => Number.parseInt(full.slice(i, i + 2), 16))
    const { width } = canvas
    const box = canvas.getBoundingClientRect()
    const ratio = canvas.height / box.height
    const rows = Math.round((limit as number) * ratio)
    const { data } = canvas.getContext('2d')!.getImageData(0, 0, width, rows)
    for (let i = 0; i < data.length; i += 4) {
      if (data[i + 3]! > 250 && color.every((value, c) => Math.abs(value - data[i + c]!) <= 2)) {
        const pixel = i / 4
        return { x: (pixel % width) / ratio + 5, y: Math.floor(pixel / width) / ratio + 5 }
      }
    }
    throw new Error(`No ${tokenName as string} pixel found`)
  }, [name, above] as const)
}

export async function goToDark(page: Page) {
  await page.getByRole('button', { name: 'Switch to dark mode' }).click()
  await page.waitForFunction(() => document.documentElement.classList.contains('dark'))
}
