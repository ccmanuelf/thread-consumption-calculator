<script setup lang="ts">
import type { Lang, SavedResult, Settings } from '@/api'
import type { QuickLine } from '@/composables/useQuickCheck'
import type { Formula } from '@/lib/formula'
import type { QuickOrder } from '@/lib/simple'
import { IconArrowRight, IconChevronDown, IconMathFunction, IconPlus, IconWeight, IconX } from '@tabler/icons-vue'
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AnswerCard from '@/components/calc/AnswerCard.vue'
import FormulaLine from '@/components/calc/FormulaLine.vue'
import MathStep from '@/components/calc/MathStep.vue'
import SampleNote from '@/components/calc/SampleNote.vue'
import { api, ApiError } from '@/api'
import { backToSample, line, quick, startOwnOrder } from '@/composables/useQuickCheck'
import { useUndoNote } from '@/composables/useUndoNote'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'
import { add, formula, quantity } from '@/lib/formula'
import { unreadableFields } from '@/lib/operations'
import { shippedName } from '@/lib/shipped'
import { garmentAnswer, newSeam, orderAnswer, plannerOrder, quickInputs, quickMath, readyToAsk, sampleQuick, stitchClasses, unknownClass } from '@/lib/simple'
import { defaultInUnit, figure, weightUnit } from '@/lib/units'

// The quick check, the first screen for every role: one floor question, the seams of the order (each its stitch class
// and its length; count, density and thickness optional under More) and the garments in the order, and one big answer.
// Everything else is the site's settings, the same ones Calculate uses: the order goes to Calculate's own live-answer
// route as the very request Calculate sends for it (lib/simple.ts), and every figure here is read from that answer.
// "See how it's figured" shows what the run used and the backend's own math; Calculate, with this order filled in, is
// one press away.
const props = defineProps<{ settings: Settings, canRun: boolean }>()
const emit = defineEmits<{
  openPlanner: [order: ReturnType<typeof plannerOrder> & { sample: boolean, itemMissing: boolean }]
  openSaved: []
}>()

const { t } = useI18n()
const undoNote = useUndoNote()

const catalogIds = computed(() => ((props.settings.catalog ?? []) as { id: string }[]).map(i => i.id))
const classes = computed(() => stitchClasses(props.settings))
const defaults = computed(() => props.settings.defaults ?? {})
const lengthUnits = ['in', 'cm', 'mm', 'm', 'yd']

// ----------------------------------------------------------------- the sample
// While the sample is untouched it follows the page's language and units, as a fresh load of it would; the first
// change makes the order the person's own, from the seams as they stand.
const sampleOf = () => sampleQuick(units.value, catalogIds.value, {
  order: t('sample.order'),
  row: (c: string) => t(`sample.rows.${c}`),
  product: t('sample.product'),
  description: t('sample.description'),
})
const itemMissing = computed(() => sampleOf().itemMissing)
function loadSample() {
  const s = sampleOf().order
  Object.assign(quick, { seams: s.seams.map(seam => line(seam)), name: s.name, about: s.about, pieces: s.pieces })
}
watch([language, units, catalogIds], () => {
  if (quick.sample)
    loadSample()
}, { immediate: true })

// Any change makes the order the person's own, as in Calculate.
function edited() {
  quick.sample = false
  undoNote.edited()
}

const order = computed<QuickOrder>(() => ({ name: quick.name, about: quick.about, pieces: quick.pieces, seams: quick.seams }))

// ----------------------------------------------------------------- the seams
const fieldId = (seam: QuickLine, key: string) => `quick-${seam.id}-${key}`
async function addSeam() {
  quick.seams.push(line(newSeam(units.value, catalogIds.value)))
  edited()
  await nextTick()
  document.getElementById(fieldId(quick.seams.at(-1)!, 'class'))?.focus()
}
const snapshot = () => ({
  seams: quick.seams.map(seam => ({ ...seam })),
  pieces: quick.pieces,
  name: quick.name,
  about: { ...quick.about },
  sample: quick.sample,
})
function restore(saved: ReturnType<typeof snapshot>) {
  Object.assign(quick, saved)
}
function removeSeam(index: number) {
  const saved = snapshot()
  quick.seams.splice(index, 1)
  edited()
  undoNote.show({ text: t('run.rowRemoved', { row: index + 1 }), undoLabel: t('run.undoRow', { row: index + 1 }), undo: () => restore(saved) })
}
function toggleMore(seam: QuickLine) {
  seam.more = !seam.more
}
const moreSet = (seam: QuickLine) => [seam.count, seam.density, seam.thickness].filter(v => v.trim()).length
const densityHint = (seam: QuickLine) => t('run.defaultIs', { value: defaultInUnit(defaults.value.density, seam.densityUnit, language.value) })
const thicknessHint = (seam: QuickLine) => t('run.defaultIs', { value: defaultInUnit(defaults.value.thickness, seam.thicknessUnit, language.value) })
const countHint = computed(() => t('run.defaultIs', { value: defaults.value.count?.value ?? 1 }))
const piecesHint = computed(() => t('run.defaultIs', { value: defaults.value.order_quantity?.value ?? 1 }))

