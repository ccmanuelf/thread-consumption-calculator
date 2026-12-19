// @vitest-environment node
// Every direct dependency has a row in DOCS-SOURCES.md, checked at its current major version, and every row names a
// dependency that is still there. The rule and the file's format are in DOCS-SOURCES.md itself.
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'

const starter = (file: string) => fileURLToPath(new URL(`../../../${file}`, import.meta.url))

type Manifest = 'frontend/package.json' | 'backend/requirements.in' | 'backend/requirements-dev.in'
const MANIFESTS: readonly Manifest[] = ['frontend/package.json', 'backend/requirements.in', 'backend/requirements-dev.in']

/** Package name to its pinned version, or to the line that could not be read. */
type Deps = Map<string, string>

function npmDeps(json: string): Deps {
  const parsed = JSON.parse(json) as Record<string, unknown>
  const deps: Deps = new Map()
  for (const field of ['dependencies', 'devDependencies', 'optionalDependencies', 'peerDependencies']) {
    for (const [name, version] of Object.entries((parsed[field] ?? {}) as Record<string, string>))
      deps.set(name, version)
  }
  return deps
}

/** PEP 503 normalization, so FastAPI, fastapi and fast_api are one name. */
const pyName = (name: string) => name.toLowerCase().replace(/[-_.]+/g, '-')

