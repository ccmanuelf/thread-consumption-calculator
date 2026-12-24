<script setup lang="ts">
import type { OperationResult, SavedResult, ValueUsed } from '@/api'
import type { Formula } from '@/lib/formula'
import { IconAlertTriangle, IconListDetails, IconMathFunction, IconSettings, IconTable } from '@tabler/icons-vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { toast } from 'vue-sonner'
import FoldButton from '@/components/calc/FoldButton.vue'
import FormulaLine from '@/components/calc/FormulaLine.vue'
import ExportsPanel from '@/components/thread/ExportsPanel.vue'
import MathStep from '@/components/calc/MathStep.vue'
import { api, ApiError } from '@/api'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'
import { useFolds } from '@/lib/folds'
import { changeName, className, pathName, sourceName } from '@/lib/names'
import { figure, lengthOf, perGarment, perOrder } from '@/lib/units'

// Under the answer: the inputs that took a default, the math behind every number (rule 16), then the full tables in
// the report's order (docs/SETTLED.md, Dec 23): the thread items, the rows they come from, the warnings, what this run
// changed; once saved, the exports. The math and the two full tables start folded, each behind its own button, so the
// answer leads; the inputs that took a default, every warning and what this run changed always show. The operations
// table opens by itself when it holds a ratio waiting for this person to approve it. Stored text (a row's given name,
// warnings, notes, shipped names) arrives in the page's language from the backend (display.py); figures as stored.
const props = withDefaults(defineProps<{ view: SavedResult, mathId: string, canApprove: boolean, withExports?: boolean }>(), { withExports: true })
const emit = defineEmits<{ approved: [] }>()
const { t, te } = useI18n()
const ids = computed(() => ({ math: props.mathId, items: `${props.mathId}-items`, ops: `${props.mathId}-ops` }))
const fold = useFolds(() => Object.values(ids.value))

const results = computed(() => props.view.results)
// Thread items and events by id, so a changed setting reads by its item's or event's name.
// An event row's event as the page reads it (its shipped name in the page's language, display.py), else its id.
function eventName(op: SavedResult['results']['operations'][number]) {
  const value = op.values.find(v => v.name === 'event')
  return String(value?.shown ?? value?.value ?? op.basis!.event)
}
const itemNames = computed(() => Object.fromEntries([
  ...Object.entries(results.value.setting_names ?? {}),
  ...results.value.items.map(line => [line.item, line.name]),
  ...results.value.operations.filter(op => op.kind === 'event' && op.basis?.event).map(op =>
    [String(op.basis!.event), eventName(op)]),
]))
const hasCosts = computed(() => results.value.items.some(line => line.cost))
const num = (value: number, decimals: number) => figure(value, decimals, language.value)
function len(meters: number, decimals = 2) {
  const { value, unit } = lengthOf(meters, units.value)
  return `${num(value, decimals)} ${unit}`
}
const asFormula = (f: unknown) => f as Formula

// A number as people read it: at most six decimals, trailing zeros dropped, never a float's raw tail.
function plain(value: unknown) {
  return typeof value === 'number'
    ? value.toLocaleString(language.value === 'es' ? 'es-MX' : 'en-US', { maximumFractionDigits: 6, useGrouping: false })
    : String(value)
}
function valueText(entry: ValueUsed) {
  if (entry.shown !== undefined)
    return entry.shown
  if (typeof entry.value === 'object' && entry.value !== null)
    return Object.entries(entry.value).map(([k, v]) => `${k} ${plain(v)}`).join(', ')
  return plain(entry.value)
}
// A saved result that does not hold what its math is written from (saved before the math view): said, not hidden.
const mathMissing = computed(() => props.view.id !== null && !props.view.math?.length)
// The place each figure shows at, as the answer and every report: a garment's weight in five decimals of a pound or
// three of a gram.
const weightPlaces = computed(() => (units.value === 'us' ? 5 : 3))

// Every input that took a default, with the value it took, so a default is never mistaken for a typed value.
const defaults = computed(() => {
  const out: { key: string, label: string, value: string }[] = []
  const order = results.value.order
  if (order.quantity_source === 'default')
    out.push({ key: 'quantity', label: t('defaults.quantity'), value: num(order.quantity, 0) })
  for (const op of results.value.operations) {
    for (const v of op.values) {
      if (v.source === 'default' && v.name !== 'event' && v.name !== 'shares')
        out.push({ key: `${op.row}-${v.name}`, label: t('defaults.rowValue', { row: op.row, name: t(`defaults.names.${v.name.replace(/ /g, '_')}`) }), value: v.name === 'ratio path' ? pathName(String(v.value), t, te) : v.name === 'stitch class' ? className(String(v.value), t, te) : `${valueText(v)} ${v.unit === 'ISO 4915' || v.unit === 'per garment' ? '' : v.unit}`.trim() })
    }
  }
  return out
})

