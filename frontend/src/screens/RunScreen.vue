<script setup lang="ts">
import type { Lang, OneRunChange, SavedResult, Settings } from '@/api'
import type { About, Row } from '@/lib/operations'
import type { PasteField, PasteProblem } from '@/lib/paste'
import {
  IconClipboardList,
  IconClipboardText,
  IconChevronRight,
  IconDeviceFloppy,
  IconEraser,
  IconPlus,
  IconSettings,
  IconShoppingBag,
  IconX,
} from '@tabler/icons-vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { toast } from 'vue-sonner'
import CalcLayout from '@/components/calc/CalcLayout.vue'
import GuideHint from '@/components/calc/GuideHint.vue'
import GuideSwitch from '@/components/calc/GuideSwitch.vue'
import SampleNote from '@/components/calc/SampleNote.vue'
import ExportsPanel from '@/components/thread/ExportsPanel.vue'
import ItemsPanel from '@/components/thread/ItemsPanel.vue'
import ResultDetails from '@/components/thread/ResultDetails.vue'
import ThreadAnswer from '@/components/thread/ThreadAnswer.vue'
import { api, ApiError } from '@/api'
import { useGuide } from '@/composables/useGuide'
import { useUndoNote } from '@/composables/useUndoNote'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'
import { fromInputs, isBlankOrder, missingLength, newRow, numberOf, oneRunValue, readyToRun, sampleOrder, toInputs, unreadableFields } from '@/lib/operations'
import { isRowPaste, readRows } from '@/lib/paste'
import { className, pathName, settingTargets, targetOf } from '@/lib/names'
import { shippedName } from '@/lib/shipped'
import { firstItems } from '@/lib/simple'
import { defaultInUnit, entryUnits } from '@/lib/units'

// The Run screen in the calculator look: the answer leads and updates while the person types (nothing is saved until
// they press Save); a seam needs only its length, and every other field falls back to a default that the result
// names. A new person meets the sample order from a published study, with the guide on.
const props = defineProps<{ settings: Settings, canChangeForOneRun: boolean, canApprove: boolean }>()
const emit = defineEmits<{ saved: [], approved: [] }>()

const { t, te } = useI18n()
const guide = useGuide('thread-consumption-calculator')
const undoNote = useUndoNote()

const catalog = computed(() => (props.settings.catalog ?? []) as { id: string, name: string, color?: string | null }[])
// A shipped name (an example thread item, an event, a color) reads in the page's language; a name someone wrote as is.
const named = (text: unknown) => shippedName(text, language.value)
const itemOptions = computed(() => catalog.value.map(item => ({ value: item.id, label: item.color ? `${named(item.name)} (${named(item.color)})` : named(item.name) })))
const defaults = computed(() => props.settings.defaults ?? {})
const classOptions = computed(() => {
  const classes = [...Object.keys(props.settings.coefficients?.rows ?? {}), ...Object.keys(props.settings.safety ?? {})]
  const fallback = String(defaults.value.stitch_class?.value ?? '')
  return [{ value: '', label: t('run.useDefaultIs', { value: fallback ? className(fallback, t, te) : '' }) }, ...[...new Set(classes)].sort().map(c => ({ value: c, label: className(c, t, te) }))]
})
const classList = computed(() => classOptions.value.slice(1).map(o => o.value))
const eventOptions = computed(() => ((props.settings.events ?? []) as { id: string, name: string }[]).map(e => ({ value: e.id, label: named(e.name) })))
const machineOptions = computed(() => ((props.settings.machines ?? []) as { id: string, name: string, maps_to: string }[])
  .map(m => ({ value: m.id, label: `${named(m.name)}: ${className(m.maps_to, t, te)}` })))
const libraryOptions = computed(() => ((props.settings.measured_library ?? []) as { id: string, name: string, stitch_class: string }[])
  .map(m => ({ value: m.id, label: `${named(m.name)}: ${className(m.stitch_class, t, te)}` })))
const lengthUnits = ['in', 'cm', 'mm', 'm', 'yd']
const densityUnits = ['SPI', 'st/cm']
const thicknessUnits = ['in', 'mm']
const pathOptions = computed(() => [
  { value: '', label: t('run.useDefaultIs', { value: pathName(String(defaults.value.ratio_path?.value ?? 'parametric'), t, te) }) },
  ...(['parametric', 'table', 'measured'] as const).map(p => ({ value: p, label: pathName(p, t, te) })),
])
const methodOptions = computed(() => (['ratio', 'unravel', 'weighing', 'library'] as const).map(m => ({ value: m, label: t(`run.method.${m}`) })))
// A blank density or thickness takes the default; its hint reads in the unit the row has picked (lib/units.ts
// defaultInUnit), so a metric row says 4.72 st/cm and 1 mm rather than 12 SPI and 0.0394 in.
const defaultIn = (entry: { value?: unknown, unit?: string } | undefined, unit: string) => defaultInUnit(entry, unit, language.value)
const densityDefault = (row: Row) => defaultIn(defaults.value.density, row.densityUnit)
const thicknessDefault = (row: Row) => defaultIn(defaults.value.thickness, row.thicknessUnit)

