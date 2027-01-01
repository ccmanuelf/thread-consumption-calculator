import type { Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

// The User Guide's worked examples read whole, with no sideways swipe, on a 360 px phone and on a 1280 px desktop, in
// English and Spanish: each example box is as wide as its text (scroll width no wider than its inside), every line of
// the example sits inside the box, and its last line, the expected answer, shows whole, with its value (the number and
// its unit, after the line's last ": ") on one line, every number on every line keeps the unit or word it counts on its
// line, and every count after a "×" keeps the length or name it counts on its line. Each box still shows the guide's
// example as written, byte for byte, since the same text is typed into the screens by other tests.

const LANGUAGES = {
  English: { file: 'en', guide: 'Guide' },
  Spanish: { file: 'es', guide: 'Guía' },
} as const

function examples(file: string) {
  const guide = readFileSync(fileURLToPath(new URL(`../../src/guide/${file}.md`, import.meta.url)), 'utf8')
  return [...guide.matchAll(/^```example\n([\s\S]*?)^```$/gm)].map(m => m[1]!.trimEnd())
}

// What is wrong with each example box, named by its number and first line, so a failure says what to fix.
async function boxProblems(page: Page, where: string): Promise<string[]> {
  return page.getByTestId('guide').locator('pre').evaluateAll((boxes, where) => {
    const problems: string[] = []
    const screen = document.documentElement.clientWidth
    boxes.forEach((box, k) => {
      const name = `${where}: example ${k + 1} "${(box.textContent ?? '').split('\n')[0]}"`
      if (box.scrollWidth > box.clientWidth)
        problems.push(`${name} scrolls sideways (${box.scrollWidth} px of text in ${box.clientWidth} px)`)
      const outer = box.getBoundingClientRect()
      const style = getComputedStyle(box)
      // The inside of the box, where its text is seen: the border box less its borders and padding.
      const left = outer.left + box.clientLeft + Number.parseFloat(style.paddingLeft)
      const right = outer.left + box.clientLeft + box.clientWidth - Number.parseFloat(style.paddingRight)
      const bottom = outer.top + box.clientTop + box.clientHeight
      if (outer.right > screen + 0.5 || outer.left < -0.5)
        problems.push(`${name} runs off the screen (${Math.round(outer.left)} to ${Math.round(outer.right)} of ${screen} px)`)
      const texts: Text[] = []
      const walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT)
      for (let node = walker.nextNode(); node; node = walker.nextNode())
        texts.push(node as Text)
      // Each character that draws something, in place: a space where a line wraps may hang past the edge unseen, so
      // only the letters, digits and marks are measured.
      const outside = (node: Text, from: number) => {
        const cut: DOMRect[] = []
        for (let i = from; i < node.data.length; i += 1) {
          if (/\s/.test(node.data[i]!))
            continue
          const glyph = document.createRange()
          glyph.setStart(node, i)
          glyph.setEnd(node, i + 1)
          cut.push(...[...glyph.getClientRects()].filter(r => r.width > 0
            && (r.right > right + 0.5 || r.left < left - 0.5 || r.bottom > bottom + 0.5)))
        }
        return cut
      }
      const cut = texts.flatMap(node => outside(node, 0))
      if (cut.length > 0)
        problems.push(`${name} has text past its edge (to ${Math.round(Math.max(...cut.map(r => r.right)) - left)} px of ${Math.round(right - left)} px)`)
      // The last line, the expected answer: every text after the box's last line break, however the line is drawn.
      const lastLine: { node: Text, from: number }[] = []
      for (let n = texts.length - 1; n >= 0; n -= 1) {
        const node = texts[n]!
        const at = node.data.lastIndexOf('\n')
        lastLine.unshift({ node, from: at + 1 })
        if (at >= 0)
          break
      }
      const answer = lastLine.map(({ node, from }) => node.data.slice(from)).join('').trim()
      if (!answer) {
        problems.push(`${name} has no text`)
        return
      }
      if (lastLine.some(({ node, from }) => outside(node, from).length > 0))
        problems.push(`${name}: its last line "${answer}" does not show whole`)
      // The answer's value, after the line's last ": ", stays on one line, so a unit never sits alone below its number.
      const chars = lastLine.flatMap(({ node, from }) => [...node.data.slice(from)].map((_, k) => ({ node, i: from + k })))
      const line = chars.map(({ node, i }) => node.data[i]).join('')
      const tops = new Set<number>()
      for (const { node, i } of chars.slice(line.lastIndexOf(': ') + 2)) {
        if (/\s/.test(node.data[i]!))
          continue
        const glyph = document.createRange()
        glyph.setStart(node, i)
        glyph.setEnd(node, i + 1)
        const rect = [...glyph.getClientRects()].find(r => r.width > 0)
        if (rect)
          tops.add(Math.round(rect.top))
      }
      if (tops.size > 1)
        problems.push(`${name}: the value "${line.slice(line.lastIndexOf(': ') + 2).trim()}" of its last line breaks over ${tops.size} lines`)
    })
    return problems
  }, where)
}

