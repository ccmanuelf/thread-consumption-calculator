<script setup lang="ts">
import type { SettingsAnswer } from '@/api'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { toast } from 'vue-sonner'
import Field from '@/components/shared/Field.vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, ApiError } from '@/api'
import { language } from '@/i18n'
import { numberOf } from '@/lib/operations'

const props = defineProps<{ answer: SettingsAnswer }>()
const emit = defineEmits<{ saved: [] }>()

const { t, te } = useI18n()
const draft = ref<Record<string, any>>({})
const json = ref('')
const note = ref('')
const problems = ref<string[]>([])
const editable = computed(() => props.answer.editable)
const showsPrices = computed(() => (draft.value.catalog ?? []).some((item: Record<string, unknown>) => 'cone_price' in item))

watch(() => props.answer, (answer) => {
  // A JSON copy: the settings are plain JSON, and structuredClone refuses the reactive proxy the prop arrives in.
  draft.value = JSON.parse(JSON.stringify(answer.settings))
  json.value = JSON.stringify(answer.settings, null, 2)
}, { immediate: true })

const text = (value: unknown) => (value === null || value === undefined ? '' : String(value))

// A number typed in a settings field. Blank is kept as null and anything unreadable as the text, so the server's
// check names it instead of the page guessing.
function setNumber(target: Record<string, any>, key: string, value: string | number) {
  const typed = String(value)
  const n = numberOf(typed)
  target[key] = n === null ? null : Number.isNaN(n) ? typed : n
}

function setValue(target: Record<string, any>, key: string, value: string | number) {
  const typed = String(value)
  const n = numberOf(typed)
  target[key] = n === null || Number.isNaN(n) ? typed : n
}

// A default's label in plain words, with its unit when it has one; an unknown key still shows, readably.
function defaultLabel(key: string, unit: unknown) {
  const name = te(`settings.default.${key}`) ? t(`settings.default.${key}`) : key.replace(/_/g, ' ')
  return unit ? `${name} (${unit})` : name
}

function addItem() {
  const d = draft.value.defaults ?? {}
  const taken = new Set((draft.value.catalog ?? []).map((item: Record<string, unknown>) => item.id))
  let n = (draft.value.catalog?.length ?? 0) + 1
  while (taken.has(`item-${n}`))
    n += 1
  const item: Record<string, unknown> = {
    id: `item-${n}`,
    name: `Item ${n}`,
    tex: 27,
    color: '',
    waste_percent: d.waste_percent?.value ?? 15,
    cone_length_m: d.cone_length_m?.value ?? 5000,
    source: 'entered',
  }
  if (showsPrices.value)
    item.cone_price = null
  draft.value.catalog.push(item)
}

function applyJson() {
  try {
    draft.value = JSON.parse(json.value)
    problems.value = []
  }
  catch (error) {
    problems.value = [t('settings.badJson', { error: String(error) })]
  }
}

async function save() {
  problems.value = []
  try {
    const answer = await api.saveSettings(draft.value, note.value.trim(), props.answer.version)
    toast.success(t('settings.saved', { version: answer.version }))
    note.value = ''
    emit('saved')
  }
  catch (error) {
    problems.value = error instanceof ApiError ? error.problems : [String(error)]
  }
}
</script>

