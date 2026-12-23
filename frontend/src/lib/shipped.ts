// A name or note the app ships in its settings (an event, the example thread items, a color, a table), in the page's
// language when the stored text is the shipped English one; a name someone wrote stays as written. Display only: the
// stored name never changes. The same map as backend/app/shipped_es.json (a backend test holds the two equal).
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
