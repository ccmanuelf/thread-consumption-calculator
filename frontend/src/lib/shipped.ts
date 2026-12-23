// A name or note the app ships in its settings (an event, the example thread items, a color, a table), in the page's
// language when the stored text is the shipped English one; a name someone wrote stays as written. Display only: the
// stored name never changes. The same map as backend/app/shipped_es.json (a backend test holds the two equal).
import en from '@/locales/en.json'
import esPage from '@/locales/es.json'
import es from '@/locales/shipped.es.json'

const SPANISH: Record<string, string> = es

// The name a run gives a row nobody named ("Operation 3"), kept by a measured ratio approved from it.
const UNTITLED = /^Operation (\d+)$/

export function shippedName(text: unknown, lang: string): string {
  const value = text === null || text === undefined ? '' : String(text)
  if (lang !== 'es')
    return value
  const untitled = UNTITLED.exec(value)
  return untitled ? `Operación ${untitled[1]}` : (SPANISH[value] ?? value)
}

// The shipped sample order's own words (locales › sample), which the page fills in its language when the sample is
// loaded: a result saved from the English page reads in Spanish on the Spanish page. Text a person typed stays as
// typed. The backend holds the same map (words.SAMPLE_ES), and a backend test holds the two equal.
const SAMPLE: Record<string, string> = Object.fromEntries([
  [en.sample.order, esPage.sample.order],
  [en.sample.product, esPage.sample.product],
  [en.sample.description, esPage.sample.description],
  // The description as an earlier version shipped it (backend words.SAMPLE_OLDER).
  ['Made-up product for the sample: over-edge and safety-stitch seams on denim', esPage.sample.description],
  ...Object.entries(en.sample.rows).map(([code, name]) => [name, esPage.sample.rows[code as keyof typeof esPage.sample.rows]]),
])

export function sampleText(text: unknown, lang: string): string {
  const value = text === null || text === undefined ? '' : String(text)
  return lang === 'es' ? (SAMPLE[value] ?? value) : value
}

// Who saved a result or a settings version: in solo mode the app's own solo user by the app's own words; a person by
// their name, as typed (in team mode an account may be named "Solo user", and reads as named). The backend's
// words.person.
export const SOLO_USER = en.app.soloUser

export function personName(name: unknown, lang: string, solo: boolean): string {
  const value = name === null || name === undefined ? '' : String(name)
  return solo && lang === 'es' && value === SOLO_USER ? esPage.app.soloUser : value
}
