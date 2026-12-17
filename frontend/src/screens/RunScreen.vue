<script setup lang="ts">
import type { OneRunChange, SavedResult, Settings } from '@/api'
import type { Row } from '@/lib/operations'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import Field from '@/components/shared/Field.vue'
import NativeSelect from '@/components/shared/NativeSelect.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, ApiError } from '@/api'
import { units } from '@/composables/useUnits'
import { fromInputs, newRow, numberOf, toInputs, unreadableFields } from '@/lib/operations'
import { entryUnits } from '@/lib/units'
import ResultView from './ResultView.vue'

const props = defineProps<{ settings: Settings, canChangeForOneRun: boolean, canApprove: boolean }>()
const emit = defineEmits<{ saved: [], approved: [] }>()

const { t } = useI18n()

const catalog = computed(() => (props.settings.catalog ?? []) as { id: string, name: string }[])
const itemOptions = computed(() => catalog.value.map(item => ({ value: item.id, label: item.name })))
const classOptions = computed(() => {
  const classes = [...Object.keys(props.settings.coefficients?.rows ?? {}), ...Object.keys(props.settings.safety ?? {})]
  return [{ value: '', label: t('run.useDefault') }, ...[...new Set(classes)].sort().map(c => ({ value: c, label: c }))]
})
const eventOptions = computed(() => ((props.settings.events ?? []) as { id: string, name: string }[])
  .map(e => ({ value: e.id, label: e.name })))
const machineOptions = computed(() => ((props.settings.machines ?? []) as { id: string, name: string, maps_to: string }[])
  .map(m => ({ value: m.id, label: `${m.name} (${m.maps_to})` })))
const libraryOptions = computed(() => ((props.settings.measured_library ?? []) as { id: string, name: string, stitch_class: string }[])
  .map(m => ({ value: m.id, label: `${m.name} (${m.stitch_class})` })))
const lengthUnits = ['in', 'cm', 'mm', 'm', 'yd'].map(u => ({ value: u, label: u }))
const densityUnits = ['SPI', 'st/cm'].map(u => ({ value: u, label: u }))
const thicknessUnits = ['in', 'mm'].map(u => ({ value: u, label: u }))
const pathOptions = computed(() => [
  { value: '', label: t('run.useDefault') },
  { value: 'parametric', label: t('run.path.parametric') },
  { value: 'table', label: t('run.path.table') },
  { value: 'measured', label: t('run.path.measured') },
])
const methodOptions = computed(() => [
  { value: 'ratio', label: t('run.method.ratio') },
  { value: 'unravel', label: t('run.method.unravel') },
  { value: 'weighing', label: t('run.method.weighing') },
  { value: 'library', label: t('run.method.library') },
])

function blank(kind: Row['kind']) {
  const items = { needle: catalog.value[0]?.id ?? '', looper: catalog.value[1]?.id ?? catalog.value[0]?.id ?? '' }
  const row = newRow(kind, entryUnits(units.value), items)
  if (kind === 'event')
    row.event = eventOptions.value[0]?.value ?? ''
  return row
}

const orderName = ref('')
const quantity = ref('')
const rows = ref<Row[]>([blank('seam')])
const changes = ref<{ path: string, value: string }[]>([])
const problems = ref<string[]>([])
const running = ref(false)
const saved = ref<SavedResult | null>(null)

onMounted(async () => {
  const { inputs } = await api.lastInputs()
  if (inputs && inputs.operations?.length) {
    const restored = fromInputs(inputs, blank('seam'))
    orderName.value = restored.name
    quantity.value = restored.quantity
    rows.value = restored.rows
  }
})

// A new row follows the units switch; rows already typed keep the units they were typed in.
watch(units, () => {
  for (const row of rows.value) {
    if (!row.length && !row.density && !row.thickness) {
      Object.assign(row, { lengthUnit: entryUnits(units.value).length, densityUnit: entryUnits(units.value).density, thicknessUnit: entryUnits(units.value).thickness })
    }
  }
})

function addRow(kind: Row['kind']) {
  rows.value.push(blank(kind))
}

function removeRow(index: number) {
  rows.value.splice(index, 1)
}

function changeValue(text: string): OneRunChange['value'] {
  const value = numberOf(text)
  if (text.trim() === '')
    return null
  return Number.isNaN(value) ? text.trim() : value
}