function sourceOf(op: OperationResult) {
  return op.values.find(v => v.name === 'ratio')?.source ?? op.values.find(v => v.name === 'thread per event')?.source ?? ''
}

// A ratio measured for this run only (not one already in the library) can be approved into the library, once saved.
function approvable(op: OperationResult) {
  const ratio = op.values.find(v => v.name === 'ratio')
  return props.canApprove && props.view.id !== null && op.path === 'measured' && ratio?.source === 'measured' && !ratio.table
}
const approving = ref<number | null>(null)
const approved = ref<number[]>([])
// An approval waits inside the operations table: open it, so the action starts in view for the person who can take it.
const waiting = computed(() => results.value.operations.filter(op => approvable(op) && !approved.value.includes(op.row)).length)
watch(waiting, (n) => {
  if (n > 0)
    fold[ids.value.ops] = true
}, { immediate: true })
async function approve(op: OperationResult) {
  const shares = op.values.find(v => v.name === 'shares')?.value as Record<string, number> | undefined
  approving.value = op.row
  try {
    const answer = await api.approveMeasured({
      name: op.name,
      stitch_class: op.stitch_class ?? '',
      ratio: op.ratio ?? 0,
      shares: shares ?? {},
      weighed: op.weighed,
      from_result: props.view.id ?? 0,
      from_row: op.row,
    })
    toast.success(t('result.approved', { version: answer.version }))
    approved.value.push(op.row)
    emit('approved')
  }
  catch (error) {
    toast.error(error instanceof ApiError ? error.problems.join(' ') : String(error))
  }
  finally {
    approving.value = null
  }
}

</script>