// ----------------------------------------------------------------- the order
let nextId = 1
type Line = Row & { id: number }
function blank(kind: Row['kind']): Line {
  // The thread items a new row gets are the ones the quick check gives a new seam (lib/simple.ts firstItems).
  const row = newRow(kind, entryUnits(units.value), firstItems(catalog.value.map(item => item.id)))
  if (kind === 'event')
    row.event = eventOptions.value[0]?.value ?? ''
  return { ...row, id: nextId++ }
}
const withId = (row: Row): Line => ({ ...row, id: nextId++ })

const orderName = ref('')
const product = ref('')
const description = ref('')
const about = () => ({ product: product.value, description: description.value })
const quantity = ref('')
const rows = ref<Line[]>([blank('seam')])
const changes = ref<{ path: string, value: string, other?: boolean }[]>([])
const sample = ref(false)
// The sample's thread item is not in this catalog: the sample note says which item its rows use instead.
const sampleItemMissing = ref(false)
const sampleSource = computed(() => sampleItemMissing.value
  ? `${t('sample.source')} ${t('sample.noItem', { item: itemOptions.value[0]?.label ?? '' })}`
  : t('sample.source'))
const pasteProblems = ref<Record<string, PasteProblem>>({})

function sampleWords() {
  return { order: t('sample.order'), row: (c: string) => t(`sample.rows.${c}`), product: t('sample.product'), description: t('sample.description') }
}
function loadSampleInto() {
  const s = sampleOrder(kind => blank(kind), catalog.value.map(i => i.id), sampleWords())
  orderName.value = s.name
  product.value = s.about.product
  description.value = s.about.description
  quantity.value = s.quantity
  rows.value = s.rows.map(withId)
  changes.value = []
  sample.value = true
  sampleItemMissing.value = s.itemMissing
}

// Set once the quick check has filled the order in: the last saved inputs, read on mount, then no longer replace it.
let filled = false
onMounted(async () => {
  const { inputs } = await api.lastInputs()
  if (filled)
    return
  if (inputs && inputs.operations?.length) {
    const restored = fromInputs(inputs, blank('seam'))
    orderName.value = restored.name
    product.value = restored.about.product
    description.value = restored.about.description
    quantity.value = restored.quantity
    rows.value = restored.rows.map(withId)
  }
  else {
    loadSampleInto()
  }
})

// A new row follows the units switch; rows already typed keep the units they were typed in.
watch(units, () => {
  for (const row of rows.value) {
    if (!row.length && !row.density && !row.thickness)
      Object.assign(row, { lengthUnit: entryUnits(units.value).length, densityUnit: entryUnits(units.value).density, thicknessUnit: entryUnits(units.value).thickness })
  }
})

// ----------------------------------------------------------------- the live answer
const view = ref<SavedResult | null>(null)
const problems = ref<string[]>([])
const saving = ref(false)
// The saved result's number while the inputs are unchanged since Save: Save then reads "Saved" and waits for a change,
// and a new language or unit system reloads that saved result instead of working out an unsaved one.
const savedId = ref<number | null>(null)

function oneRun(): OneRunChange[] {
  if (!props.canChangeForOneRun)
    return []
  return changes.value.filter(c => c.path.trim()).map(c => ({
    path: c.path.trim(),
    value: oneRunValue(c.path.trim(), c.value, props.settings),
  }))
}

function unreadableText() {
  return unreadableFields(quantity.value, rows.value).map(u => u.row === 0
    ? t('run.notANumber', { field: t('run.field.quantity') })
    : t('run.notANumberRow', { row: u.row, field: t(`run.field.${u.field}`) }))
}

let timer: ReturnType<typeof setTimeout> | undefined
let asked = 0
watch([orderName, product, description, quantity, rows, changes], () => {
  savedId.value = null
}, { deep: true, flush: 'sync' })
watch([orderName, product, description, quantity, rows, changes, language, units], () => {
  clearTimeout(timer)
  if (!readyToRun(quantity.value, rows.value)) {
    asked++
    view.value = null
    problems.value = unreadableText()
    return
  }
  timer = setTimeout(refresh, 250)
}, { deep: true })
onBeforeUnmount(() => clearTimeout(timer))

async function refresh() {
  const mine = ++asked
  try {
    const answer = savedId.value !== null
      ? await api.result(savedId.value, language.value as Lang, units.value)
      : await api.preview(toInputs(orderName.value, quantity.value, rows.value, about()), oneRun(), language.value as Lang, units.value)
    if (mine !== asked)
      return
    view.value = answer
    problems.value = []
  }
  catch (error) {
    if (mine !== asked)
      return
    view.value = null
    problems.value = error instanceof ApiError ? error.problems : [String(error)]
  }
}

async function save() {
  if (savedId.value !== null || saving.value)
    return
  if (!readyToRun(quantity.value, rows.value)) {
    problems.value = unreadableText()
    return
  }
  saving.value = true
  try {
    const saved = await api.run(toInputs(orderName.value, quantity.value, rows.value, about()), oneRun(), language.value as Lang, units.value)
    asked++
    view.value = saved
    savedId.value = saved.id
    problems.value = []
    toast.success(t('run.saved', { id: saved.id }))
    emit('saved')
  }
  catch (error) {
    problems.value = error instanceof ApiError ? error.problems : [String(error)]
  }
  finally {
    saving.value = false
  }
}