async function run() {
  problems.value = []
  const unreadable = unreadableFields(quantity.value, rows.value)
  if (unreadable.length) {
    problems.value = unreadable.map(u => u.row === 0
      ? t('run.notANumber', { field: t('run.quantity') })
      : t('run.notANumberRow', { row: u.row, field: t(`run.field.${u.field}`) }))
    return
  }
  running.value = true
  saved.value = null
  try {
    const oneRun = changes.value.filter(c => c.path.trim()).map(c => ({ path: c.path.trim(), value: changeValue(c.value) }))
    saved.value = await api.run(toInputs(orderName.value, quantity.value, rows.value), oneRun)
    emit('saved')
  }
  catch (error) {
    problems.value = error instanceof ApiError ? error.problems : [String(error)]
  }
  finally {
    running.value = false
  }
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <div class="flex flex-wrap gap-3">
      <Field v-slot="{ id }" :label="t('run.orderName')">
        <Input :id="id" v-model="orderName" class="w-64" :placeholder="t('run.orderNameHint')" />
      </Field>
      <Field v-slot="{ id }" :label="t('run.quantity')">
        <Input :id="id" v-model="quantity" class="w-32" inputmode="decimal" />
      </Field>
    </div>

    <ol class="flex flex-col gap-3" data-testid="operations-editor">
      <li v-for="(row, index) in rows" :key="index" class="rounded-md border border-border bg-card p-3" :data-row="index + 1">
        <div class="mb-2 flex items-center gap-2">
          <span class="font-medium">{{ t(row.kind === 'seam' ? 'run.seamRow' : 'run.eventRow', { row: index + 1 }) }}</span>
          <Button class="ml-auto" size="sm" variant="ghost" :aria-label="t('run.removeRow', { row: index + 1 })" @click="removeRow(index)">
            {{ t('run.remove') }}
          </Button>
        </div>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-6 [&>*]:min-w-0">
          <Field v-slot="{ id }" :label="t('run.name')">
            <Input :id="id" v-model="row.name" />
          </Field>
          <template v-if="row.kind === 'seam'">
            <Field v-if="machineOptions.length" v-slot="{ id }" :label="t('run.machine')">
              <NativeSelect :id="id" v-model="row.machine" :options="[{ value: '', label: t('run.noMachine') }, ...machineOptions]" />
            </Field>
            <Field v-slot="{ id }" :label="t('run.stitchClass')">
              <NativeSelect :id="id" v-model="row.stitchClass" :options="classOptions" :disabled="!!row.machine" />
            </Field>
            <Field v-slot="{ id }" :label="t('run.field.length')">
              <div class="flex gap-1">
                <Input :id="id" v-model="row.length" inputmode="decimal" />
                <NativeSelect v-model="row.lengthUnit" class="w-20" :aria-label="t('run.lengthUnit')" :options="lengthUnits" />
              </div>
            </Field>
            <Field v-slot="{ id }" :label="t('run.field.count')">
              <Input :id="id" v-model="row.count" inputmode="decimal" :placeholder="t('run.defaultHint')" />
            </Field>
            <Field v-slot="{ id }" :label="t('run.field.density')">
              <div class="flex gap-1">
                <Input :id="id" v-model="row.density" inputmode="decimal" :placeholder="t('run.defaultHint')" />
                <NativeSelect v-model="row.densityUnit" class="w-24" :aria-label="t('run.densityUnit')" :options="densityUnits" />
              </div>
            </Field>
            <Field v-slot="{ id }" :label="t('run.field.thickness')">
              <div class="flex gap-1">
                <Input :id="id" v-model="row.thickness" inputmode="decimal" :placeholder="t('run.defaultHint')" />
                <NativeSelect v-model="row.thicknessUnit" class="w-20" :aria-label="t('run.thicknessUnit')" :options="thicknessUnits" />
              </div>
            </Field>
            <Field v-slot="{ id }" :label="t('run.ratioPath')">
              <NativeSelect :id="id" v-model="row.path" :options="pathOptions" />
            </Field>
            <template v-if="row.path === 'measured'">
              <Field v-slot="{ id }" :label="t('run.method.label')">
                <NativeSelect :id="id" v-model="row.method" :options="methodOptions" />
              </Field>
              <Field v-if="row.method === 'ratio'" v-slot="{ id }" :label="t('run.field.ratio')">
                <Input :id="id" v-model="row.ratio" inputmode="decimal" />
              </Field>
              <Field v-if="row.method === 'library'" v-slot="{ id }" :label="t('run.libraryEntry')">
                <NativeSelect :id="id" v-model="row.libraryId" :options="[{ value: '', label: '—' }, ...libraryOptions]" />
              </Field>
              <template v-if="row.method === 'unravel'">
                <Field v-slot="{ id }" :label="t('run.field.sample')">
                  <div class="flex gap-1">
                    <Input :id="id" v-model="row.sample" inputmode="decimal" />
                    <NativeSelect v-model="row.sampleUnit" class="w-20" :aria-label="t('run.sampleUnit')" :options="lengthUnits" />
                  </div>
                </Field>
                <Field v-slot="{ id }" :label="t('run.field.needleLength')">
                  <Input :id="id" v-model="row.needleLength" inputmode="decimal" />
                </Field>
                <Field v-slot="{ id }" :label="t('run.field.looperLength')">
                  <Input :id="id" v-model="row.looperLength" inputmode="decimal" />
                </Field>
              </template>
              <template v-if="row.method === 'weighing'">
                <Field v-slot="{ id }" :label="t('run.field.sewn')">
                  <div class="flex gap-1">
                    <Input :id="id" v-model="row.sewn" inputmode="decimal" />
                    <NativeSelect v-model="row.sewnUnit" class="w-20" :aria-label="t('run.sewnUnit')" :options="lengthUnits" />
                  </div>
                </Field>
                <Field v-slot="{ id }" :label="t('run.field.needleGrams')">
                  <Input :id="id" v-model="row.needleGrams" inputmode="decimal" />
                </Field>
                <Field v-slot="{ id }" :label="t('run.field.looperGrams')">
                  <Input :id="id" v-model="row.looperGrams" inputmode="decimal" />
                </Field>
              </template>
            </template>
          </template>
          <template v-else>
            <Field v-slot="{ id }" :label="t('run.event')">
              <NativeSelect :id="id" v-model="row.event" :options="eventOptions" />
            </Field>
            <Field v-slot="{ id }" :label="t('run.field.count')">
              <Input :id="id" v-model="row.count" inputmode="decimal" :placeholder="t('run.defaultHint')" />
            </Field>
          </template>
          <Field v-slot="{ id }" :label="t('run.needleItem')">
            <NativeSelect :id="id" v-model="row.needleItem" :options="itemOptions" />
          </Field>
          <Field v-slot="{ id }" :label="t(row.kind === 'event' ? 'run.bobbinItem' : 'run.looperItem')">
            <NativeSelect :id="id" v-model="row.looperItem" :options="itemOptions" />
          </Field>
        </div>
      </li>
    </ol>

    <div class="flex flex-wrap gap-2">
      <Button @click="addRow('seam')">
        {{ t('run.addSeam') }}
      </Button>
      <Button @click="addRow('event')">
        {{ t('run.addEvent') }}
      </Button>
    </div>

    <fieldset v-if="canChangeForOneRun" class="rounded-md border border-border p-3" data-testid="one-run">
      <legend class="px-1 font-medium">
        {{ t('run.oneRun.title') }}
      </legend>
      <p class="mb-2 text-muted-foreground">
        {{ t('run.oneRun.hint') }}
      </p>
      <div v-for="(change, index) in changes" :key="index" class="mb-2 flex flex-wrap items-end gap-2">
        <Field v-slot="{ id }" :label="t('run.oneRun.path')">
          <Input :id="id" v-model="change.path" class="w-full sm:w-80" placeholder="catalog.needle-example.waste_percent" />
        </Field>
        <Field v-slot="{ id }" :label="t('run.oneRun.value')">
          <Input :id="id" v-model="change.value" class="w-32" />
        </Field>
        <Button size="sm" variant="ghost" @click="changes.splice(index, 1)">
          {{ t('run.remove') }}
        </Button>
      </div>
      <Button size="sm" @click="changes.push({ path: '', value: '' })">
        {{ t('run.oneRun.add') }}
      </Button>
    </fieldset>

    <div>
      <Button variant="primary" :disabled="running" @click="run">
        {{ t('run.calculate') }}
      </Button>
    </div>

    <div v-if="problems.length" role="alert" class="rounded-md border border-destructive bg-destructive-soft p-3" data-testid="problems">
      <p class="font-medium">
        {{ t('run.problems') }}
      </p>
      <ul class="ml-4 list-disc">
        <li v-for="problem in problems" :key="problem">
          {{ problem }}
        </li>
      </ul>
    </div>

    <ResultView v-if="saved" :saved="saved" :can-approve="canApprove" @approved="emit('approved')" />
  </div>
</template>
