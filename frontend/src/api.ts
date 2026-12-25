// The one caller of every backend route. tests/unit/api-routes.test.ts checks this file against the backend's list,
// so a route nobody calls, or a call to a route that does not exist, fails the build.

import { i18n } from '@/i18n'

export type Role = 'reader' | 'creator' | 'poweruser' | 'admin'
export type Units = 'us' | 'metric'
export type Lang = 'en' | 'es'
export type Purpose = 'bom' | 'crp'
export type ExportFormat = 'csv' | 'xlsx' | 'pdf' | 'json'

// demo: the public demo (THREAD_DEMO=1, README › Public demo); the backend sends it only there.
export interface Me { mode: 'solo' | 'team', user: string | null, role: Role | null, needs_admin: boolean, demo?: boolean }

export interface Measure { value: number | null, unit: string }

export interface Operation {
  kind: 'seam' | 'event'
  name?: string
  stitch_class?: string
  machine?: string
  length?: Measure
  count?: number | null
  density?: Measure
  thickness?: Measure
  ratio_path?: 'parametric' | 'table' | 'measured'
  table?: string
  measured?: Record<string, unknown>
  event?: string
  needle_item?: string
  looper_item?: string
}

export interface Inputs { order: { name?: string, product?: string, description?: string, quantity: number | null }, operations: Operation[] }
export interface OneRunChange { path: string, value: number | string | null }

export interface ItemLine {
  item: string
  name: string
  tex: number
  color: string | null
  waste_percent: number
  cone_length_m: number
  net_m: number
  weighed_m: number
  per_garment_m: number
  per_garment_yd: number
  per_garment_g: number
  per_garment_lb: number
  per_order_m: number
  per_order_yd: number
  per_order_g: number
  per_order_lb: number
  cones_exact: number
  cones_to_buy: number
  source: string
  cost?: { cone_price: number, per_m: number, per_garment: number, per_order: number, cones_to_buy: number }
}

export interface ValueUsed {
  name: string
  value: number | string | Record<string, number>
  unit: string
  source: string
  table?: string
  note?: string
  // In the reader's language (backend display.py): the value's name, the value as it reads, and its unit.
  label?: string
  shown?: string
  unit_shown?: string
}

export interface OperationResult {
  row: number
  name: string
  kind: string
  stitch_class: string | null
  path: string
  ratio: number | null
  net_m: number
  positions: Record<string, number>
  // The thread item of each position (needle, looper, cover); null where the operation uses none.
  items: Record<string, string | null>
  weighed: boolean
  values: ValueUsed[]
  flags: string[]
  trace: string[]
  basis?: Record<string, unknown>
}

export interface Results {
  order: { name: string, product?: string, description?: string, quantity: number, quantity_source: string, unit: string }
  operations: OperationResult[]
  positions_total_m: Record<string, number>
  net_per_garment_m: number
  per_garment_m: number
  items: ItemLine[]
  warnings: { row: number, name: string, flag: string }[]
  settings_differences: { path: string, default: unknown, used: unknown }[]
  // How each change reads in the reader's language, beside the stored lists (backend display.py).
  shown?: { differences: { default: string, used: string }[], one_run: string[], one_run_defaults: Record<string, string> }
  // The name of each thread item and event a changed setting names, by id (results saved before Dec 22 have none).
  setting_names?: Record<string, string>
  one_run_changes: OneRunChange[]
}

// One step of the math behind every number: its formulas, each as parts the page styles (lib/formula.ts).
export interface MathStepView {
  key: string
  title: string
  ref: string
  result: string
  formulas: { code: string, formula: { type: 'text' | 'name' | 'number', text: string }[], values: { type: 'text' | 'name' | 'number', text: string }[], unit: string, value: number, decimals: number | null, exact: number }[]
}

export interface SavedResult {
  // null for a live preview, which is calculated but never saved
  id: number | null
  created_at: string | null
  created_by: string
  settings_version: number
  inputs: Inputs
  one_run_changes: OneRunChange[]
  results: Results
  math: MathStepView[]
}

// The saved list comes in pages of this many (backend/app/store.py RESULTS_PAGE; a unit test holds the two equal).
export const SAVED_PAGE = 50

export interface SavedPage { rows: SavedSummary[], more: boolean }

export interface SavedSummary {
  id: number
  created_at: string
  created_by: string
  settings_version: number
  order: Results['order']
}

export type Settings = Record<string, any>

export interface SettingsAnswer {
  version: number
  editable: boolean
  settings: Settings
  history: { version: number, created_at: string, created_by: string, note: string, by_seed?: boolean, note_shown?: Record<Lang, string> }[]
  // Each approved measurement's note, by its id, in both languages.
  measured_notes?: Record<string, Record<Lang, string>>
}

