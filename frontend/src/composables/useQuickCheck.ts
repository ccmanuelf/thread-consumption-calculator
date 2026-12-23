import type { About } from '@/lib/operations'
import type { QuickSeam } from '@/lib/simple'
import type { Units } from '@/lib/units'
import { reactive, watch } from 'vue'
import { units } from '@/composables/useUnits'
import { newSeam } from '@/lib/simple'
import { entryUnits } from '@/lib/units'

// What the quick check holds while the person moves between tabs: the screen itself is drawn only while its tab is
// open, so it keeps its order here, for this visit. A new visit starts on the sample, as Calculate does.
export type QuickLine = QuickSeam & { id: number, more: boolean }

export interface QuickState {
  /** The sample order, untouched: the screen shows the sample (in the page's language) and its note. */
  sample: boolean
  /** The person's own order (or the sample's, once changed): its seams, as typed. */
  seams: QuickLine[]
  pieces: string
  name: string
  about: About
  /** "See how it's figured" is open. */
  open: boolean
}

let nextId = 1
export const line = (seam: QuickSeam, more = false): QuickLine => ({ ...seam, id: nextId++, more })

function fresh(): QuickState {
  return { sample: true, seams: [], pieces: '', name: '', about: { product: '', description: '' }, open: false }
}

export const quick = reactive<QuickState>(fresh())

/** The sample order, as a first visit meets it. */
export function backToSample() {
  Object.assign(quick, { ...fresh(), open: quick.open })
}

/** A new visit's quick check: the sample, with "See how it's figured" closed. Signing out ends the visit, so the next
 * person to sign in on this page meets the sample, never the last person's order. */
export function newVisit() {
  Object.assign(quick, fresh())
}

/** An empty order of the person's own: one blank seam, as Calculate's "Start my own order" leaves one blank row. */
export function startOwnOrder(catalogIds: string[], system: Units = units.value) {
  Object.assign(quick, { ...fresh(), sample: false, seams: [line(newSeam(system, catalogIds))], open: quick.open })
}

// A seam with nothing typed in its length, density and thickness follows the units switch; a seam already typed keeps
// the units it was typed in, as a row does in Calculate.
watch(units, (system) => {
  const to = entryUnits(system)
  for (const seam of quick.seams) {
    if (!seam.length && !seam.density && !seam.thickness)
      Object.assign(seam, { lengthUnit: to.length, densityUnit: to.density, thicknessUnit: to.thickness })
  }
})