<template>
  <div class="flex flex-col gap-6" data-testid="settings">
    <p class="text-muted-foreground">
      {{ t(editable ? 'settings.editable' : 'settings.readOnly', { version: answer.version }) }}
    </p>

    <section>
      <h3 class="mb-2 text-heading-2">
        {{ t('settings.defaults') }}
      </h3>
      <div class="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
        <Field v-for="(entry, key) in draft.defaults" :key="key" v-slot="{ id }" :label="defaultLabel(String(key), entry.unit)">
          <Input :id="id" :model-value="text(entry.value)" :disabled="!editable" @update:model-value="setValue(entry, 'value', $event)" />
        </Field>
      </div>
    </section>

    <section>
      <h3 class="mb-2 text-heading-2">
        {{ t('settings.catalog') }}
      </h3>
      <div class="overflow-x-auto rounded-md border border-border bg-card">
        <table class="w-full text-body" data-testid="catalog">
          <thead class="border-b border-border text-left text-muted-foreground">
            <tr>
              <th class="px-2 py-1">id</th>
              <th class="px-2 py-1">{{ t('settings.col.name') }}</th>
              <th class="px-2 py-1">tex</th>
              <th class="px-2 py-1">{{ t('settings.col.color') }}</th>
              <th class="px-2 py-1">{{ t('settings.col.waste') }}</th>
              <th class="px-2 py-1">{{ t('settings.col.cone') }}</th>
              <th v-if="showsPrices" class="px-2 py-1">{{ t('settings.col.price') }}</th>
              <th class="px-2 py-1">{{ t('settings.col.source') }}</th>
              <th v-if="editable" class="px-2 py-1" />
            </tr>
          </thead>
          <tbody>
            <tr v-for="(item, index) in draft.catalog" :key="index" class="border-b border-border last:border-0">
              <td class="px-2 py-1"><Input v-model="item.id" :disabled="!editable" class="w-36" :aria-label="t('settings.fieldOf', { field: 'id', row: Number(index) + 1 })" /></td>
              <td class="px-2 py-1"><Input v-model="item.name" :disabled="!editable" class="w-40" :aria-label="t('settings.fieldOf', { field: t('settings.col.name'), row: Number(index) + 1 })" /></td>
              <td class="px-2 py-1"><Input :model-value="text(item.tex)" :disabled="!editable" class="w-20" :aria-label="t('settings.fieldOf', { field: 'tex', row: Number(index) + 1 })" @update:model-value="setNumber(item, 'tex', $event)" /></td>
              <td class="px-2 py-1"><Input :model-value="text(item.color)" :disabled="!editable" class="w-28" :aria-label="t('settings.fieldOf', { field: t('settings.col.color'), row: Number(index) + 1 })" @update:model-value="item.color = String($event)" /></td>
              <td class="px-2 py-1"><Input :model-value="text(item.waste_percent)" :disabled="!editable" class="w-20" :aria-label="t('settings.fieldOf', { field: t('settings.col.waste'), row: Number(index) + 1 })" @update:model-value="setNumber(item, 'waste_percent', $event)" /></td>
              <td class="px-2 py-1"><Input :model-value="text(item.cone_length_m)" :disabled="!editable" class="w-24" :aria-label="t('settings.fieldOf', { field: t('settings.col.cone'), row: Number(index) + 1 })" @update:model-value="setNumber(item, 'cone_length_m', $event)" /></td>
              <td v-if="showsPrices" class="px-2 py-1"><Input :model-value="text(item.cone_price)" :disabled="!editable" class="w-24" :aria-label="t('settings.fieldOf', { field: t('settings.col.price'), row: Number(index) + 1 })" @update:model-value="setNumber(item, 'cone_price', $event)" /></td>
              <td class="px-2 py-1">{{ item.source }}</td>
              <td v-if="editable" class="px-2 py-1">
                <Button size="sm" variant="ghost" @click="draft.catalog.splice(index, 1)">
                  {{ t('settings.remove') }}
                </Button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <Button v-if="editable" class="mt-2" size="sm" @click="addItem">
        {{ t('settings.addItem') }}
      </Button>
    </section>

    <section>
      <h3 class="mb-2 text-heading-2">
        {{ t('settings.events') }}
      </h3>
      <div class="overflow-x-auto rounded-md border border-border bg-card">
        <table class="w-full text-body" data-testid="events">
          <thead class="border-b border-border text-left text-muted-foreground">
            <tr>
              <th class="px-2 py-1">{{ t('settings.col.name') }}</th>
              <th class="px-2 py-1">{{ t('settings.col.perEvent') }}</th>
              <th class="px-2 py-1">{{ t('settings.col.needle') }}</th>
              <th class="px-2 py-1">{{ t('settings.col.bobbin') }}</th>
              <th class="px-2 py-1">{{ t('settings.col.source') }}</th>
              <th class="px-2 py-1">{{ t('settings.col.note') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(event, index) in draft.events" :key="event.id" class="border-b border-border last:border-0">
              <td class="px-2 py-1">{{ event.name }}</td>
              <td class="px-2 py-1"><Input :model-value="text(event.value_m)" :disabled="!editable" class="w-24" :aria-label="t('settings.fieldOf', { field: t('settings.col.perEvent'), row: Number(index) + 1 })" @update:model-value="setNumber(event, 'value_m', $event)" /></td>
              <td class="px-2 py-1"><Input :model-value="text(event.needle)" :disabled="!editable" class="w-20" :aria-label="t('settings.fieldOf', { field: t('settings.col.needle'), row: Number(index) + 1 })" @update:model-value="setNumber(event, 'needle', $event)" /></td>
              <td class="px-2 py-1"><Input :model-value="text(event.bobbin)" :disabled="!editable" class="w-20" :aria-label="t('settings.fieldOf', { field: t('settings.col.bobbin'), row: Number(index) + 1 })" @update:model-value="setNumber(event, 'bobbin', $event)" /></td>
              <td class="px-2 py-1">{{ event.source }}</td>
              <td class="px-2 py-1">{{ event.note }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-if="draft.measured_library?.length">
      <h3 class="mb-2 text-heading-2">
        {{ t('settings.measured') }}
      </h3>
      <ul class="ml-4 list-disc">
        <li v-for="entry in draft.measured_library" :key="entry.id">
          {{ entry.name }} · {{ entry.stitch_class }} · R {{ entry.ratio }} · {{ entry.note }}
        </li>
      </ul>
    </section>

    <section>
      <details>
        <summary class="cursor-pointer text-heading-2">
          {{ t('settings.advanced') }}
        </summary>
        <p class="my-2 text-muted-foreground">
          {{ t('settings.advancedHint') }}
        </p>
        <textarea
          v-model="json"
          :readonly="!editable"
          rows="20"
          :aria-label="t('settings.advanced')"
          class="w-full rounded-md border border-input bg-card p-2 font-mono text-label"
        />
        <Button v-if="editable" size="sm" @click="applyJson">
          {{ t('settings.applyJson') }}
        </Button>
      </details>
    </section>

    <section v-if="editable" class="flex flex-wrap items-end gap-3">
      <Field v-slot="{ id }" :label="t('settings.note')" class="w-full max-w-96 min-w-0">
        <Input :id="id" v-model="note" class="w-full" />
      </Field>
      <Button variant="primary" @click="save">
        {{ t('settings.save') }}
      </Button>
    </section>

    <div v-if="problems.length" role="alert" class="rounded-md border border-destructive bg-destructive-soft p-3">
      <ul class="ml-4 list-disc">
        <li v-for="problem in problems" :key="problem">
          {{ problem }}
        </li>
      </ul>
    </div>

    <section>
      <h3 class="mb-2 text-heading-2">
        {{ t('settings.history') }}
      </h3>
      <ul class="ml-4 list-disc" data-testid="history">
        <li v-for="entry in answer.history" :key="entry.version">
          {{ t('settings.historyLine', { version: entry.version, by: entry.created_by, at: new Date(entry.created_at).toLocaleString(language), note: entry.note }) }}
        </li>
      </ul>
    </section>
  </div>
</template>