export interface Account { id: number, username: string, role: Role, active: boolean }

export class ApiError extends Error {
  constructor(readonly status: number, readonly problems: string[]) {
    super(problems.join('; '))
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  return (await exchange<T>(method, path, body)).data
}

// The answer's data with its headers, for a route that says something in a header (the saved list's X-More-Results).
async function exchange<T>(method: string, path: string, body?: unknown): Promise<{ data: T, headers: Headers }> {
  // The page's language goes with every request, so a refusal names its problem in that language.
  const lang = { 'Accept-Language': String(i18n.global.locale.value) }
  const response = await fetch(path, {
    method,
    headers: body === undefined ? lang : { 'Content-Type': 'application/json', ...lang },
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'same-origin',
  })
  const text = await response.text()
  let data: any = null
  try {
    data = text ? JSON.parse(text) : null
  }
  catch {
    data = null
  }
  if (!response.ok) {
    const detail = data?.detail
    const problems = Array.isArray(detail)
      ? detail.map((d: any) => (typeof d === 'string' ? d : (d?.msg ?? JSON.stringify(d))))
      : [typeof detail === 'string' ? detail : `The request failed (${response.status})`]
    throw new ApiError(response.status, problems)
  }
  return { data: data as T, headers: response.headers }
}

export const api = {
  health: () => call<{ status: string }>('GET', '/api/health'),
  me: () => call<Me>('GET', '/api/me'),
  signIn: (username: string, password: string) => call<{ user: string, role: Role }>('POST', '/api/session', { username, password }),
  signOut: () => call<{ status: string }>('DELETE', '/api/session'),
  settings: () => call<SettingsAnswer>('GET', '/api/settings'),
  // baseVersion is the version the draft started from; the server refuses the save (409) if another one came since.
  saveSettings: (settings: Settings, note: string, baseVersion: number) =>
    call<{ version: number }>('PUT', '/api/settings', { settings, note, base_version: baseVersion }),
  // from_result and from_row name where the ratio was measured; the library entry's note names them in any language.
  approveMeasured: (entry: { name: string, stitch_class: string, ratio: number, shares: Record<string, number>, weighed: boolean, from_result: number, from_row: number }) =>
    call<{ version: number, id: string }>('POST', '/api/measured', entry),
  // The live answer while the person types: calculated, never saved.
  preview: (inputs: Inputs, oneRunChanges: OneRunChange[], lang: Lang, units: Units) =>
    call<SavedResult>('POST', `/api/preview?${new URLSearchParams({ lang, units })}`, { inputs, one_run_changes: oneRunChanges }),
  run: (inputs: Inputs, oneRunChanges: OneRunChange[], lang: Lang, units: Units) =>
    call<SavedResult>('POST', `/api/runs?${new URLSearchParams({ lang, units })}`, { inputs, one_run_changes: oneRunChanges }),
  // One page of the saved list, newest first; `before` (the last id shown) asks for the next page, and `more` is the
  // server's word that one follows (X-More-Results), so a list of exactly one page offers no empty page.
  results: async (before?: number): Promise<SavedPage> => {
    const { data, headers } = await exchange<SavedSummary[]>('GET', '/api/runs' + (before === undefined ? '' : `?${new URLSearchParams({ before: String(before) })}`))
    return { rows: data, more: headers.get('X-More-Results') === '1' }
  },
  result: (id: number, lang: Lang, units: Units) => call<SavedResult>('GET', `/api/runs/${id}?${new URLSearchParams({ lang, units })}`),
  // The purpose (BOM or capacity planning) is a field of the JSON hand-off file only; the CSV, XLSX and PDF carry
  // every answer.
  // tz: the reader's time zone, so the PDF and XLSX print the saved time as the page shows it.
  exportUrl: (id: number, format: ExportFormat, units: Units, lang: Lang, purpose: Purpose = 'bom', tz = '') =>
    `/api/runs/${id}/export?${new URLSearchParams({
      ...(format === 'json' ? { format, purpose, units, lang } : { format, units, lang }),
      ...(tz && format !== 'json' ? { tz } : {}),
    })}`,
  lastInputs: () => call<{ inputs: Inputs | null }>('GET', '/api/last-inputs'),
  users: () => call<Account[]>('GET', '/api/users'),
  addUser: (username: string, password: string, role: Role) => call<{ status: string }>('POST', '/api/users', { username, password, role }),
  changeUser: (id: number, change: { role?: Role, active?: boolean, password?: string }) =>
    call<{ status: string }>('PATCH', `/api/users/${id}`, change),
}

const RANK: Record<Role, number> = { reader: 0, creator: 1, poweruser: 2, admin: 3 }
export function atLeast(role: Role | null, needed: Role) {
  return role !== null && RANK[role] >= RANK[needed]
}
