<script setup lang="ts">
import type { Lang, SavedResult, SavedSummary, Settings } from '@/api'
import type { Formula } from '@/lib/formula'
import type { Garment, OnHand } from '@/lib/simple'
import type { Row } from '@/lib/operations'
import { IconArrowRight, IconChevronDown, IconMathFunction, IconWeight } from '@tabler/icons-vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AnswerCard from '@/components/calc/AnswerCard.vue'
import FormulaLine from '@/components/calc/FormulaLine.vue'
import MathStep from '@/components/calc/MathStep.vue'
import SampleNote from '@/components/calc/SampleNote.vue'
import { api, ApiError } from '@/api'
import { backToSample, quick, startOwnOrder } from '@/composables/useQuickCheck'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'
import { add, formula, quantity } from '@/lib/formula'
import { newRow, numberOf, readyToRun } from '@/lib/operations'
import { shippedName, sampleText } from '@/lib/shipped'
import { compareOnHand, garmentAnswer, orderAnswer, plannerOrder, quickInputs, sampleGarment, savedGarment } from '@/lib/simple'
import { defaultInUnit, entryUnits, figure, weightUnit } from '@/lib/units'

// The quick check, the first screen for every role: one floor question, a few inputs a supervisor already knows, one
// big answer. Everything else is the site's settings, the same ones Calculate uses: the order goes to Calculate's own
// live-answer route as the very request Calculate sends for it (lib/simple.ts), and every figure here is read from
// that answer. "See how it's figured" shows what the run used and the backend's own math; Calculate, with this order
// filled in, is one press away.
const props = defineProps<{ settings: Settings, canRun: boolean }>()
const emit = defineEmits<{
  openPlanner: [order: ReturnType<typeof plannerOrder> & { sample: boolean, itemMissing: boolean }]
  openSaved: []
}>()

const { t } = useI18n()

// ----------------------------------------------------------------- the garments to pick from
const catalog = computed(() => (props.settings.catalog ?? []) as { id: string }[])
function make(kind: Row['kind']): Row {
  // A new row as Calculate makes one: the units switch's entry units and the catalog's first thread items.
  return newRow(kind, entryUnits(units.value), { needle: catalog.value[0]?.id ?? '', looper: catalog.value[1]?.id ?? catalog.value[0]?.id ?? '' })
}
const sample = computed(() => sampleGarment(make, catalog.value.map(i => i.id), {
  order: t('sample.order'),
  row: (c: string) => t(`sample.rows.${c}`),
  product: t('sample.product'),
  description: t('sample.description'),
}))

// Saved results, newest first: each product's newest one is its garment.
const saved = ref<SavedSummary[]>([])
const savedLabel = (row: SavedSummary) => sampleText(row.order.product || row.order.name, language.value) || t('quick.savedGarment', { id: row.id })
const choices = computed(() => {
  const seen = new Set<string>()
  const list = [{ key: 'sample', label: t('sample.product'), note: t('quick.sampleGarment') }]
  for (const row of saved.value) {
    const label = savedLabel(row)
    if (seen.has(label))
      continue
    seen.add(label)
    list.push({ key: `saved:${row.id}`, label, note: t('quick.savedGarment', { id: row.id }) })
  }
  return list
})
const loaded = ref<Record<string, Garment>>({})
const garment = computed<Garment | null>(() => (quick.garment === 'sample' ? sample.value : loaded.value[quick.garment] ?? null))
const garmentLabel = computed(() => choices.value.find(c => c.key === quick.garment)?.label ?? '')

async function loadGarment(key: string) {
  if (!key.startsWith('saved:') || loaded.value[key])
    return
  const id = Number(key.slice('saved:'.length))
  try {
    const result = await api.result(id, language.value as Lang, units.value)
    loaded.value = { ...loaded.value, [key]: savedGarment(id, result.inputs, make('seam')) }
  }
  catch (error) {
    problems.value = error instanceof ApiError ? error.problems : [String(error)]
  }
}

onMounted(async () => {
  if (!props.canRun)
    return
  try {
    saved.value = await api.results()
  }
  catch {
    saved.value = []
  }
  // A garment picked on an earlier visit to this tab that is no longer listed goes back to none picked.
  if (quick.garment.startsWith('saved:') && !choices.value.some(c => c.key === quick.garment))
    quick.garment = ''
  await loadGarment(quick.garment)
})

