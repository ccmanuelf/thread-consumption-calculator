// Plain names for what the settings store under codes: a stitch class by its name with the code beside it, a ratio
// path in words, and a setting a one-run change names by its path. A code or path with no known name still shows,
// as it is, so nothing is hidden.

type T = (key: string, values?: Record<string, unknown>) => string
type Te = (key: string) => boolean

export function className(code: string, t: T, te: Te) {
  return te(`stitch.${code}`) ? `${t(`stitch.${code}`)} (${code})` : code
}

export function pathName(path: string, t: T, te: Te) {
  return te(`run.path.${path}`) ? t(`run.path.${path}`) : path
}

// Where a value came from (typed in, a published table, measured...), in the page's language.
export function sourceName(source: string, t: T, te: Te) {
  return te(`sources.${source}`) ? t(`sources.${source}`) : source
}

interface Named { id?: unknown, name?: unknown }
interface SettingsLike {
  defaults?: Record<string, { value?: unknown, unit?: string }>
  catalog?: Named[]
  events?: Named[]
}

export interface SettingOption { value: string, label: string }

const ITEM_FIELDS = ['waste_percent', 'cone_length_m', 'tex'] as const
const PRICE_FIELD = 'cone_price'

export interface SettingTarget { value: string, label: string, fields: SettingOption[] }

// The same settings in two steps, so no choice is too long for a phone: a default, a thread item or an event by its
// name; then, for a thread item or an event, which of its values (waste %, cone length, tex, thread per event).
export function settingTargets(settings: SettingsLike, t: T, te: Te, showsPrices: boolean,
  named: (text: unknown) => string = text => String(text)): SettingTarget[] {
  const targets: SettingTarget[] = []
  for (const [key, entry] of Object.entries(settings.defaults ?? {})) {
    if (entry && typeof entry === 'object' && 'value' in entry)
      targets.push({ value: `defaults.${key}.value`, label: defaultName(key, entry.unit, t, te), fields: [] })
  }
  const itemFields = showsPrices ? [...ITEM_FIELDS, PRICE_FIELD] : [...ITEM_FIELDS]
  for (const item of settings.catalog ?? []) {
    targets.push({ value: `catalog.${item.id}`, label: named(item.name ?? item.id), fields: itemFields.map(field =>
      ({ value: `catalog.${item.id}.${field}`, label: t(`names.item.${field}`) })) })
  }
  for (const event of settings.events ?? [])
    targets.push({ value: `events.${event.id}`, label: named(event.name ?? event.id), fields: [{ value: `events.${event.id}.value_m`, label: t('names.event.value_m') }] })
  return targets
}

/** Which target of a two-step pick a path belongs to: a thread item's or event's first two parts, else the path. */
export function targetOf(path: string) {
  const parts = path.split('.')
  return (parts[0] === 'catalog' || parts[0] === 'events') && parts.length === 3 ? `${parts[0]}.${parts[1]}` : path
}

// A default's label in plain words, with its unit in the reader's language when it has one; an unknown key still
// shows, readably.
export function defaultName(key: string, unit: string | undefined, t: T, te: Te) {
  const name = te(`settings.default.${key}`) ? t(`settings.default.${key}`) : key.replace(/_/g, ' ')
  if (!unit)
    return name
  return `${name} (${te(`names.unit.${unit}`) ? t(`names.unit.${unit}`) : unit})`
}

// A changed setting's path, as a run stores it, in the same plain words the one-run list uses: a default by its name,
// a thread item's or event's field by the item's name. A path with no known name still shows, as it is.
export function changeName(path: string, itemNames: Record<string, string>, t: T, te: Te) {
  const [root, id, field] = path.split('.')
  if (root === 'defaults' && id && field === 'value')
    return te(`settings.default.${id}`) ? t(`settings.default.${id}`) : path
  if (root === 'catalog' && id && field && te(`names.item.${field}`))
    return t('names.itemField', { item: itemNames[id] ?? id, field: t(`names.item.${field}`) })
  if (root === 'events' && id && field === 'value_m')
    return t('names.itemField', { item: itemNames[id] ?? id, field: t('names.event.value_m') })
  // Any other path, such as one typed under "Another setting": its section by name, then each step in words.
  if (root && te(`names.root.${root}`))
    return [t(`names.root.${root}`), ...path.split('.').slice(1).map(part =>
      itemNames[part] ?? (te(`names.step.${part}`) ? t(`names.step.${part}`) : part.replace(/_/g, ' ')))].join(' › ')
  return path
}