// ----------------------------------------------------------------- the answer, from Calculate's own route
const view = ref<SavedResult | null>(null)
const problems = ref<string[]>([])
let asked = 0
let timer: ReturnType<typeof setTimeout> | undefined

// Fields with text that is not a number, named as Calculate names them, before anything is sent.
function unreadable(): string[] {
  const planned = plannerOrder(order.value, units.value, catalogIds.value)
  return unreadableFields(planned.quantity, planned.rows).map(u => u.row === 0
    ? t('run.notANumber', { field: t('quick.pieces') })
    : t('run.notANumberRow', { row: u.row, field: t(`run.field.${u.field}`) }))
}

watch([order, language, units], () => {
  clearTimeout(timer)
  if (!props.canRun || !readyToAsk(order.value, units.value, catalogIds.value)) {
    asked++
    view.value = null
    problems.value = props.canRun ? unreadable() : []
    return
  }
  timer = setTimeout(refresh, 250)
}, { deep: true, immediate: true })
onBeforeUnmount(() => clearTimeout(timer))

async function refresh() {
  const mine = ++asked
  try {
    // Never a one-run change: Calculate holds those, for a PowerUser or Admin.
    const answer = await api.preview(quickInputs(order.value, units.value, catalogIds.value), [], language.value as Lang, units.value)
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
// What the card says before the answer: what is still to type, that the answer is on its way, or that the inputs
// name something to fix.
const emptyText = computed(() => {
  if (problems.value.length)
    return t('quick.fix')
  return readyToAsk(order.value, units.value, catalogIds.value) ? t('quick.working') : t('quick.empty')
})
const quantityIsDefault = computed(() => results.value?.order.quantity_source === 'default')

// ----------------------------------------------------------------- the sample's note and actions
const sampleSource = computed(() => itemMissing.value
  ? `${t('sample.source')} ${t('sample.noItem', { item: shippedName((props.settings.catalog ?? [])[0]?.name, language.value) })}`
  : t('sample.source'))
const isEmpty = computed(() => !quick.pieces.trim() && quick.seams.every(seam =>
  !seam.stitchClass.trim() && !seam.length.trim() && !seam.count.trim() && !seam.density.trim() && !seam.thickness.trim()))
async function startOwn() {
  startOwnOrder(catalogIds.value)
  await nextTick()
  document.getElementById(fieldId(quick.seams[0]!, 'class'))?.focus()
}
function bringBack() {
  const saved = snapshot()
  const hadOwn = !quick.sample && !isEmpty.value
  backToSample()
  loadSample()
  if (hadOwn)
    undoNote.show({ text: t('run.sampleLoaded'), undoLabel: t('run.undoSample'), undo: () => restore(saved), dropOnEdit: true })
}

// ----------------------------------------------------------------- how it's figured
// What the run used, read from the answer: the garments, the count, density and thickness each seam took and where
// the ratio came from (marked where a site setting filled a blank), each thread item's tex and waste %, and the
// settings version.
const uses = computed(() => {
  const r = results.value
  if (!r || !view.value)
    return []
  const mark = (text: string, source: string) => (source === 'default' ? t('quick.default', { value: text }) : text)
  const distinct = (name: string) => [...new Set(r.operations.flatMap(op => op.values.filter(v => v.name === name)
    .map(v => mark(`${v.shown ?? v.value} ${v.unit_shown ?? v.unit}`.trim(), v.source))))].join(' · ')
  const out = [
    { key: 'pieces', label: t('quick.pieces'), value: mark(figure(r.order.quantity, 0, language.value), r.order.quantity_source) },
    { key: 'count', label: t('run.field.count'), value: distinct('count per garment') },
    { key: 'density', label: t('run.field.density'), value: distinct('stitch density') },
    { key: 'thickness', label: t('run.field.thickness'), value: distinct('material thickness') },
    { key: 'path', label: t('run.ratioPath'), value: distinct('ratio path') },
    // The seam width an over-edge or cover stitch's coefficients assume (SPEC, *The thickness term*), by class.
    { key: 'width', label: t('quick.seamWidth'), value: [...new Set(r.operations.flatMap(op => op.values
      .filter(v => v.name === 'seam width').map(v => `${op.stitch_class}: ${figure(Number(v.value), 0, language.value)} ${v.unit}`)))].join(' · ') },
    ...r.items.map(item => ({ key: `item-${item.item}`, label: item.name, value: t('quick.itemUses', { tex: figure(item.tex, 1, language.value), waste: figure(item.waste_percent, 1, language.value) }) })),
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
  const parts = answer.value.items.map(item => quantity(item.name, item.orderValue, item.orderPlaces))
  return formula(t('quick.total', { unit: unit.value }), add(...parts), answer.value.places, unit.value, words)
})

const math = computed(() => quickMath(view.value?.math ?? []))
const asFormula = (f: unknown) => f as Formula

function openPlanner() {
  emit('openPlanner', { ...plannerOrder(order.value, units.value, catalogIds.value), sample: quick.sample, itemMissing: quick.sample && itemMissing.value })
}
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
            <p class="step"><span class="n" aria-hidden="true">1</span>{{ t('quick.seams') }}</p>
            <p class="help">{{ t('quick.seamsHelp') }}</p>
            <ol class="seams" data-testid="quick-seams">
              <li v-for="(seam, index) in quick.seams" :key="seam.id" class="seam" :data-row="index + 1">
                <div class="sh">
                  <span class="st">{{ t('run.seamRow', { row: index + 1 }) }}</span>
                  <button type="button" class="ibtn" :aria-label="t('run.removeRow', { row: index + 1 })" data-testid="quick-remove" @click="removeSeam(index)">
                    <IconX class="ic" aria-hidden="true" />
                  </button>
                </div>
                <div class="pairs">
                  <div class="f">
                    <label :for="fieldId(seam, 'class')">{{ t('run.stitchClass') }}<i aria-hidden="true">*</i></label>
                    <input
                      :id="fieldId(seam, 'class')"
                      v-model="seam.stitchClass"
                      class="t num"
                      inputmode="numeric"
                      autocomplete="off"
                      required
                      :placeholder="t('quick.classHint')"
                      :aria-invalid="unknownClass(seam, classes) ? 'true' : undefined"
                      :aria-describedby="unknownClass(seam, classes) && problems.length ? 'quick-problems' : undefined"
                      data-testid="quick-class"
                      @input="edited"
                    >
                  </div>
                  <div class="f">
                    <label :for="fieldId(seam, 'length')">{{ t('run.field.length') }}<i aria-hidden="true">*</i></label>
                    <div class="pair">
                      <input :id="fieldId(seam, 'length')" v-model="seam.length" class="t num" inputmode="decimal" autocomplete="off" required data-testid="quick-length" @input="edited">
                      <select v-model="seam.lengthUnit" class="t" :aria-label="t('run.lengthUnit')" data-testid="quick-length-unit" @change="edited">
                        <option v-for="u in lengthUnits" :key="u" :value="u">{{ u }}</option>
                      </select>
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  class="more"
                  :aria-expanded="seam.more ? 'true' : 'false'"
                  :aria-controls="fieldId(seam, 'more')"
                  :aria-label="t('quick.moreFor', { row: index + 1 })"
                  data-testid="quick-more"
                  @click="toggleMore(seam)"
                >
                  <IconChevronDown class="ic chev" :class="{ up: seam.more }" aria-hidden="true" />{{ t('quick.more') }}<span v-if="moreSet(seam)" class="set"> · {{ t('run.fineSet', { n: moreSet(seam) }, moreSet(seam)) }}</span>
                </button>
                <div v-show="seam.more" :id="fieldId(seam, 'more')" class="morebox" data-testid="quick-more-fields">
                  <div class="f">
                    <label :for="fieldId(seam, 'count')">{{ t('run.field.count') }}</label>
                    <input :id="fieldId(seam, 'count')" v-model="seam.count" class="t num" inputmode="decimal" autocomplete="off" :placeholder="countHint" @input="edited">
                  </div>
                  <div class="f">
                    <label :for="fieldId(seam, 'density')">{{ t('quick.inUnit', { field: t('run.field.density'), unit: seam.densityUnit }) }}</label>
                    <input :id="fieldId(seam, 'density')" v-model="seam.density" class="t num" inputmode="decimal" autocomplete="off" :placeholder="densityHint(seam)" @input="edited">
                  </div>
                  <div class="f">
                    <label :for="fieldId(seam, 'thickness')">{{ t('quick.inUnit', { field: t('run.field.thickness'), unit: seam.thicknessUnit }) }}</label>
                    <input :id="fieldId(seam, 'thickness')" v-model="seam.thickness" class="t num" inputmode="decimal" autocomplete="off" :placeholder="thicknessHint(seam)" @input="edited">
                  </div>
                </div>
              </li>
            </ol>
            <button type="button" class="obtn wrap add" data-testid="quick-add-seam" @click="addSeam">
              <IconPlus class="ic" aria-hidden="true" />{{ t('run.addSeam') }}
            </button>
          </div>
          <div class="block">
            <p class="step"><span class="n" aria-hidden="true">2</span><label for="quick-pieces">{{ t('quick.pieces') }}</label></p>
            <input id="quick-pieces" v-model="quick.pieces" class="t num" inputmode="decimal" autocomplete="off" :placeholder="piecesHint" @input="edited">
          </div>
          <div v-if="problems.length" id="quick-problems" role="alert" class="problem" data-testid="quick-problems">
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
            :empty="emptyText"
          >
            <template #icon>
              <IconWeight class="ic" aria-hidden="true" />
            </template>
            <template #empty>
              <p v-if="!quick.sample" class="sample-act">
                <button type="button" class="link" data-testid="quick-load-sample" @click="bringBack">{{ t('quick.bringBack') }}</button>
              </p>
            </template>
            <p class="cond" data-testid="quick-condition">
              {{ t('quick.condition') }}<template v-if="quantityIsDefault">{{ ' ' }}{{ t('quick.defaultPieces', { n: figure(results!.order.quantity, 0, language) }, results!.order.quantity === 1 ? 1 : 2) }}</template>
            </p>
            <ul v-if="answer && answer.items.length > 1" class="lines" data-testid="quick-lines" :aria-label="t('quick.lines')">
              <li v-for="item in answer.items" :key="item.item" :data-item="item.item">
                <span class="lname">{{ item.name }}</span>
                <span class="num"><b>{{ item.order }}</b> {{ unit }}</span>
              </li>
            </ul>
            <SampleNote :sample="quick.sample" :source="sampleSource" />
            <p class="sample-act">
              <button v-if="quick.sample" type="button" class="link" data-testid="quick-start-own" @click="startOwn">{{ t('run.startOwn') }}</button>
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
              <p class="note">{{ quick.sample ? t('quick.usesSample') : t('quick.usesNote') }}</p>
              <h3>{{ t('quick.steps') }}</h3>
              <p class="note">{{ t('calc.mathRead') }}</p>
              <MathStep v-for="(step, i) in math" :key="`${step.key}-${i}`" :index="i + 1" :title="step.title" :result="step.result">
                <FormulaLine v-for="f in step.formulas" :key="f.code" :formula="asFormula(f)" />
              </MathStep>
              <MathStep v-if="totalFormula" :index="math.length + 1" :title="t('quick.totalStep')" :result="`${answer!.total} ${unit}`">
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
.seams { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.seam { border: 1px solid var(--border); border-radius: var(--radius-md); padding: 6px 10px 8px; }
.sh { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.st { font-size: 15px; font-weight: 700; color: var(--muted-foreground); }
.ibtn { display: inline-grid; place-items: center; width: 44px; height: 44px; border: 0; background: none; color: var(--muted-foreground); border-radius: var(--radius-md); cursor: pointer; }
.ibtn:hover { background: var(--secondary); color: var(--foreground); }
.pairs { display: grid; grid-template-columns: minmax(5.5rem, 7.5rem) minmax(0, 1fr); gap: 8px; align-items: end; }
.f { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.f label { font-size: 14px; font-weight: 600; color: var(--muted-foreground); overflow-wrap: anywhere; }
.f label i { color: var(--warning); font-style: normal; margin-left: 2px; }
.pair { display: grid; grid-template-columns: minmax(0, 1fr) 4.75rem; gap: 6px; }
.more { display: inline-flex; align-items: center; gap: 6px; margin-top: 6px; min-height: 44px; min-width: 44px; border: 0; background: none; padding: 0 4px; color: var(--primary); font-weight: 600; font-size: 15px; cursor: pointer; text-align: left; }
.more .set { color: var(--muted-foreground); font-weight: 500; }
.morebox { display: grid; grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); gap: 8px; padding-top: 4px; }
.add { margin-top: 12px; }
.problem { margin: 16px 0 0; padding: 10px 12px; border-radius: 10px; border: 1px solid var(--warning-line); background: var(--warning-soft); color: var(--foreground); font-size: 15px; }
.problem p { margin: 0 0 4px; font-weight: 600; }
.problem ul { margin: 0; padding-left: 20px; }
.cond { margin: 0 0 10px; font-size: 15px; color: var(--muted-foreground); }
.lines { list-style: none; margin: 0 0 12px; padding: 0; display: grid; gap: 4px; }
.lines li { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 12px; font-size: 15px; color: var(--muted-foreground); border-top: 1px solid var(--border); padding-top: 4px; }
.lines .lname { min-width: 0; overflow-wrap: anywhere; }
.lines b { color: var(--foreground); font-weight: 700; }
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