const fabricUnit = computed(() => quick.fabricUnit || entryUnits(units.value).thickness)
const defaults = computed(() => props.settings.defaults ?? {})
const order = computed(() => (garment.value
  ? { garment: garment.value, pieces: quick.pieces, fabric: quick.fabric, fabricUnit: fabricUnit.value }
  : null))

// Any change makes the order the person's own, as in Calculate.
function edited() {
  quick.sample = false
}
async function pick(key: string) {
  if (quick.garment === key)
    return
  quick.garment = key
  edited()
  await loadGarment(key)
}
// Typed fabric keeps the unit it was typed in, as a typed row does in Calculate when the units switch changes.
function onFabric() {
  if (!quick.fabricUnit)
    quick.fabricUnit = entryUnits(units.value).thickness
  edited()
}
function setFabricUnit(event: Event) {
  quick.fabricUnit = (event.target as HTMLSelectElement).value
  edited()
}

// ----------------------------------------------------------------- the answer, from Calculate's own route
const view = ref<SavedResult | null>(null)
const problems = ref<string[]>([])
let asked = 0
let timer: ReturnType<typeof setTimeout> | undefined

function unreadable(): string[] {
  const out: string[] = []
  if (Number.isNaN(numberOf(quick.pieces)))
    out.push(t('run.notANumber', { field: t('quick.pieces') }))
  if (Number.isNaN(numberOf(quick.fabric)))
    out.push(t('run.notANumber', { field: t('quick.fabric') }))
  return out
}

watch([order, language, units], () => {
  clearTimeout(timer)
  const planned = order.value ? plannerOrder(order.value) : null
  if (!props.canRun || !planned || unreadable().length || !readyToRun(planned.quantity, planned.rows)) {
    asked++
    view.value = null
    problems.value = unreadable()
    return
  }
  timer = setTimeout(refresh, 250)
}, { deep: true, immediate: true })
onBeforeUnmount(() => clearTimeout(timer))