<template>
  <div class="details" data-testid="result">
    <ExportsPanel v-if="withExports && view.id !== null" :id="view.id" />

    <section v-if="defaults.length" class="panel" aria-labelledby="defaults-heading" data-testid="defaults-used">
      <div class="ph">
        <h3 id="defaults-heading" class="hic"><IconListDetails class="ic" aria-hidden="true" />{{ t('defaults.title') }}</h3>
        <span class="muted">{{ t('defaults.lead') }}</span>
      </div>
      <ul class="chips">
        <li v-for="d in defaults" :key="d.key" class="dchip"><span>{{ d.label }}</span><b class="num">{{ d.value }}</b></li>
      </ul>
    </section>

    <section v-if="view.math?.length" :id="ids.math" class="panel math-panel" :class="{ folded: !fold[ids.math] }" :aria-labelledby="`${mathId}-heading`" data-testid="math">
      <div class="ph">
        <h3 :id="`${mathId}-heading`" class="hic" tabindex="-1"><IconMathFunction class="ic" aria-hidden="true" />{{ t('calc.mathTitle') }}</h3>
        <span class="muted">{{ t('calc.mathLead') }}</span>
        <FoldButton v-model:open="fold[ids.math]" :controls="`${ids.math}-body`" :show="t('calc.fold.showMath')" :hide="t('calc.fold.hideMath')" />
      </div>
      <div v-show="fold[ids.math]" :id="`${ids.math}-body`" data-testid="math-body">
        <p class="mread">{{ t('calc.mathRead') }}</p>
        <MathStep v-for="(step, i) in view.math" :key="`${step.key}-${i}`" :index="i + 1" :title="step.title" :result="step.result">
          <FormulaLine v-for="f in step.formulas" :key="f.code" :formula="asFormula(f)" />
        </MathStep>
      </div>
    </section>
    <p v-else-if="mathMissing" class="panel muted" data-testid="math-missing">{{ t('result.mathMissing') }}</p>

    <section :id="ids.items" class="panel" :class="{ folded: !fold[ids.items] }" aria-labelledby="items-table-heading" data-testid="items-section">
      <div class="ph">
        <h3 id="items-table-heading" class="hic"><IconTable class="ic" aria-hidden="true" />{{ t('result.items') }}</h3>
        <span class="muted">{{ t('result.net', { net: len(results.net_per_garment_m, 4), total: len(results.per_garment_m, 4) }) }}</span>
        <FoldButton v-model:open="fold[ids.items]" :controls="`${ids.items}-body`" :name="t('result.items')" />
      </div>
      <div v-show="fold[ids.items]" :id="`${ids.items}-body`" class="scroll">
        <table data-testid="items">
          <thead>
            <tr>
              <th>{{ t('result.col.item') }}</th>
              <th>{{ t('result.col.color') }}</th>
              <th class="r">tex</th>
              <th class="r">{{ t('result.col.waste') }}</th>
              <th class="r">{{ t('result.col.perGarment') }}</th>
              <th class="r">{{ t('result.col.perOrder') }}</th>
              <th class="r">{{ t('result.col.conesExact') }}</th>
              <th class="r">{{ t('result.col.conesToBuy') }}</th>
              <template v-if="hasCosts">
                <th class="r">{{ t('result.col.costPerGarment') }}</th>
                <th class="r">{{ t('result.col.costPerOrder') }}</th>
              </template>
            </tr>
          </thead>
          <tbody>
            <tr v-for="line in results.items" :key="line.item" :data-item="line.item">
              <td>{{ line.name }}</td>
              <td>{{ line.color ?? '' }}</td>
              <td class="r num">{{ num(line.tex, 1) }}</td>
              <td class="r num">{{ num(line.waste_percent, 1) }}%</td>
              <td class="r num" data-col="per-garment">
                {{ num(perGarment(line, units).length, 4) }} {{ perGarment(line, units).lengthUnit }}
                · {{ num(perGarment(line, units).weight, weightPlaces) }} {{ perGarment(line, units).weightUnit }}
              </td>
              <td class="r num" data-col="per-order">
                {{ num(perOrder(line, units).length, 2) }} {{ perOrder(line, units).lengthUnit }}
                · {{ num(perOrder(line, units).weight, 4) }} {{ perOrder(line, units).weightUnit }}
              </td>
              <td class="r num">{{ num(line.cones_exact, 3) }}</td>
              <td class="r num" data-col="cones">{{ line.cones_to_buy }}</td>
              <template v-if="hasCosts">
                <td class="r num">{{ line.cost ? num(line.cost.per_garment, 4) : '' }}</td>
                <td class="r num">{{ line.cost ? num(line.cost.per_order, 2) : '' }}</td>
              </template>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section :id="ids.ops" class="panel" :class="{ folded: !fold[ids.ops] }" aria-labelledby="ops-heading" data-testid="ops-section">
      <div class="ph">
        <h3 id="ops-heading" class="hic"><IconTable class="ic" aria-hidden="true" />{{ t('result.operations') }}</h3>
        <FoldButton v-model:open="fold[ids.ops]" :controls="`${ids.ops}-body`" :name="t('result.operations')" />
      </div>
      <div v-show="fold[ids.ops]" :id="`${ids.ops}-body`" class="scroll">
        <table data-testid="operations">
          <thead>
            <tr>
              <th class="r">#</th>
              <th>{{ t('result.col.operation') }}</th>
              <th>{{ t('result.col.class') }}</th>
              <th>{{ t('result.col.path') }}</th>
              <th class="r">{{ t('result.col.ratio') }}</th>
              <th class="r">{{ t('result.col.net') }}</th>
              <th class="r">{{ t('result.col.needle') }}</th>
              <th class="r">{{ t('result.col.looper') }}</th>
              <th class="r">{{ t('result.col.cover') }}</th>
              <th>{{ t('result.col.source') }}</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="op in results.operations" :key="op.row">
              <tr :data-row="op.row">
                <td class="r">{{ op.row }}</td>
                <td>{{ op.name }}</td>
                <td>{{ op.stitch_class ? className(op.stitch_class, t, te) : '' }}</td>
                <td>{{ pathName(op.path, t, te) }}</td>
                <td class="r num" data-col="ratio">{{ op.ratio === null ? '' : num(op.ratio, 4) }}</td>
                <td class="r num" data-col="net">{{ len(op.net_m, 4) }}</td>
                <td class="r num">{{ len(op.positions.needle ?? 0, 4) }}</td>
                <td class="r num">{{ len(op.positions.looper ?? 0, 4) }}</td>
                <td class="r num">{{ len(op.positions.cover ?? 0, 4) }}</td>
                <td>{{ sourceName(sourceOf(op), t, te) }}</td>
              </tr>
              <tr class="sub">
                <td />
                <td colspan="9">
                  <ul v-if="op.flags.length" class="flags">
                    <li v-for="flag in op.flags" :key="flag">{{ flag }}</li>
                  </ul>
                  <details>
                    <summary>{{ t('result.trace') }}</summary>
                    <ul class="vals">
                      <li v-for="entry in op.values" :key="entry.name">
                        {{ entry.label ?? entry.name }}: {{ valueText(entry) }} {{ entry.unit_shown ?? entry.unit }} · {{ sourceName(entry.source, t, te) }}<template v-if="entry.table"> · {{ entry.table }}</template><template v-if="entry.note"> · {{ entry.note }}</template>
                      </li>
                    </ul>
                  </details>
                  <button v-if="approvable(op) && !approved.includes(op.row)" type="button" class="obtn" :disabled="approving === op.row" @click="approve(op)">
                    {{ t('result.approve') }}
                  </button>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </section>

    <section v-if="results.warnings.length" class="panel warn" aria-labelledby="warnings-heading" data-testid="warnings">
      <div class="ph">
        <h3 id="warnings-heading" class="hic"><IconAlertTriangle class="ic" aria-hidden="true" />{{ t('result.warnings') }}</h3>
      </div>
      <ul class="wl">
        <li v-for="(w, i) in results.warnings" :key="i">{{ t('result.warningRow', { row: w.row, name: w.name }) }} {{ w.flag }}</li>
      </ul>
    </section>

    <section v-if="results.one_run_changes?.length || results.settings_differences?.length" class="panel" aria-labelledby="changed-heading">
      <div class="ph">
        <h3 id="changed-heading" class="hic"><IconSettings class="ic" aria-hidden="true" />{{ t('result.settingsUsed') }}</h3>
      </div>
      <div v-if="results.one_run_changes?.length" data-testid="one-run-changes">
        <h4>{{ t('result.oneRunChanges') }}</h4>
        <ul class="wl">
          <li v-for="(change, k) in results.one_run_changes" :key="change.path">{{ changeName(change.path, itemNames, t, te) }}: {{ results.shown?.one_run[k] ?? change.value }}</li>
        </ul>
      </div>
      <div v-if="results.settings_differences?.length" data-testid="differences">
        <h4>{{ t('result.differences') }}</h4>
        <ul class="wl">
          <li v-for="(d, k) in results.settings_differences" :key="d.path">{{ changeName(d.path, itemNames, t, te) }}: {{ results.shown?.differences[k]?.default ?? plain(d.default) }} → {{ results.shown?.differences[k]?.used ?? plain(d.used) }}</li>
        </ul>
      </div>
    </section>
  </div>