// Every number in a box with the unit or word it counts right after it ("12 SPI", "7.2886 m", "10 %"), read from the
// markdown, in order: a number standing alone as a word, then the next word if it starts with a letter or "%", less
// the field mark after it (";", ":" or ","). A number before another number or a "×" counts nothing and is left out.
const PAIR = /(?<!\S)(\d[\d.,]*\d|\d) ([\p{L}%][^\s;:,]*)/gu

function pairs(text: string) {
  return text.split('\n').flatMap(line => [...line.matchAll(PAIR)].map(m => m[0]))
}

// Each such pair in every box, and those whose drawn characters do not share one top, so a unit or counted word never
// sits alone on the next line, whichever line of the box it is on.
async function splitPairs(page: Page, where: string): Promise<{ checked: string[], problems: string[] }> {
  return page.getByTestId('guide').locator('pre').evaluateAll((boxes, [where, source]) => {
    const pattern = new RegExp(source, 'gu')
    const checked: string[] = []
    const problems: string[] = []
    boxes.forEach((box, k) => {
      const chars: { node: Text, i: number }[] = []
      const walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT)
      for (let node = walker.nextNode(); node; node = walker.nextNode())
        [...(node as Text).data].forEach((_, i) => chars.push({ node: node as Text, i }))
      const text = chars.map(({ node, i }) => node.data[i]).join('')
      let start = 0
      for (const line of text.split('\n')) {
        for (const match of line.matchAll(pattern)) {
          checked.push(match[0])
          const tops = new Set<number>()
          for (const { node, i } of chars.slice(start + match.index!, start + match.index! + match[0].length)) {
            if (/\s/.test(node.data[i]!))
              continue
            const glyph = document.createRange()
            glyph.setStart(node, i)
            glyph.setEnd(node, i + 1)
            const rect = [...glyph.getClientRects()].find(r => r.width > 0)
            if (rect)
              tops.add(Math.round(rect.top))
          }
          if (tops.size !== 1)
            problems.push(`${where}: example ${k + 1}, line "${line}": "${match[0]}" is drawn over ${tops.size} lines`)
        }
        start += line.length + 1
      }
    })
    return { checked, problems }
  }, [where, PAIR.source] as const)
}

// Every count after a "×" in a box with what it counts, read from the markdown: a length and its unit ("12 cm × 2",
// "25 in × 2") or a name ("belt_loop_bartack × 6"), so the count never sits alone on the next line.
const TIMES = /(?<!\S)(?:\d[\d.,]* )?[^\s;:,×]+ × \d+/gu

function timesGroups(text: string) {
  return text.split('\n').flatMap(line => [...line.matchAll(TIMES)].map(m => m[0]))
}