async function refresh() {
  if (!order.value)
    return
  const mine = ++asked
  try {
    // Never a one-run change: Calculate holds those, for a PowerUser or Admin.
    const answer = await api.preview(quickInputs(order.value), [], language.value as Lang, units.value)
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

// ----------------------------------------------------------------- reading the answer
const results = computed(() => view.value?.results ?? null)
const unit = computed(() => weightUnit(units.value))
const answer = computed(() => (results.value ? orderAnswer(results.value.items, units.value, language.value) : null))
const perGarment = computed(() => (results.value ? garmentAnswer(results.value.items, units.value, language.value) : ''))
const second = computed(() => {
  if (!results.value)
    return ''
  const n = results.value.order.quantity
  return t('quick.second', { weight: perGarment.value, unit: unit.value, quantity: t('answer.garments', { n: figure(n, 0, language.value) }, n === 1 ? 1 : 2) })
})
const quantityIsDefault = computed(() => results.value?.order.quantity_source === 'default')

const onHandOf = (item: string) => quick.onHand[units.value][item] ?? ''
function setOnHand(item: string, event: Event) {
  quick.onHand[units.value] = { ...quick.onHand[units.value], [item]: (event.target as HTMLInputElement).value }
  edited()
}
const checks = computed(() => (answer.value?.items ?? []).map(line => ({
  ...line,
  onHand: compareOnHand(onHandOf(line.item), line.orderValue, line.orderPlaces, language.value) as OnHand,
})))
const compared = computed(() => checks.value.filter(c => c.onHand.kind === 'enough' || c.onHand.kind === 'short' || c.onHand.kind === 'exact'))
const short = computed(() => compared.value.filter(c => c.onHand.kind === 'short'))
// One verdict for the order: for one thread item, its own sentence; for several, once every item has been compared.
const verdict = computed(() => {
  if (!checks.value.length || compared.value.length !== checks.value.length)
    return null
  if (checks.value.length === 1) {
    const only = checks.value[0]!.onHand as { kind: 'enough' | 'short' | 'exact', difference: string }
    return { tone: only.kind === 'short' ? 'short' : 'ok', text: t(`quick.${only.kind}`, { x: only.difference, unit: unit.value }) }
  }
  return short.value.length
    ? { tone: 'short', text: t('quick.someShort', { n: short.value.length }, short.value.length) }
    : { tone: 'ok', text: t('quick.allEnough') }
})
function lineCheck(onHand: OnHand) {
  if (onHand.kind === 'enough')
    return t('quick.lineEnough', { x: onHand.difference, unit: unit.value })
  if (onHand.kind === 'short')
    return t('quick.lineShort', { x: onHand.difference, unit: unit.value })
  return onHand.kind === 'exact' ? t('quick.lineExact') : ''
}

// ----------------------------------------------------------------- the sample
const sampleSource = computed(() => sample.value.itemMissing
  ? `${t('sample.source')} ${t('sample.noItem', { item: shippedName((props.settings.catalog ?? [])[0]?.name, language.value) })}`
  : t('sample.source'))
const isSample = computed(() => quick.sample && quick.garment === 'sample')
async function startOwn() {
  startOwnOrder()
  await nextTick()
  document.querySelector<HTMLButtonElement>('[data-testid="quick-garments"] button')?.focus()
}
function bringBack() {
  backToSample()
}

// ----------------------------------------------------------------- how it's figured
// What the run used, read from the answer: the garments, the thickness and density each seam took (marked where a
// site setting filled a blank), each thread item's tex and waste %, and the settings version.
const uses = computed(() => {
  const r = results.value
  if (!r || !view.value)
    return []
  const mark = (text: string, source: string) => (source === 'default' ? t('quick.default', { value: text }) : text)
  const distinct = (name: string) => [...new Set(r.operations.flatMap(op => op.values.filter(v => v.name === name)
    .map(v => mark(`${v.shown ?? v.value} ${v.unit_shown ?? v.unit}`.trim(), v.source))))].join(' · ')
  const out = [
    { key: 'garment', label: t('quick.garment'), value: garmentLabel.value },
    { key: 'pieces', label: t('quick.pieces'), value: mark(figure(r.order.quantity, 0, language.value), r.order.quantity_source) },
    { key: 'thickness', label: t('run.field.thickness'), value: distinct('material thickness') },
    { key: 'density', label: t('run.field.density'), value: distinct('stitch density') },
    ...r.items.map(line => ({ key: `item-${line.item}`, label: line.name, value: t('quick.itemUses', { tex: figure(line.tex, 1, language.value), waste: figure(line.waste_percent, 1, language.value) }) })),
    { key: 'version', label: t('quick.version'), value: String(view.value.settings_version) },
  ]
  return out.filter(u => u.value)
})
// With several thread items, the answer adds their order weights as the card shows them; one more named formula says
// so (lib/formula.ts: every group in parentheses, then the numbers plugged in).
const totalFormula = computed(() => {
  if (!answer.value || answer.value.items.length < 2)
    return null
  const words = { roundUp: t('calc.words.roundUp'), larger: t('calc.words.larger'), smaller: t('calc.words.smaller') }
  const parts = answer.value.items.map(line => quantity(line.name, line.orderValue, line.orderPlaces))
  return formula(t('quick.total', { unit: unit.value }), add(...parts), answer.value.places, unit.value, words)
})

const asFormula = (f: unknown) => f as Formula

function openPlanner() {
  if (!order.value)
    return
  emit('openPlanner', { ...plannerOrder(order.value), sample: isSample.value, itemMissing: Boolean(order.value.garment.itemMissing) })
}
const fabricHint = computed(() => t('run.defaultIs', { value: defaultInUnit(defaults.value.thickness, fabricUnit.value, language.value) }))
const piecesHint = computed(() => t('run.defaultIs', { value: defaults.value.order_quantity?.value ?? 1 }))
</script>

<template>
  <div class="@container" data-testid="quick">
    <div class="shell-wrap qwrap">
      <h2 id="quick-ask" class="ask">{{ t('quick.ask') }}</h2>

      <div v-if="!canRun" class="panel reader" role="note" data-testid="quick-reader">
        <p>{{ t('quick.reader') }}</p>
        <button type="button" class="obtn wrap" @click="emit('openSaved')">
          {{ t('quick.openSaved') }}<IconArrowRight class="ic" aria-hidden="true" />
        </button>
      </div>

      <div v-else class="qgrid">
        <section class="panel" aria-labelledby="quick-ask" data-testid="quick-inputs">
          <div class="block">
            <p id="quick-garment-head" class="step"><span class="n" aria-hidden="true">1</span>{{ t('quick.garment') }}</p>
            <p class="help">{{ t('quick.garmentHelp') }}</p>
            <div class="garments" role="group" aria-labelledby="quick-garment-head" data-testid="quick-garments">
              <button
                v-for="c in choices"
                :key="c.key"
                type="button"
                :aria-pressed="quick.garment === c.key"
                :data-garment="c.key"
                @click="pick(c.key)"
              >
                <b>{{ c.label }}</b><span>{{ c.note }}</span>
              </button>
            </div>
          </div>
          <div class="block">
            <p class="step"><span class="n" aria-hidden="true">2</span><label for="quick-pieces">{{ t('quick.pieces') }}</label></p>
            <input id="quick-pieces" v-model="quick.pieces" class="t num" inputmode="decimal" autocomplete="off" :placeholder="piecesHint" @input="edited">
          </div>
          <div class="block">
            <p class="step"><span class="n" aria-hidden="true">3</span><label for="quick-fabric">{{ t('quick.fabric') }}</label></p>
            <p class="help">{{ t('quick.fabricHelp') }}</p>
            <div class="pair">
              <input id="quick-fabric" v-model="quick.fabric" class="t num" inputmode="decimal" autocomplete="off" :placeholder="fabricHint" @input="onFabric">
              <select class="t" :value="fabricUnit" :aria-label="t('quick.fabricUnit')" data-testid="quick-fabric-unit" @change="setFabricUnit">
                <option value="in">in</option>
                <option value="mm">mm</option>
              </select>
            </div>
          </div>
          <div v-if="checks.length" class="block" data-testid="quick-on-hand">
            <p class="step"><span class="n" aria-hidden="true">4</span>{{ t('quick.onHand') }}</p>
            <p class="help">{{ t('quick.onHandHelp') }}</p>
            <div v-for="(c, k) in checks" :key="c.item" class="have">
              <label :for="`quick-have-${k}`">{{ checks.length === 1 ? t('quick.onHandOne', { unit }) : t('quick.onHandItem', { item: c.name, unit }) }}</label>
              <input
                :id="`quick-have-${k}`"
                class="t num"
                inputmode="decimal"
                autocomplete="off"
                :value="onHandOf(c.item)"
                :aria-invalid="c.onHand.kind === 'unreadable' ? 'true' : undefined"
                :data-item="c.item"
                @input="setOnHand(c.item, $event)"
              >
              <span v-if="c.onHand.kind === 'unreadable'" class="msg" role="status">{{ t('quick.onHandBad', { unit }) }}</span>
            </div>
          </div>
          <div v-if="problems.length" role="alert" class="problem" data-testid="quick-problems">
            <p>{{ t('run.problems') }}</p>
            <ul>
              <li v-for="problem in problems" :key="problem">{{ problem }}</li>
            </ul>
          </div>
        </section>

        <div class="qanswer">
          <AnswerCard
            id-base="quick-answer"
            :label="t('quick.label')"
            :value="answer?.total ?? null"
            :unit="unit"
            :second="second"
            :empty="garment || !quick.garment ? t('quick.empty') : t('quick.loading')"
            :tone="verdict?.tone === 'short' ? 'warning' : 'normal'"
          >
            <template #icon>
              <IconWeight class="ic" aria-hidden="true" />
            </template>
            <template #empty>
              <p v-if="!isSample" class="sample-act">
                <button type="button" class="link" data-testid="quick-load-sample" @click="bringBack">{{ t('quick.bringBack') }}</button>
              </p>
            </template>
            <p class="cond" data-testid="quick-condition">
              {{ t('quick.condition') }}<template v-if="quantityIsDefault">{{ ' ' }}{{ t('quick.defaultPieces', { n: figure(results!.order.quantity, 0, language) }, results!.order.quantity === 1 ? 1 : 2) }}</template>
            </p>
            <ul v-if="checks.length > 1" class="lines" data-testid="quick-lines" :aria-label="t('quick.lines')">
              <li v-for="c in checks" :key="c.item" :data-item="c.item">
                <span class="lname">{{ c.name }}</span>
                <span class="num"><b>{{ c.order }}</b> {{ unit }}</span>
                <span v-if="lineCheck(c.onHand)" class="lcheck" :class="{ short: c.onHand.kind === 'short' }">{{ lineCheck(c.onHand) }}</span>
              </li>
            </ul>
            <p v-if="verdict" class="verdict" :class="{ short: verdict.tone === 'short' }" data-testid="quick-verdict">{{ verdict.text }}</p>
            <SampleNote :sample="isSample" :source="sampleSource" />
            <p class="sample-act">
              <button v-if="isSample" type="button" class="link" data-testid="quick-start-own" @click="startOwn">{{ t('run.startOwn') }}</button>
              <button v-else type="button" class="link" data-testid="quick-load-sample" @click="bringBack">{{ t('quick.bringBack') }}</button>
            </p>
            <button
              type="button"
              class="obtn howbtn"
              :aria-expanded="quick.open ? 'true' : 'false'"
              aria-controls="quick-how"
              data-testid="quick-how-toggle"
              @click="quick.open = !quick.open"
            >
              <span class="hl"><IconMathFunction class="ic" aria-hidden="true" />{{ quick.open ? t('quick.hide') : t('quick.how') }}</span>
              <IconChevronDown class="ic chev" :class="{ up: quick.open }" aria-hidden="true" />
            </button>
            <div v-show="quick.open" id="quick-how" class="how" data-testid="quick-how">
              <h3>{{ t('quick.uses') }}</h3>
              <dl class="uses" data-testid="quick-uses">
                <template v-for="u in uses" :key="u.key">
                  <dt>{{ u.label }}</dt>
                  <dd>{{ u.value }}</dd>
                </template>
              </dl>
              <p class="note">{{ t('quick.usesNote') }}</p>
              <h3>{{ t('quick.steps') }}</h3>
              <p class="note">{{ t('calc.mathRead') }}</p>
              <MathStep v-for="(step, i) in view?.math ?? []" :key="`${step.key}-${i}`" :index="i + 1" :title="step.title" :result="step.result">
                <FormulaLine v-for="f in step.formulas" :key="f.code" :formula="asFormula(f)" />
              </MathStep>
              <MathStep v-if="totalFormula" :index="(view?.math?.length ?? 0) + 1" :title="t('quick.totalStep')" :result="`${answer!.total} ${unit}`">
                <FormulaLine :formula="totalFormula" />
              </MathStep>
              <template v-if="results?.warnings.length">
                <h3>{{ t('quick.flags') }}</h3>
                <ul class="flags" data-testid="quick-flags">
                  <li v-for="(w, k) in results.warnings" :key="k">{{ t('result.warningRow', { row: w.row, name: w.name }) }} {{ w.flag }}</li>
                </ul>
              </template>
              <button type="button" class="obtn wrap planner" data-testid="quick-open-planner" @click="openPlanner">
                <IconArrowRight class="ic" aria-hidden="true" />{{ t('quick.openPlanner') }}
              </button>
            </div>
          </AnswerCard>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.qwrap { padding-top: 24px; padding-bottom: 16px; }
.ask { font: 800 clamp(28px, 4.2vw, 42px)/1.1 var(--font-display); letter-spacing: -0.01em; margin: 0 0 18px; max-width: 24ch; color: var(--foreground); }
.qgrid { display: grid; gap: 20px; grid-template-columns: minmax(0, 1fr); }
@container (min-width: 880px) {
  .qgrid { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); align-items: start; }
  .qanswer { position: sticky; top: 16px; }
}
.panel { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-xl); box-shadow: var(--shadow-card); padding: 18px 18px 20px; }
.reader { display: flex; flex-direction: column; gap: 12px; align-items: flex-start; font-size: 16px; color: var(--foreground); }
.reader p { margin: 0; }
.block + .block { margin-top: 22px; padding-top: 18px; border-top: 1px solid var(--border); }
.step { display: flex; align-items: center; gap: 8px; font: 700 18px/1.3 var(--font-display); margin: 0 0 6px; color: var(--foreground); }
.step .n { display: inline-grid; place-items: center; flex: none; width: 26px; height: 26px; border-radius: 50%; background: var(--secondary); border: 1px solid var(--border-strong); font: 700 14px/1 var(--font-sans); }
.help { margin: 0 0 10px; font-size: 15px; color: var(--subtle-foreground); }
.t { width: 100%; min-height: 46px; border: 1px solid var(--input); background: var(--card); border-radius: var(--radius-md); padding: 0 10px; font-size: 16px; color: var(--foreground); min-width: 0; }
.t::placeholder { color: var(--subtle-foreground); }
.t:focus { outline: 2px solid var(--ring); outline-offset: 2px; border-color: var(--ring); }
input.num { text-align: right; }
input.t[aria-invalid="true"] { border-color: var(--warning-line); background: var(--warning-soft); }
.pair { display: grid; grid-template-columns: minmax(0, 1fr) 5.5rem; gap: 8px; }
.garments { display: flex; flex-direction: column; gap: 8px; }
.garments button { display: grid; gap: 2px; text-align: left; border: 1px solid var(--input); background: var(--card); color: var(--foreground); border-radius: var(--radius-md); min-height: 52px; padding: 8px 14px; cursor: pointer; overflow-wrap: anywhere; }
.garments button b { font-size: 16px; }
.garments button span { font-size: 14px; color: var(--subtle-foreground); }
.garments button:hover { background: var(--secondary); }
.garments button[aria-pressed="true"] { background: var(--foreground); color: var(--background); border-color: var(--foreground); }
.garments button[aria-pressed="true"] span { color: var(--background); opacity: 0.85; }
.have { display: flex; flex-direction: column; gap: 4px; }
.have + .have { margin-top: 10px; }
.have label { font-size: 14px; font-weight: 600; color: var(--muted-foreground); overflow-wrap: anywhere; }
.msg { font-size: 14px; color: var(--warning); font-weight: 600; }
.problem { margin: 16px 0 0; padding: 10px 12px; border-radius: 10px; border: 1px solid var(--warning-line); background: var(--warning-soft); color: var(--foreground); font-size: 15px; }
.problem p { margin: 0 0 4px; font-weight: 600; }
.problem ul { margin: 0; padding-left: 20px; }
.cond { margin: 0 0 10px; font-size: 15px; color: var(--muted-foreground); }
.lines { list-style: none; margin: 0 0 12px; padding: 0; display: grid; gap: 4px; }
.lines li { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 12px; font-size: 15px; color: var(--muted-foreground); border-top: 1px solid var(--border); padding-top: 4px; }
.lines .lname { min-width: 0; overflow-wrap: anywhere; }
.lines b { color: var(--foreground); font-weight: 700; }
.lines .lcheck { flex-basis: 100%; font-size: 14px; font-weight: 600; color: var(--success); }
.lines .lcheck.short { color: var(--warning); }
.verdict { text-wrap: pretty; margin: 0 0 12px; border-radius: 12px; padding: 10px 12px; font-size: 17px; line-height: 1.35; font-weight: 600; background: var(--success-soft); color: var(--success); }
.verdict.short { background: var(--card); color: var(--warning); border: 1px solid var(--warning-line); }
.sample-act { margin: 0; }
.link { border: 0; background: none; padding: 0 2px; min-height: 44px; min-width: 44px; color: var(--primary); font-weight: 600; cursor: pointer; text-decoration: underline; text-underline-offset: 3px; font-size: 15px; text-align: left; }
.howbtn { margin-top: 10px; width: 100%; justify-content: space-between; border-color: var(--primary); color: var(--primary); white-space: normal; text-align: left; }
.howbtn .hl { display: inline-flex; align-items: center; gap: 6px; }
.chev { transition: transform var(--duration-fast); }
.chev.up { transform: rotate(180deg); }
.how { margin-top: 14px; }
.how h3 { font: 700 16px/1.3 var(--font-display); margin: 16px 0 6px; color: var(--foreground); }
.how h3:first-child { margin-top: 0; }
.uses { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 12px; font-size: 15px; margin: 0; }
.uses dt { color: var(--muted-foreground); overflow-wrap: anywhere; }
.uses dd { margin: 0; text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.note { font-size: 14px; color: var(--subtle-foreground); margin: 8px 0 0; }
.flags { margin: 0; padding-left: 20px; font-size: 14px; color: var(--muted-foreground); }
.wrap { white-space: normal; text-align: left; min-height: 44px; padding-block: 8px; }
.planner { margin-top: 16px; }
@container (max-width: 700px) {
  .qwrap { padding-top: 14px; }
  .panel { padding: 14px; border-radius: var(--radius); }
}
@container (max-width: 400px) {
  .panel { padding: 12px; }
  .uses { grid-template-columns: minmax(0, 1fr); }
  .uses dd { text-align: left; margin-bottom: 4px; }
}
</style>