// ----------------------------------------------------------------- the guide (rule 13)
const nextRow = computed(() => missingLength(rows.value))
const hint = computed(() => {
  if (sample.value)
    return t('guideHint.sample')
  if (nextRow.value !== -1)
    return t('guideHint.length', { row: nextRow.value + 1 })
  if (problems.value.length)
    return t('guideHint.fix')
  return view.value?.id ? t('guideHint.saved') : t('guideHint.done')
})
const isNext = (index: number) => guide.isOn.value && !sample.value && nextRow.value === index
const describedBy = (index: number) => (isNext(index) ? 'run-guide' : undefined)

// ----------------------------------------------------------------- edits, the sample and clearing (rules 14, 15)
// Any change, one value included, makes the order the person's own.
function edited() {
  sample.value = false
  undoNote.edited()
}
const snapshot = () => ({
  name: orderName.value,
  about: about(),
  quantity: quantity.value,
  rows: rows.value.map(row => ({ ...row })),
  changes: changes.value.map(c => ({ ...c })),
  sample: sample.value,
})
function restore(saved: ReturnType<typeof snapshot>) {
  orderName.value = saved.name
  product.value = saved.about.product
  description.value = saved.about.description
  quantity.value = saved.quantity
  rows.value = saved.rows
  changes.value = saved.changes
  sample.value = saved.sample
  pasteProblems.value = {}
}
const isEmpty = computed(() => isBlankOrder(orderName.value, quantity.value, rows.value, about()))

function loadSample() {
  const saved = snapshot()
  const hadOwn = !sample.value && !isEmpty.value
  loadSampleInto()
  if (hadOwn)
    undoNote.show({ text: t('run.sampleLoaded'), undoLabel: t('run.undoSample'), undo: () => restore(saved), dropOnEdit: true })
}

function startOwn() {
  const saved = snapshot()
  const wasSample = sample.value
  orderName.value = ''
  product.value = ''
  description.value = ''
  quantity.value = ''
  rows.value = [blank('seam')]
  changes.value = []
  sample.value = false
  pasteProblems.value = {}
  if (!wasSample)
    undoNote.show({ text: t('run.cleared'), undoLabel: t('run.undoClear'), undo: () => restore(saved), dropOnEdit: true })
  nextTick(() => document.getElementById(fieldId(rows.value[0]!, 'length'))?.focus())
}

// The quick check's "Open the full planner": its order becomes this screen's, rows, names and quantity as the
// quick check sent them (lib/simple.ts plannerOrder), so this screen's live answer is worked out from the same request.
// An order of the person's own that it replaces comes back with Undo.
function fill(order: { name: string, about: About, quantity: string, rows: Row[], sample: boolean, itemMissing: boolean }) {
  filled = true
  const saved = snapshot()
  const hadOwn = !sample.value && !isEmpty.value
  orderName.value = order.name
  product.value = order.about.product
  description.value = order.about.description
  quantity.value = order.quantity
  rows.value = order.rows.map(row => withId({ ...row }))
  changes.value = []
  sample.value = order.sample
  sampleItemMissing.value = order.itemMissing
  pasteProblems.value = {}
  if (hadOwn)
    undoNote.show({ text: t('run.quickLoaded'), undoLabel: t('run.undoQuick'), undo: () => restore(saved), dropOnEdit: true })
}
defineExpose({ fill })

// Clearing the person's own order asks first, in the bar itself; "Keep editing" takes the focus.
const asking = ref(false)
const clearButton = ref<HTMLButtonElement | null>(null)
const keepButton = ref<HTMLButtonElement | null>(null)
async function askClear() {
  asking.value = true
  await nextTick()
  keepButton.value?.focus()
}
async function keepEditing() {
  asking.value = false
  await nextTick()
  clearButton.value?.focus()
}
function confirmClear() {
  asking.value = false
  startOwn()
}
function questionLeft(event: FocusEvent) {
  if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null))
    asking.value = false
}

// ----------------------------------------------------------------- rows, Enter and paste (rule 17)
const fieldId = (row: Line, key: string) => `op-${row.id}-${key}`
async function addRow(kind: Row['kind'], focus = true) {
  rows.value.push(blank(kind))
  edited()
  if (focus) {
    await nextTick()
    document.getElementById(fieldId(rows.value.at(-1)!, kind === 'seam' ? 'length' : 'event'))?.focus()
  }
}
function removeRow(index: number) {
  const saved = snapshot()
  rows.value.splice(index, 1)
  edited()
  undoNote.show({ text: t('run.rowRemoved', { row: index + 1 }), undoLabel: t('run.undoRow', { row: index + 1 }), undo: () => restore(saved) })
}
function onEnter(event: KeyboardEvent, index: number) {
  if (event.isComposing || index !== rows.value.length - 1)
    return
  event.preventDefault()
  addRow('seam')
}
function removeChange(index: number) {
  changes.value.splice(index, 1)
  edited()
}
function addChange() {
  changes.value.push({ path: '', value: '' })
  edited()
}
// A one-run change names its setting from a list of plain names; a setting the list does not hold (a table value,
// say) is still reachable by its path, under "Another setting".
const OTHER = '__other'
// Picked in two steps: the default, thread item or event by name, then (for an item or event) which of its values.
const oneRunTargets = computed(() => settingTargets(props.settings, t, te, props.canChangeForOneRun, named))
const targetFor = (path: string) => oneRunTargets.value.find(o => o.value === targetOf(path))
const listed = (path: string) => {
  const target = targetFor(path)
  return Boolean(target && (target.fields.length ? target.fields.some(f => f.value === path) : target.value === path))
}
function pickOf(change: { path: string, other?: boolean }) {
  if (change.other)
    return OTHER
  if (!change.path || listed(change.path))
    return targetOf(change.path)
  return OTHER
}
function fieldsOf(change: { path: string, other?: boolean }) {
  return change.other ? [] : (targetFor(change.path)?.fields ?? [])
}
function pick(change: { path: string, other?: boolean }, value: string) {
  change.other = value === OTHER
  if (value === OTHER) {
    change.path = listed(change.path) ? '' : change.path
  }
  else {
    const fields = oneRunTargets.value.find(o => o.value === value)?.fields ?? []
    change.path = fields.length ? (fields.find(f => f.value === change.path)?.value ?? fields[0]!.value) : value
  }
  edited()
}
function pickField(change: { path: string }, value: string) {
  change.path = value
  edited()
}

