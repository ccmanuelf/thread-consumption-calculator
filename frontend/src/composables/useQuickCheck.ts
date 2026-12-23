import type { Units } from '@/lib/units'
import { reactive } from 'vue'

// What the quick check holds while the person moves between tabs: the screen itself is drawn only while its tab is
// open, so it keeps its order here, for this visit. A new visit starts on the sample, as Calculate does.
export interface QuickState {
  /** 'sample', 'saved:<id>', or '' before a garment is picked. */
  garment: string
  pieces: string
  fabric: string
  /** The fabric thickness's unit; '' follows the units switch (in, or mm under the metric switch). */
  fabricUnit: string
  /** Thread on hand by thread item, kept per unit system, since a weight typed in pounds is not one in grams. */
  onHand: Record<Units, Record<string, string>>
  /** The sample order, untouched: its note shows. */
  sample: boolean
  /** "See how it's figured" is open. */
  open: boolean
}

function fresh(): QuickState {
  return { garment: 'sample', pieces: '', fabric: '', fabricUnit: '', onHand: { us: {}, metric: {} }, sample: true, open: false }
}

export const quick = reactive<QuickState>(fresh())

/** The sample order, as a first visit meets it. */
export function backToSample() {
  Object.assign(quick, { ...fresh(), open: quick.open })
}

/** An empty order of the person's own: no garment picked yet, nothing typed. */
export function startOwnOrder() {
  Object.assign(quick, { ...fresh(), garment: '', sample: false, open: quick.open })
}