</template>

<style scoped>
.details { display: flex; flex-direction: column; gap: 20px; padding-top: 28px; padding-bottom: 28px; }
.panel { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-xl); padding: 20px; min-width: 0; }
.panel.warn { border-color: var(--warning-line); }
.folded > .ph { margin-bottom: 0; }
.ph { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
.ph h3 { font-size: 17px; font-weight: 700; }
.hic { display: inline-flex; align-items: center; gap: 8px; }
.hic :deep(svg) { color: var(--subtle-foreground); }
h4 { font-size: 15px; font-weight: 700; margin: 8px 0 4px; }
.muted { color: var(--muted-foreground); font-size: 14px; }
.mread { font-size: 14px; color: var(--muted-foreground); margin: 0 0 8px; max-width: 70ch; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 0; padding: 0; list-style: none; }
.dchip { display: inline-flex; flex-wrap: wrap; gap: 0 6px; align-items: baseline; max-width: 100%; border: 1px solid var(--border-strong); border-radius: 10px; padding: 4px 10px; font-size: 14px; color: var(--muted-foreground); overflow-wrap: anywhere; }
.dchip b { color: var(--foreground); font-weight: 600; }
.wl { margin: 0; padding-left: 20px; font-size: 15px; }
.wl li { margin: 4px 0; }
.links { display: flex; flex-wrap: wrap; gap: 8px; }
.scroll { overflow-x: auto; }
/* See the math lands with the heading below the slim answer bar (44 px), not under it. */
.math-panel { scroll-margin-top: 64px; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th { text-align: left; font-weight: 600; color: var(--muted-foreground); padding: 6px 10px; border-bottom: 1px solid var(--border-strong); white-space: nowrap; }
td { padding: 6px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
.r { text-align: right; }
tr.sub td { border-bottom: 1px solid var(--border-strong); padding-top: 0; }
.flags { margin: 0 0 4px; padding-left: 18px; color: var(--warning); font-size: 13px; }
details summary { cursor: pointer; color: var(--muted-foreground); min-height: 32px; display: flex; align-items: center; }
.vals { margin: 0 0 8px; padding-left: 18px; font-size: 13px; color: var(--muted-foreground); }
@container (max-width: 700px) {
  .panel { padding: 14px; border-radius: var(--radius); }
  details summary { min-height: 44px; }
  .flags, .vals { font-size: 14px; }
}
</style>