// Each "<…> × N" group in every box, and those whose drawn characters do not share one top. Every "×" in a box is
// counted on its own as well, so a group the pattern misses is named rather than skipped.
async function splitTimes(page: Page, where: string): Promise<{ checked: string[], marks: number, problems: string[] }> {
  return page.getByTestId('guide').locator('pre').evaluateAll((boxes, [where, source]) => {
    const pattern = new RegExp(source, 'gu')
    const checked: string[] = []
    const problems: string[] = []
    let marks = 0
    boxes.forEach((box, k) => {
      const chars: { node: Text, i: number }[] = []
      const walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT)
      for (let node = walker.nextNode(); node; node = walker.nextNode())
        [...(node as Text).data].forEach((_, i) => chars.push({ node: node as Text, i }))
      const text = chars.map(({ node, i }) => node.data[i]).join('')
      marks += [...text].filter(c => c === '×').length
      let start = 0
      for (const line of text.split('\n')) {
        for (const match of line.matchAll(pattern)) {
          checked.push(match[0])
          const tops = new Set<number>()
          for (const { node, i } of chars.slice(start + match.index!, start + match.index! + match[0].length)) {
            if (/\s/.test(node.data[i]!))
              continue
            const glyph = document.createRange()
            glyph.setStart(node, i)
            glyph.setEnd(node, i + 1)
            const rect = [...glyph.getClientRects()].find(r => r.width > 0)
            if (rect)
              tops.add(Math.round(rect.top))
          }
          if (tops.size !== 1)
            problems.push(`${where}: example ${k + 1}, line "${line}": "${match[0]}" is drawn over ${tops.size} lines`)
        }
        start += line.length + 1
      }
    })
    return { checked, marks, problems }
  }, [where, TIMES.source] as const)
}

for (const [width, height] of [[360, 800], [1280, 800]] as const) {
  test.describe(`at ${width} px`, () => {
    test.use({ viewport: { width, height } })

    for (const [language, { file, guide }] of Object.entries(LANGUAGES)) {
      test(`every worked example in the guide reads whole, with its expected answer, in ${language}`, async ({ page }) => {
        await page.goto('/')
        if (language === 'Spanish')
          await page.getByRole('button', { name: 'Spanish' }).click()
        await page.getByRole('tab', { name: guide, exact: true }).click()
        const boxes = page.getByTestId('guide').locator('pre')
        const written = examples(file)
        expect(written).toHaveLength(7)
        await expect(boxes).toHaveCount(written.length)
        expect(await boxes.allTextContents()).toEqual(written)
        expect(await boxProblems(page, `${language} at ${width} px`)).toEqual([])
      })

      test(`every number in every worked example stays on one line with its unit or counted word, in ${language}`, async ({ page }) => {
        await page.goto('/')
        if (language === 'Spanish')
          await page.getByRole('button', { name: 'Spanish' }).click()
        await page.getByRole('tab', { name: guide, exact: true }).click()
        await expect(page.getByTestId('guide').locator('pre')).toHaveCount(examples(file).length)
        const { checked, problems } = await splitPairs(page, `${language} at ${width} px`)
        // Every pair the markdown holds is measured, in every box and on every line, not only the last.
        expect(checked).toEqual(examples(file).flatMap(pairs))
        expect(checked).toHaveLength(51)
        expect(problems).toEqual([])
      })

      test(`every count after a "×" in every worked example stays on one line with what it counts, in ${language}`, async ({ page }) => {
        await page.goto('/')
        if (language === 'Spanish')
          await page.getByRole('button', { name: 'Spanish' }).click()
        await page.getByRole('tab', { name: guide, exact: true }).click()
        await expect(page.getByTestId('guide').locator('pre')).toHaveCount(examples(file).length)
        const { checked, marks, problems } = await splitTimes(page, `${language} at ${width} px`)
        // Every group the markdown holds is measured, and every "×" drawn in a box belongs to one of them: nine
        // lengths and one named event per language.
        expect(checked).toEqual(examples(file).flatMap(timesGroups))
        expect(checked).toHaveLength(10)
        expect(marks).toBe(10)
        expect(checked.filter(group => /^\d/.test(group))).toHaveLength(9)
        expect(problems).toEqual([])
      })
    }
  })
}
