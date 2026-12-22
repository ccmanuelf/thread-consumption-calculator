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

interface Named { id?: unknown, name?: unknown }
interface SettingsLike {
  defaults?: Record<string, { value?: unknown, unit?: string }>
  catalog?: Named[]
  events?: Named[]
}

export interface SettingOption { value: string, label: string }

const ITEM_FIELDS = ['waste_percent', 'cone_length_m', 'tex'] as const
const PRICE_FIELD = 'cone_price'

// The settings a one-run change can name, each by its plain name: the defaults, then each thread item's waste %, cone
// length and tex (and its cone price for those who see prices), then each event's thread per event.
export function settingOptions(settings: SettingsLike, t: T, te: Te, showsPrices: boolean): SettingOption[] {
  const options: SettingOption[] = []
  for (const [key, entry] of Object.entries(settings.defaults ?? {})) {
    if (entry && typeof entry === 'object' && 'value' in entry)
      options.push({ value: `defaults.${key}.value`, label: defaultName(key, entry.unit, t, te) })
  }
  for (const item of settings.catalog ?? []) {
    const fields = showsPrices ? [...ITEM_FIELDS, PRICE_FIELD] : ITEM_FIELDS
    for (const field of fields)
      options.push({ value: `catalog.${item.id}.${field}`, label: t('names.itemField', { item: item.name, field: t(`names.item.${field}`) }) })
  }
  for (const event of settings.events ?? [])
    options.push({ value: `events.${event.id}.value_m`, label: t('names.itemField', { item: event.name, field: t('names.event.value_m') }) })
  return options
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
  return path
}