// "Fine-tune this seam" holds density, thickness and where the ratio comes from: folded on every seam, the sample's
// included, so a seam reads as its name, stitch, length and count. Its line says how many of them hold a value; it
// opens by itself only when a pasted value needs a look, and stays as the user leaves it.
const fineOpen = ref(new Set<number>())
const fineSet = (row: Line) => [row.density, row.thickness, row.path].filter(Boolean).length
const fineNeedsLook = (row: Line) => Boolean(pasteMessage(row, 'density') || pasteMessage(row, 'thickness'))
const isFineOpen = (row: Line) => fineOpen.value.has(row.id) || fineNeedsLook(row)
function onFineToggle(row: Line, event: Event) {
  const open = (event.target as HTMLDetailsElement).open
  if (open)
    fineOpen.value.add(row.id)
  else
    fineOpen.value.delete(row.id)
}

const pasteFields = computed<PasteField[]>(() => [
  { key: 'name', kind: 'text', names: ['name', 'operation', 'nombre', 'operación', t('run.name').toLowerCase()] },
  { key: 'stitchClass', kind: 'choice', options: classList.value, names: ['class', 'stitch class', 'clase', t('run.stitchClass').toLowerCase()] },
  { key: 'length', kind: 'number', decimals: true, names: ['length', 'seam length', 'largo', t('run.field.length').toLowerCase()] },
  { key: 'count', kind: 'number', decimals: true, names: ['count', 'times', 'veces', t('run.field.count').toLowerCase()] },
  { key: 'density', kind: 'number', decimals: true, names: ['density', 'spi', 'st/cm', 'puntadas', t('run.field.density').toLowerCase()] },
  { key: 'thickness', kind: 'number', decimals: true, names: ['thickness', 'grosor', t('run.field.thickness').toLowerCase()] },
])
function onPaste(event: ClipboardEvent) {
  const target = event.target as HTMLElement
  const key = target.dataset.key
  const text = event.clipboardData?.getData('text') ?? ''
  if (!key || !isRowPaste(text))
    return
  event.preventDefault()
  const pasted = readRows(text, pasteFields.value, key)
  if (!pasted.rows.length)
    return
  const saved = snapshot()
  const start = Math.max(0, rows.value.findIndex(row => fieldId(row, key) === target.id))
  let flagged = 0
  pasted.rows.forEach((p, i) => {
    if (start + i >= rows.value.length)
      rows.value.push(blank('seam'))
    const line = rows.value[start + i]!
    if (line.kind !== 'seam')
      return
    for (const [k, v] of Object.entries(p.values))
      (line as unknown as Record<string, string>)[k] = String(v)
    for (const [k, problem] of Object.entries(p.problems)) {
      pasteProblems.value[fieldId(line, k)] = problem
      flagged++
    }
  })
  edited()
  undoNote.show({
    text: [t('run.pasted', { rows: pasted.rows.length }, pasted.rows.length), flagged ? t('run.pastedFlagged', { count: flagged }, flagged) : ''].filter(Boolean).join(' '),
    undoLabel: t('run.undoPaste'),
    undo: () => restore(saved),
    keepFocus: true,
    dropOnEdit: true,
  })
}
function pasteMessage(row: Line, key: string) {
  const p = pasteProblems.value[fieldId(row, key)]
  return p ? t(`calc.paste.${p.code}`, { raw: p.raw }) : ''
}
</script>