/** Pins read from a requirements file. An -r or -c line may name only another manifest the test reads. */
function pipDeps(text: string, manifest: Manifest): { deps: Deps, unreadable: string[] } {
  const deps: Deps = new Map()
  const unreadable: string[] = []
  const folder = manifest.slice(0, manifest.lastIndexOf('/') + 1)
  for (const raw of text.split('\n')) {
    const line = raw.replace(/\s+#.*$/, '').trim()
    if (line === '' || line.startsWith('#'))
      continue
    const include = /^-(r|c)\s+(\S+)$/.exec(line)
    if (include && (MANIFESTS as readonly string[]).includes(folder + include[2]))
      continue
    if (include) {
      unreadable.push(`${manifest}: "${line}" names a file the test does not read; add it to MANIFESTS`)
      continue
    }
    const match = /^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*==\s*([^;\s]+)/.exec(line)
    if (match)
      deps.set(pyName(match[1]), match[3])
    else
      unreadable.push(`${manifest}: can't read "${line}"; pin it as name==version`)
  }
  return { deps, unreadable }
}

interface Row { cells: string[], line: number, closed: boolean }

/** The table rows under a "## <heading>" of DOCS-SOURCES.md, header and separator left out, backticks removed. */
function tableUnder(markdown: string, heading: string): Row[] {
  const lines = markdown.split('\n')
  const start = lines.findIndex(line => line.trim() === `## ${heading}`)
  if (start === -1)
    throw new Error(`DOCS-SOURCES.md has no "## ${heading}" section`)
  const rows: Row[] = []
  for (let i = start + 1; i < lines.length && !lines[i].startsWith('## '); i++) {
    const line = lines[i].trim()
    if (!line.startsWith('|'))
      continue
    const closed = line.endsWith('|')
    const inner = closed ? line.slice(1, -1) : line.slice(1)
    rows.push({ cells: inner.split('|').map(cell => cell.trim().replaceAll('`', '')), line: i + 1, closed })
  }
  return rows.slice(2)
}

/** The part of a version that changes on a breaking release: the major, or major.minor for a 0.x version. */
function breakingLevel(version: string): string | undefined {
  // One whole version only: a range such as "^3.0.0 || ^4.0.0" is not read, so it can't hide a new major.
  const match = /^[~^=v]*(\d+)\.(\d+)(\.\d+)?([-+][0-9A-Za-z.-]+)?$/.exec(version.trim())
  if (!match)
    return undefined
  return match[1] === '0' ? `0.${match[2]}` : match[1]
}

/** Every finding, in words that say what to do. An empty list means the file and the manifests agree. */
function findings(markdown: string, manifests: Record<Manifest, string>): string[] {
  const found: string[] = []
  const deps = new Map<Manifest, Deps>()
  for (const name of MANIFESTS) {
    if (name.endsWith('.json')) {
      deps.set(name, npmDeps(manifests[name]))
    }
    else {
      const read = pipDeps(manifests[name], name)
      deps.set(name, read.deps)
      for (const line of read.unreadable)
        found.push(line)
    }
  }
  const covered = new Set<string>()
  const key = (manifest: string, name: string) => `${manifest} ${manifest.endsWith('.json') ? name : pyName(name)}`
  function rowIn(section: string, row: Row): { manifest: Manifest, name: string, pinned: string } | undefined {
    const [name, manifest] = row.cells
    if (!row.closed)
      found.push(`DOCS-SOURCES.md line ${row.line} (${section}): the row does not end with "|"`)
    if (!(MANIFESTS as readonly string[]).includes(manifest)) {
      found.push(`DOCS-SOURCES.md line ${row.line} (${section}): "${manifest}" is not a manifest the test reads`)
      return undefined
    }
    const id = key(manifest, name)
    if (covered.has(id))
      found.push(`DOCS-SOURCES.md line ${row.line} (${section}): ${name} has a second row`)
    covered.add(id)
    const pinned = deps.get(manifest as Manifest)!.get(manifest.endsWith('.json') ? name : pyName(name))
    if (pinned === undefined) {
      found.push(`DOCS-SOURCES.md line ${row.line} (${section}): ${name} is no longer in ${manifest}; remove its row`)
      return undefined
    }
    return { manifest: manifest as Manifest, name, pinned }
  }

  for (const row of tableUnder(markdown, 'Dependencies')) {
    const entry = rowIn('Dependencies', row)
    const [, , checkedAt, docs] = row.cells
    if (!/^https:\/\/\S+/.test(docs ?? ''))
      found.push(`DOCS-SOURCES.md line ${row.line}: ${row.cells[0]} has no https docs address`)
    if (!entry)
      continue
    const now = breakingLevel(entry.pinned)
    if (now === undefined)
      found.push(`${entry.manifest}: ${entry.name} is "${entry.pinned}", not a version the test can read`)
    else if (now !== breakingLevel(checkedAt ?? ''))
      found.push(`${entry.name} is at ${entry.pinned} in ${entry.manifest}, its row was checked at ${checkedAt}: check it again and update the row`)
  }
  for (const row of tableUnder(markdown, 'Exempt')) {
    rowIn('Exempt', row)
    if ((row.cells[2] ?? '') === '')
      found.push(`DOCS-SOURCES.md line ${row.line}: the exemption for ${row.cells[0]} gives no reason`)
  }
  for (const [manifest, list] of deps) {
    for (const name of list.keys()) {
      if (!covered.has(key(manifest, name)))
        found.push(`${name} (${manifest}) has no row in DOCS-SOURCES.md: add it under Dependencies, or under Exempt with a reason`)
    }
  }
  return found
}

const read = (file: string) => readFileSync(starter(file), 'utf8')

describe('DOCS-SOURCES.md', () => {
  it('has a row for every direct dependency, at its current major version, and none for a removed one', () => {
    const manifests = Object.fromEntries(MANIFESTS.map(name => [name, read(name)])) as Record<Manifest, string>
    expect(findings(read('DOCS-SOURCES.md'), manifests)).toEqual([])
  })
})

describe('the docs-sources check itself', () => {
  const file = (rows: string, exempt = '') => [
    '## Dependencies',
    '| Package | Manifest | Checked at | Docs |',
    '|---|---|---|---|',
    rows,
    '## Exempt',
    '| Package | Manifest | Reason |',
    '|---|---|---|',
    exempt,
    '## Toolchains and vendored code',
  ].join('\n')
  const manifests = (npm: Record<string, string>, runtime = '', dev = '-r requirements.in\n'): Record<Manifest, string> => ({
    'frontend/package.json': JSON.stringify({ dependencies: npm }),
    'backend/requirements.in': runtime,
    'backend/requirements-dev.in': dev,
  })
  const vue = '| `vue` | `frontend/package.json` | 3.5.44 | https://vuejs.org/ |'

  it('passes when every dependency has a row at its major version', () => {
    expect(findings(file(vue), manifests({ vue: '3.6.0' }))).toEqual([])
  })

  it('flags a dependency with no row', () => {
    expect(findings(file(vue), manifests({ vue: '3.5.44', pinia: '3.0.0' })))
      .toEqual(['pinia (frontend/package.json) has no row in DOCS-SOURCES.md: add it under Dependencies, or under Exempt with a reason'])
  })

  it('flags a row whose package was removed', () => {
    expect(findings(file(vue), manifests({}))).toEqual(['DOCS-SOURCES.md line 4 (Dependencies): vue is no longer in frontend/package.json; remove its row'])
  })

  it('flags a major bump, and a minor one for a 0.x version', () => {
    const cva = '| `class-variance-authority` | `frontend/package.json` | 0.7.1 | https://example.org |'
    expect(findings(file(`${vue}\n${cva}`), manifests({ 'vue': '4.0.0', 'class-variance-authority': '0.8.0' }))).toEqual([
      'vue is at 4.0.0 in frontend/package.json, its row was checked at 3.5.44: check it again and update the row',
      'class-variance-authority is at 0.8.0 in frontend/package.json, its row was checked at 0.7.1: check it again and update the row',
    ])
  })

  it('flags a row with no https docs address, an exemption with no reason, and a manifest it does not read', () => {
    const rows = '| `vue` | `frontend/package.json` | 3.5.44 | see the website |\n| `x` | `requirements.txt` | 1.0.0 | https://example.org |'
    const exempt = '| `@fontsource/inter` | `frontend/package.json` |  |'
    expect(findings(file(rows, exempt), manifests({ 'vue': '3.5.44', '@fontsource/inter': '5.3.0' }))).toEqual([
      'DOCS-SOURCES.md line 4: vue has no https docs address',
      'DOCS-SOURCES.md line 5 (Dependencies): "requirements.txt" is not a manifest the test reads',
      'DOCS-SOURCES.md line 9: the exemption for @fontsource/inter gives no reason',
    ])
  })

  it('flags a version range, which could hide a new major', () => {
    expect(findings(file(vue), manifests({ vue: '^3.5.44 || ^4.0.0' })))
      .toEqual(['frontend/package.json: vue is "^3.5.44 || ^4.0.0", not a version the test can read'])
  })

  it('follows -r only to a manifest it reads, and flags any other included file', () => {
    expect(findings(file(''), manifests({}, '', '-r requirements.in\n-r extras.in\n')))
      .toEqual(['backend/requirements-dev.in: "-r extras.in" names a file the test does not read; add it to MANIFESTS'])
  })

  it('flags a row that does not end with "|", so a cut-off address is not read as whole', () => {
    expect(findings(file('| `vue` | `frontend/package.json` | 3.5.44 | https://vuejs.org/'), manifests({ vue: '3.5.44' })))
      .toEqual(['DOCS-SOURCES.md line 4 (Dependencies): the row does not end with "|"'])
  })

  it('reads Python pins by their normalized name, and flags a line it cannot read', () => {
    const rows = '| `FastAPI` | `backend/requirements.in` | 0.162.0 | https://fastapi.tiangolo.com/ |'
    expect(findings(file(rows), manifests({}, '# runtime\nfastapi==0.162.0\nuvicorn>=0.54\n'))).toEqual([
      'backend/requirements.in: can\'t read "uvicorn>=0.54"; pin it as name==version',
    ])
  })
})
