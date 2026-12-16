<script setup lang="ts">
import type { ExportFormat, OperationResult, Purpose, SavedResult, ValueUsed } from '@/api'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { toast } from 'vue-sonner'
import Field from '@/components/shared/Field.vue'
import NativeSelect from '@/components/shared/NativeSelect.vue'
import StatusChip from '@/components/shared/StatusChip.vue'
import { Button } from '@/components/ui/button'
import { api, ApiError } from '@/api'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'
import { lengthOf, perGarment, perOrder, shown } from '@/lib/units'

const props = defineProps<{ saved: SavedResult, canApprove: boolean }>()
const emit = defineEmits<{ approved: [] }>()

const { t } = useI18n()
const purpose = ref<Purpose>('bom')
const results = computed(() => props.saved.results)
const hasCosts = computed(() => results.value.items.some(line => line.cost))
const formats: ExportFormat[] = ['csv', 'xlsx', 'pdf', 'json']

function exportUrl(format: ExportFormat) {
  return api.exportUrl(props.saved.id, format, purpose.value, units.value, language.value)
}

function len(meters: number, decimals = 2) {
  const { value, unit } = lengthOf(meters, units.value)
  return `${shown(value, decimals, language.value)} ${unit}`
}

function num(value: number, decimals: number) {
  return shown(value, decimals, language.value)
}

function valueText(entry: ValueUsed) {
  if (typeof entry.value === 'object' && entry.value !== null)
    return Object.entries(entry.value).map(([k, v]) => `${k} ${v}`).join(', ')
  return String(entry.value)
}

function sourceOf(op: OperationResult) {
  return op.values.find(v => v.name === 'ratio')?.source ?? op.values.find(v => v.name === 'thread per event')?.source ?? ''
}

// A ratio measured for this run only (not one already in the library) can be approved into the library.
function approvable(op: OperationResult) {
  const ratio = op.values.find(v => v.name === 'ratio')
  return props.canApprove && op.path === 'measured' && ratio?.source === 'measured' && !ratio.table
}