<template>
  <div class="@container">
    <div class="shell-wrap gbar">
      <GuideSwitch :on="guide.isOn.value" @toggle="guide.toggle" />
      <button v-if="sample" type="button" class="obtn" data-testid="start-own" @click="startOwn">
        <IconEraser class="ic" aria-hidden="true" />{{ t('run.startOwn') }}
      </button>
      <template v-else>
        <button type="button" class="obtn" data-testid="load-sample" @click="loadSample">
          <IconClipboardText class="ic" aria-hidden="true" />{{ t('run.loadSample') }}
        </button>
        <button v-if="!isEmpty && !asking" ref="clearButton" type="button" class="obtn" data-testid="clear-order" @click="askClear">
          <IconEraser class="ic" aria-hidden="true" />{{ t('run.clear') }}
        </button>
        <span
          v-if="asking"
          class="conf"
          role="alertdialog"
          aria-labelledby="run-clear-question"
          data-testid="clear-question"
          @focusout="questionLeft"
          @keydown.escape="keepEditing"
        >
          <span id="run-clear-question">{{ t('run.clearQuestion') }}</span>
          <button type="button" class="obtn danger" data-testid="clear-yes" @click="confirmClear">{{ t('run.clear') }}</button>
          <button ref="keepButton" type="button" class="obtn" data-testid="clear-keep" @click="keepEditing">{{ t('run.keepEditing') }}</button>
        </span>
      </template>
    </div>

    <CalcLayout>
      <template #answer>
        <ThreadAnswer :view="view" :empty="t('answer.empty')" math-id="run-math">
          <template #note>
            <SampleNote :sample="sample" :source="sampleSource" />
          </template>
          <template #actions>
            <button v-if="view" type="button" class="obtn" :disabled="saving || savedId !== null" data-testid="save" @click="save">
              <IconDeviceFloppy class="ic" aria-hidden="true" />{{ savedId !== null ? t('run.savedButton') : t('run.save') }}
            </button>
          </template>
        </ThreadAnswer>
        <ExportsPanel v-if="view && view.id !== null" :id="view.id" />
      </template>

      <template #inputs>
        <form class="panel" data-testid="run-form" aria-labelledby="run-heading" @submit.prevent="save">
          <div class="ph">
            <h2 id="run-heading" class="hic"><IconClipboardList class="ic" aria-hidden="true" />{{ t('run.title') }}</h2>
          </div>
          <GuideHint v-if="guide.isOn.value" id="run-guide" :text="hint" />
          <p class="legend">{{ t('run.legend') }}</p>

          <ol class="ops" data-testid="operations-editor" @paste="onPaste">
            <li v-for="(row, index) in rows" :key="row.id" class="op" :data-row="index + 1">
              <div class="oph">
                <span class="opt">{{ t(row.kind === 'seam' ? 'run.seamRow' : 'run.eventRow', { row: index + 1 }) }}</span>
                <button type="button" class="ibtn" :aria-label="t('run.removeRow', { row: index + 1 })" @click="removeRow(index)">
                  <IconX class="ic" aria-hidden="true" />
                </button>
              </div>
              <div class="fields">
                <div class="f wide">
                  <label :for="fieldId(row, 'name')">{{ t('run.name') }}</label>
                  <input :id="fieldId(row, 'name')" v-model="row.name" data-key="name" @input="edited">
                </div>
                <template v-if="row.kind === 'seam'">
                  <div v-if="machineOptions.length" class="f wide">
                    <label :for="fieldId(row, 'machine')">{{ t('run.machine') }}</label>
                    <select :id="fieldId(row, 'machine')" v-model="row.machine" @change="edited">
                      <option value="">{{ t('run.noMachine') }}</option>
                      <option v-for="o in machineOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
                    </select>
                  </div>
                  <div class="f wide">
                    <label :for="fieldId(row, 'stitchClass')">{{ t('run.stitchClass') }}</label>
                    <select :id="fieldId(row, 'stitchClass')" v-model="row.stitchClass" data-key="stitchClass" :disabled="!!row.machine" @change="edited">
                      <option v-for="o in classOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
                    </select>
                    <span v-if="pasteMessage(row, 'stitchClass')" class="msg">{{ pasteMessage(row, 'stitchClass') }}</span>
                  </div>
                  <div class="f" :class="{ next: isNext(index) }">
                    <label :for="fieldId(row, 'length')">{{ t('run.field.length') }}<i aria-hidden="true">*</i></label>
                    <div class="pair">
                      <input
                        :id="fieldId(row, 'length')"
                        v-model="row.length"
                        data-key="length"
                        inputmode="decimal"
                        required
                        :aria-describedby="describedBy(index)"
                        :aria-invalid="pasteMessage(row, 'length') ? 'true' : undefined"
                        @input="edited"
                        @keydown.enter="onEnter($event, index)"
                      >
                      <select v-model="row.lengthUnit" :aria-label="t('run.lengthUnit')" @change="edited">
                        <option v-for="u in lengthUnits" :key="u" :value="u">{{ u }}</option>
                      </select>
                    </div>
                    <span v-if="pasteMessage(row, 'length')" class="msg">{{ pasteMessage(row, 'length') }}</span>
                  </div>
                  <div class="f">
                    <label :for="fieldId(row, 'count')">{{ t('run.field.count') }}</label>
                    <input :id="fieldId(row, 'count')" v-model="row.count" data-key="count" inputmode="decimal" :placeholder="t('run.defaultIs', { value: defaults.count?.value ?? 1 })" @input="edited">
                    <span v-if="pasteMessage(row, 'count')" class="msg">{{ pasteMessage(row, 'count') }}</span>
                  </div>
                </template>
                <template v-else>
                  <div class="f wide">
                    <label :for="fieldId(row, 'event')">{{ t('run.event') }}</label>
                    <select :id="fieldId(row, 'event')" v-model="row.event" @change="edited">
                      <option v-for="o in eventOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
                    </select>
                  </div>
                  <div class="f">
                    <label :for="fieldId(row, 'count')">{{ t('run.field.count') }}</label>
                    <input :id="fieldId(row, 'count')" v-model="row.count" inputmode="decimal" :placeholder="t('run.defaultIs', { value: defaults.count?.value ?? 1 })" @input="edited">
                  </div>
                </template>
                <div class="f wide">
                  <label :for="fieldId(row, 'needle')">{{ t('run.needleItem') }}</label>
                  <select :id="fieldId(row, 'needle')" v-model="row.needleItem" @change="edited">
                    <option v-for="o in itemOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
                  </select>
                </div>
                <div class="f wide">
                  <label :for="fieldId(row, 'looper')">{{ t(row.kind === 'event' ? 'run.bobbinItem' : 'run.looperItem') }}</label>
                  <select :id="fieldId(row, 'looper')" v-model="row.looperItem" @change="edited">
                    <option v-for="o in itemOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
                  </select>
                </div>
              </div>
              <details v-if="row.kind === 'seam'" class="fine" :open="isFineOpen(row)" data-testid="fine-tune" @toggle="onFineToggle(row, $event)">
                <summary>
                  <IconChevronRight class="ic chev" aria-hidden="true" />
                  <span>{{ t('run.fineTune') }}<span v-if="fineSet(row)" class="set" data-testid="fine-set"> · {{ t('run.fineSet', { n: fineSet(row) }, fineSet(row)) }}</span></span>
                </summary>
                <div class="fields">
                    <div class="f">
                      <label :for="fieldId(row, 'density')">{{ t('run.field.density') }}</label>
                      <div class="pair">
                        <input :id="fieldId(row, 'density')" v-model="row.density" data-key="density" inputmode="decimal" :placeholder="t('run.defaultIs', { value: densityDefault(row) })" @input="edited">
                        <select v-model="row.densityUnit" :aria-label="t('run.densityUnit')" @change="edited">
                          <option v-for="u in densityUnits" :key="u" :value="u">{{ u }}</option>
                        </select>
                      </div>
                      <span v-if="pasteMessage(row, 'density')" class="msg">{{ pasteMessage(row, 'density') }}</span>
                    </div>
                    <div class="f">
                      <label :for="fieldId(row, 'thickness')">{{ t('run.field.thickness') }}</label>
                      <div class="pair">
                        <input :id="fieldId(row, 'thickness')" v-model="row.thickness" data-key="thickness" inputmode="decimal" :placeholder="t('run.defaultIs', { value: thicknessDefault(row) })" @input="edited">
                        <select v-model="row.thicknessUnit" :aria-label="t('run.thicknessUnit')" @change="edited">
                          <option v-for="u in thicknessUnits" :key="u" :value="u">{{ u }}</option>
                        </select>
                      </div>
                      <span v-if="pasteMessage(row, 'thickness')" class="msg">{{ pasteMessage(row, 'thickness') }}</span>
                    </div>
                    <div class="f wide">
                      <label :for="fieldId(row, 'path')">{{ t('run.ratioPath') }}</label>
                      <select :id="fieldId(row, 'path')" v-model="row.path" @change="edited">
                        <option v-for="o in pathOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
                      </select>
                    </div>
                    <template v-if="row.path === 'measured'">
                      <div class="f">
                        <label :for="fieldId(row, 'method')">{{ t('run.method.label') }}</label>
                        <select :id="fieldId(row, 'method')" v-model="row.method" @change="edited">
                          <option v-for="o in methodOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
                        </select>
                      </div>
                      <div v-if="row.method === 'ratio'" class="f">
                        <label :for="fieldId(row, 'ratio')">{{ t('run.field.ratio') }}</label>
                        <input :id="fieldId(row, 'ratio')" v-model="row.ratio" inputmode="decimal" @input="edited">
                      </div>
                      <div v-if="row.method === 'library'" class="f wide">
                        <label :for="fieldId(row, 'library')">{{ t('run.libraryEntry') }}</label>
                        <select :id="fieldId(row, 'library')" v-model="row.libraryId" @change="edited">
                          <option value="">—</option>
                          <option v-for="o in libraryOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
                        </select>
                      </div>
                      <template v-if="row.method === 'unravel'">
                        <div class="f">
                          <label :for="fieldId(row, 'sample')">{{ t('run.field.sample') }}</label>
                          <div class="pair">
                            <input :id="fieldId(row, 'sample')" v-model="row.sample" inputmode="decimal" @input="edited">
                            <select v-model="row.sampleUnit" :aria-label="t('run.sampleUnit')" @change="edited">
                              <option v-for="u in lengthUnits" :key="u" :value="u">{{ u }}</option>
                            </select>
                          </div>
                        </div>
                        <div class="f">
                          <label :for="fieldId(row, 'needleLength')">{{ t('run.field.needleLength') }}</label>
                          <input :id="fieldId(row, 'needleLength')" v-model="row.needleLength" inputmode="decimal" @input="edited">
                        </div>
                        <div class="f">
                          <label :for="fieldId(row, 'looperLength')">{{ t('run.field.looperLength') }}</label>
                          <input :id="fieldId(row, 'looperLength')" v-model="row.looperLength" inputmode="decimal" @input="edited">
                        </div>
                      </template>
                      <template v-if="row.method === 'weighing'">
                        <div class="f">
                          <label :for="fieldId(row, 'sewn')">{{ t('run.field.sewn') }}</label>
                          <div class="pair">
                            <input :id="fieldId(row, 'sewn')" v-model="row.sewn" inputmode="decimal" @input="edited">
                            <select v-model="row.sewnUnit" :aria-label="t('run.sewnUnit')" @change="edited">
                              <option v-for="u in lengthUnits" :key="u" :value="u">{{ u }}</option>
                            </select>
                          </div>
                        </div>
                        <div class="f">
                          <label :for="fieldId(row, 'needleGrams')">{{ t('run.field.needleGrams') }}</label>
                          <input :id="fieldId(row, 'needleGrams')" v-model="row.needleGrams" inputmode="decimal" @input="edited">
                        </div>
                        <div class="f">
                          <label :for="fieldId(row, 'looperGrams')">{{ t('run.field.looperGrams') }}</label>
                          <input :id="fieldId(row, 'looperGrams')" v-model="row.looperGrams" inputmode="decimal" @input="edited">
                        </div>
                      </template>
                    </template>
                </div>
              </details>
            </li>
          </ol>
          <p class="legend tip">{{ t('run.pasteTip') }}</p>
          <div class="adds">
            <button type="button" class="obtn" data-testid="add-seam" @click="addRow('seam')">
              <IconPlus class="ic" aria-hidden="true" />{{ t('run.addSeam') }}
            </button>
            <button type="button" class="obtn" data-testid="add-event" @click="addRow('event')">
              <IconPlus class="ic" aria-hidden="true" />{{ t('run.addEvent') }}
            </button>
          </div>
          <h3 class="sub hic"><IconShoppingBag class="ic" aria-hidden="true" />{{ t('run.orderTitle') }}</h3>
          <p class="legend">{{ t('run.orderLegend') }}</p>
          <div class="fields two">
            <div class="f wide">
              <label for="run-product">{{ t('run.product') }}</label>
              <input id="run-product" v-model="product" maxlength="120" :placeholder="t('run.productHint')" @input="edited">
            </div>
            <div class="f wide">
              <label for="run-description">{{ t('run.description') }}</label>
              <textarea id="run-description" v-model="description" maxlength="240" rows="2" :placeholder="t('run.descriptionHint')" @input="edited" />
            </div>
          </div>
          <div class="fields two">
            <div class="f">
              <label for="run-name">{{ t('run.orderName') }}</label>
              <input id="run-name" v-model="orderName" maxlength="120" :placeholder="t('run.orderNameHint')" @input="edited">
            </div>
            <div class="f">
              <label for="run-quantity">{{ t('run.quantity') }}</label>
              <input id="run-quantity" v-model="quantity" inputmode="decimal" :placeholder="t('run.defaultIs', { value: defaults.order_quantity?.value ?? 1 })" @input="edited">
            </div>
          </div>


          <fieldset v-if="canChangeForOneRun" class="group" data-testid="one-run">
            <legend class="hic"><IconSettings class="ic" aria-hidden="true" />{{ t('run.oneRun.title') }}</legend>
            <p class="legend">{{ t('run.oneRun.hint') }}</p>
            <div v-for="(change, index) in changes" :key="index" class="orow">
              <div class="f pick">
                <label :for="`one-pick-${index}`">{{ t('run.oneRun.setting') }}</label>
                <select :id="`one-pick-${index}`" :value="pickOf(change)" @change="pick(change, ($event.target as HTMLSelectElement).value)">
                  <option value="" disabled>{{ t('run.oneRun.pick') }}</option>
                  <option v-for="o in oneRunTargets" :key="o.value" :value="o.value">{{ o.label }}</option>
                  <option :value="OTHER">{{ t('run.oneRun.other') }}</option>
                </select>
              </div>
              <div v-if="fieldsOf(change).length" class="f">
                <label :for="`one-field-${index}`">{{ t('run.oneRun.field') }}</label>
                <select :id="`one-field-${index}`" :value="change.path" @change="pickField(change, ($event.target as HTMLSelectElement).value)">
                  <option v-for="o in fieldsOf(change)" :key="o.value" :value="o.value">{{ o.label }}</option>
                </select>
              </div>
              <div v-if="pickOf(change) === OTHER" class="f">
                <label :for="`one-path-${index}`">{{ t('run.oneRun.path') }}</label>
                <input :id="`one-path-${index}`" v-model="change.path" placeholder="defaults.count.value" @input="edited">
              </div>
              <div class="f">
                <label :for="`one-value-${index}`">{{ t('run.oneRun.value') }}</label>
                <input :id="`one-value-${index}`" v-model="change.value" @input="edited">
              </div>
              <button type="button" class="ibtn" :aria-label="t('run.oneRun.remove', { n: index + 1 })" @click="removeChange(index)">
                <IconX class="ic" aria-hidden="true" />
              </button>
            </div>
            <button type="button" class="obtn self-start" @click="addChange">
              <IconPlus class="ic" aria-hidden="true" />{{ t('run.oneRun.add') }}
            </button>
          </fieldset>

          <div v-if="problems.length" role="alert" class="problem" data-testid="problems">
            <p>{{ t('run.problems') }}</p>
            <ul>
              <li v-for="problem in problems" :key="problem">{{ problem }}</li>
            </ul>
          </div>
        </form>
      </template>

      <template #side>
        <ItemsPanel :view="view" />
      </template>

      <div v-if="view" class="shell-wrap">
        <ResultDetails :view="view" math-id="run-math" :can-approve="canApprove" :with-exports="false" @approved="emit('approved')" />
      </div>
    </CalcLayout>
  </div>
