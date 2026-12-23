// A name or note the app ships in its settings (an event, the example thread items, a color, a table), in the page's
// language when the stored text is the shipped English one; a name someone wrote stays as written. Display only: the
// stored name never changes. The same map as backend/app/shipped_es.json (a backend test holds the two equal).
import es from '@/locales/shipped.es.json'

const SPANISH: Record<string, string> = es

export function shippedName(text: unknown, lang: string): string {
  const value = text === null || text === undefined ? '' : String(text)
  return lang === 'es' ? (SPANISH[value] ?? value) : value
}