const approving = ref<number | null>(null)
// Rows approved in this view, so the button goes away instead of offering the same ratio again.
const approved = ref<number[]>([])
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
      note: t('result.approvedNote', { id: props.saved.id, row: op.row }),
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
  <section class="flex flex-col gap-4" data-testid="result">
    <div class="flex flex-wrap items-baseline gap-x-4 gap-y-1">
      <h2 class="text-heading-compact">
        {{ t('result.title', { id: saved.id, name: results.order.name }) }}
      </h2>
      <span class="text-muted-foreground">
        {{ t('result.meta', { quantity: num(results.order.quantity, 0), version: saved.settings_version, by: saved.created_by, at: new Date(saved.created_at).toLocaleString(language) }) }}
      </span>
    </div>

    <div class="overflow-x-auto rounded-md border border-border bg-card">
      <table class="w-full text-body" data-testid="items">
        <caption class="px-3 py-2 text-left font-medium">
          {{ t('result.items') }}
        </caption>
        <thead class="border-b border-border text-left text-muted-foreground">
          <tr>
            <th class="px-3 py-1">{{ t('result.col.item') }}</th>
            <th class="px-3 py-1">{{ t('result.col.color') }}</th>
            <th class="px-3 py-1 text-right">tex</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.waste') }}</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.perGarment') }}</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.perOrder') }}</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.conesExact') }}</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.conesToBuy') }}</th>
            <th class="px-3 py-1">{{ t('result.col.source') }}</th>
            <template v-if="hasCosts">
              <th class="px-3 py-1 text-right">{{ t('result.col.costPerGarment') }}</th>
              <th class="px-3 py-1 text-right">{{ t('result.col.costPerOrder') }}</th>
            </template>
          </tr>
        </thead>
        <tbody>
          <tr v-for="line in results.items" :key="line.item" class="border-b border-border last:border-0" :data-item="line.item">
            <td class="px-3 py-1">{{ line.name }}</td>
            <td class="px-3 py-1">{{ line.color ?? '' }}</td>
            <td class="px-3 py-1 text-right">{{ num(line.tex, 0) }}</td>
            <td class="px-3 py-1 text-right">{{ num(line.waste_percent, 1) }}%</td>
            <td class="px-3 py-1 text-right" data-col="per-garment">
              {{ num(perGarment(line, units).length, 4) }} {{ perGarment(line, units).lengthUnit }}
              · {{ num(perGarment(line, units).weight, 4) }} {{ perGarment(line, units).weightUnit }}
            </td>
            <td class="px-3 py-1 text-right" data-col="per-order">
              {{ num(perOrder(line, units).length, 2) }} {{ perOrder(line, units).lengthUnit }}
              · {{ num(perOrder(line, units).weight, 3) }} {{ perOrder(line, units).weightUnit }}
            </td>
            <td class="px-3 py-1 text-right">{{ num(line.cones_exact, 3) }}</td>
            <td class="px-3 py-1 text-right" data-col="cones">{{ line.cones_to_buy }}</td>
            <td class="px-3 py-1">{{ line.source }}</td>
            <template v-if="hasCosts">
              <td class="px-3 py-1 text-right">{{ line.cost ? num(line.cost.per_garment, 4) : '' }}</td>
              <td class="px-3 py-1 text-right">{{ line.cost ? num(line.cost.per_order, 2) : '' }}</td>
            </template>
          </tr>
        </tbody>
      </table>
    </div>

    <p class="text-muted-foreground">
      {{ t('result.net', { net: len(results.net_per_garment_m, 4), total: len(results.per_garment_m, 4) }) }}
    </p>

    <div class="overflow-x-auto rounded-md border border-border bg-card">
      <table class="w-full text-body" data-testid="operations">
        <caption class="px-3 py-2 text-left font-medium">
          {{ t('result.operations') }}
        </caption>
        <thead class="border-b border-border text-left text-muted-foreground">
          <tr>
            <th class="px-3 py-1 text-right">#</th>
            <th class="px-3 py-1">{{ t('result.col.operation') }}</th>
            <th class="px-3 py-1">{{ t('result.col.class') }}</th>
            <th class="px-3 py-1">{{ t('result.col.path') }}</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.ratio') }}</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.net') }}</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.needle') }}</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.looper') }}</th>
            <th class="px-3 py-1 text-right">{{ t('result.col.cover') }}</th>
            <th class="px-3 py-1">{{ t('result.col.source') }}</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="op in results.operations" :key="op.row">
            <tr class="border-t border-border align-top" :data-row="op.row">
              <td class="px-3 py-1 text-right">{{ op.row }}</td>
              <td class="px-3 py-1">{{ op.name }}</td>
              <td class="px-3 py-1">{{ op.stitch_class ?? '' }}</td>
              <td class="px-3 py-1">{{ op.path }}</td>
              <td class="px-3 py-1 text-right" data-col="ratio">{{ op.ratio === null ? '' : num(op.ratio, 4) }}</td>
              <td class="px-3 py-1 text-right" data-col="net">{{ len(op.net_m, 4) }}</td>
              <td class="px-3 py-1 text-right">{{ len(op.positions.needle ?? 0, 4) }}</td>
              <td class="px-3 py-1 text-right">{{ len(op.positions.looper ?? 0, 4) }}</td>
              <td class="px-3 py-1 text-right">{{ len(op.positions.cover ?? 0, 4) }}</td>
              <td class="px-3 py-1">{{ sourceOf(op) }}</td>
            </tr>
            <tr>
              <td />
              <td colspan="9" class="px-3 pb-2">
                <div class="flex flex-col gap-1">
                  <StatusChip v-for="flag in op.flags" :key="flag" tone="warning" :label="flag" />
                  <details>
                    <summary class="cursor-pointer text-muted-foreground">
                      {{ t('result.trace') }}
                    </summary>
                    <ul class="ml-4 list-disc">
                      <li v-for="entry in op.values" :key="entry.name">
                        {{ entry.name }}: {{ valueText(entry) }} {{ entry.unit }} · {{ entry.source }}<template v-if="entry.table">
                          · {{ entry.table }}
                        </template><template v-if="entry.note">
                          · {{ entry.note }}
                        </template>
                      </li>
                    </ul>
                    <ol class="ml-4 list-decimal font-mono text-label">
                      <li v-for="step in op.trace" :key="step">
                        {{ step }}
                      </li>
                    </ol>
                  </details>
                  <div v-if="approvable(op) && !approved.includes(op.row)">
                    <Button size="sm" :disabled="approving === op.row" @click="approve(op)">
                      {{ t('result.approve') }}
                    </Button>
                  </div>
                </div>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <div v-if="results.warnings.length" data-testid="warnings">
      <h3 class="font-medium">
        {{ t('result.warnings') }}
      </h3>
      <ul class="ml-4 list-disc">
        <li v-for="(w, i) in results.warnings" :key="i">
          {{ t('result.warningRow', { row: w.row, name: w.name }) }} {{ w.flag }}
        </li>
      </ul>
    </div>

    <div v-if="results.one_run_changes?.length" data-testid="one-run-changes">
      <h3 class="font-medium">
        {{ t('result.oneRunChanges') }}
      </h3>
      <ul class="ml-4 list-disc">
        <li v-for="change in results.one_run_changes" :key="change.path">
          {{ change.path }} = {{ change.value }}
        </li>
      </ul>
    </div>

    <div v-if="results.settings_differences?.length" data-testid="differences">
      <h3 class="font-medium">
        {{ t('result.differences') }}
      </h3>
      <ul class="ml-4 list-disc">
        <li v-for="d in results.settings_differences" :key="d.path">
          {{ d.path }}: {{ JSON.stringify(d.default) }} → {{ JSON.stringify(d.used) }}
        </li>
      </ul>
    </div>

    <div class="flex flex-wrap items-end gap-3" data-testid="exports">
      <Field v-slot="{ id }" :label="t('result.purpose')">
        <NativeSelect
          :id="id"
          v-model="purpose"
          class="w-56"
          :options="[{ value: 'bom', label: t('result.bom') }, { value: 'crp', label: t('result.crp') }]"
        />
      </Field>
      <a
        v-for="format in formats"
        :key="format"
        :href="exportUrl(format)"
        download
        class="inline-flex h-8 items-center rounded-md border border-border-strong bg-card px-2.5 text-sm font-medium hover:bg-accent"
      >
        {{ t(`result.export.${format}`) }}
      </a>
    </div>
  </section>
</template>