</template>

<style scoped>
.gbar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; padding-block: 12px 4px; }
.conf { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 8px; min-height: 44px; font-size: 14px; font-weight: 600; color: var(--foreground); border: 1px solid var(--warning-line); background: var(--warning-soft); border-radius: 12px; padding: 4px 4px 4px 12px; }
.conf .obtn { min-height: 36px; }
.obtn.danger { border-color: var(--warning); color: var(--warning); }
.panel { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-xl); padding: 20px; }
.ph { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.ph h2 { font-size: 17px; font-weight: 700; }
.hic { display: inline-flex; align-items: center; gap: 8px; font-weight: 700; }
.hic :deep(svg) { color: var(--subtle-foreground); }
.legend { font-size: 14px; color: var(--subtle-foreground); margin: 2px 0 12px; }
.legend.tip { margin-top: 10px; }
.sub { font-size: 15px; margin: 18px 0 2px; }
.fine { margin-top: 6px; }
.fine summary { cursor: pointer; font-size: 14px; font-weight: 600; color: var(--muted-foreground); min-height: 32px; display: flex; align-items: center; gap: 6px; list-style: none; }
.fine summary::-webkit-details-marker { display: none; }
.fine summary .chev { flex: none; transition: transform var(--duration-fast); }
.fine[open] summary .chev { transform: rotate(90deg); }
.fine summary .set { font-weight: 500; color: var(--foreground); }
.fine summary:focus-visible { outline: 2px solid var(--ring); outline-offset: 2px; border-radius: 6px; }
.fine[open] summary { margin-bottom: 8px; }
.fields { display: grid; grid-template-columns: repeat(auto-fill, minmax(17rem, 1fr)); gap: 10px 12px; margin-bottom: 8px; }
.fields.two { grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); margin-bottom: 14px; }
.f { display: flex; flex-direction: column; justify-content: flex-end; min-width: 0; }
.f.wide { grid-column: 1 / -1; }
.f label { font-size: 14px; font-weight: 500; color: var(--muted-foreground); margin-bottom: 4px; line-height: 1.3; }
.f label i { color: var(--warning); font-style: normal; margin-left: 2px; }
.f textarea { width: 100%; border: 1px solid var(--input); border-radius: 9px; background: var(--card); padding: 8px 10px; font: inherit; font-size: 16px; color: var(--foreground); min-width: 0; resize: vertical; }
.f textarea::placeholder { color: var(--subtle-foreground); }
.f textarea:focus { outline: 2px solid var(--ring); outline-offset: 2px; border-color: var(--ring); }
.f input, .f select { width: 100%; height: 42px; border: 1px solid var(--input); border-radius: 9px; background: var(--card); padding: 0 10px; font-size: 16px; color: var(--foreground); min-width: 0; }
.f input[inputmode="decimal"] { text-align: right; }
.f input::placeholder { color: var(--subtle-foreground); }
.f input:hover, .f select:hover { border-color: var(--subtle-foreground); }
.f input:focus, .f select:focus { outline: 2px solid var(--ring); outline-offset: 2px; border-color: var(--ring); }
.f select:disabled { opacity: 0.6; }
.pair { display: grid; grid-template-columns: minmax(0, 1fr) 5.2rem; gap: 6px; }
.f.next .pair input { background: var(--secondary); border-left: 4px solid var(--chart-1); padding-left: 8px; }
.f .msg { font-size: 13px; color: var(--warning); margin-top: 3px; }
.ops { display: flex; flex-direction: column; gap: 12px; margin: 0; padding: 0; list-style: none; }
.op { border: 1px solid var(--border); border-radius: 12px; padding: 10px 14px 6px; }
.oph { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }
.opt { font-weight: 700; font-size: 15px; }
.adds { display: flex; flex-wrap: wrap; gap: 8px; }
.group { display: flex; flex-direction: column; gap: 6px; border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px 14px; margin-top: 14px; }
.group legend { padding: 0 6px; font-size: 15px; }
.orow { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; margin-bottom: 8px; }
.orow > .f { flex: 1 1 12rem; }
.orow > .f.pick { flex-basis: 100%; }
.problem { margin: 12px 0 0; padding: 10px 12px; border-radius: 10px; border: 1px solid var(--warning-line); background: var(--warning-soft); color: var(--foreground); font-size: 15px; }
.problem p { margin: 0 0 4px; font-weight: 600; }
.problem ul { margin: 0; padding-left: 20px; }
@container (max-width: 700px) {
  .panel { padding: 14px; border-radius: var(--radius); }
  .gbar { gap: 8px; padding-block: 8px 0; }
  /* Every field, choice and fold a full tap target, and no text under 14 px. */
  .f input, .f select { height: 44px; }
  .fine summary { min-height: 44px; }
  .conf .obtn { min-height: 44px; }
  .f .msg { font-size: 14px; }
}
/* On a phone each field takes the row, so a default in grey and a long stitch class or ratio choice read whole. */
@container (max-width: 480px) {
  .fields, .fields.two { grid-template-columns: minmax(0, 1fr); }
  .op { padding: 8px 6px 4px; }
  .panel { padding: 10px; }
}
</style>
