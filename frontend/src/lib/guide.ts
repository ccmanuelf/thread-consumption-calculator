// A small reader for the User Guide's markdown: headings, paragraphs, bold words, inline code and example blocks.
// It builds plain data that the page renders with text bindings, so no HTML from a file is ever injected.

export type Span = { kind: 'text' | 'bold' | 'code', text: string }
export type Block =
  | { kind: 'title', text: string }
  | { kind: 'section', text: string, id: string }
  | { kind: 'paragraph', spans: Span[] }
  | { kind: 'example', lines: string[] }

export function spans(text: string): Span[] {
  const out: Span[] = []
  const pattern = /\*\*(.+?)\*\*|`([^`]+)`/g
  let last = 0
  for (const match of text.matchAll(pattern)) {
    if (match.index! > last)
      out.push({ kind: 'text', text: text.slice(last, match.index) })
    out.push(match[1] !== undefined ? { kind: 'bold', text: match[1] } : { kind: 'code', text: match[2]! })
    last = match.index! + match[0].length
  }
  if (last < text.length)
    out.push({ kind: 'text', text: text.slice(last) })
  return out
}

export function slug(text: string) {
  return text.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
}

export function readGuide(markdown: string): Block[] {
  const blocks: Block[] = []
  const lines = markdown.split('\n')
  let paragraph: string[] = []
  const flush = () => {
    if (paragraph.length)
      blocks.push({ kind: 'paragraph', spans: spans(paragraph.join(' ')) })
    paragraph = []
  }
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i]!
    if (line.startsWith('```')) {
      flush()
      const body: string[] = []
      for (i += 1; i < lines.length && !lines[i]!.startsWith('```'); i += 1)
        body.push(lines[i]!)
      blocks.push({ kind: 'example', lines: body })
    }
    else if (line.startsWith('## ')) {
      flush()
      blocks.push({ kind: 'section', text: line.slice(3).trim(), id: slug(line.slice(3)) })
    }
    else if (line.startsWith('# ')) {
      flush()
      blocks.push({ kind: 'title', text: line.slice(2).trim() })
    }
    else if (!line.trim()) {
      flush()
    }
    else {
      paragraph.push(line.trim())
    }
  }
  flush()
  return blocks
}

// The guide's last part, from its "For PowerUser and Admin" heading on (in Spanish "Para el Usuario avanzado y el
// Administrador"), is shown only to PowerUser and Admin.
const POWER_USER_HEADING = /^## (?:For PowerUser and Admin|Para el Usuario avanzado y el Administrador)\s*$/m

export function splitGuide(markdown: string): { everyone: string, powerUser: string } {
  const match = POWER_USER_HEADING.exec(markdown)
  if (!match)
    return { everyone: markdown, powerUser: '' }
  return { everyone: markdown.slice(0, match.index), powerUser: markdown.slice(match.index) }
}
