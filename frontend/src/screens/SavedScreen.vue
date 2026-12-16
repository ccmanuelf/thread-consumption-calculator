<script setup lang="ts">
import type { SavedResult, SavedSummary } from '@/api'
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Button } from '@/components/ui/button'
import { api } from '@/api'
import { language } from '@/i18n'
import { shown } from '@/lib/units'
import ResultView from './ResultView.vue'

defineProps<{ canApprove: boolean }>()
const emit = defineEmits<{ approved: [] }>()

const { t } = useI18n()
const list = ref<SavedSummary[]>([])
const open = ref<SavedResult | null>(null)

async function refresh() {
  list.value = await api.results()
}

async function show(id: number) {
  open.value = await api.result(id)
}

onMounted(refresh)
defineExpose({ refresh })
</script>

<template>
  <div class="flex flex-col gap-4">
    <p v-if="!list.length" class="text-muted-foreground">
      {{ t('saved.none') }}
    </p>
    <div v-else class="overflow-x-auto rounded-md border border-border bg-card">
      <table class="w-full text-body" data-testid="saved-list">
        <thead class="border-b border-border text-left text-muted-foreground">
          <tr>
            <th class="px-3 py-1 text-right">#</th>
            <th class="px-3 py-1">{{ t('saved.order') }}</th>
            <th class="px-3 py-1 text-right">{{ t('saved.quantity') }}</th>
            <th class="px-3 py-1">{{ t('saved.by') }}</th>
            <th class="px-3 py-1">{{ t('saved.at') }}</th>
            <th class="px-3 py-1 text-right">{{ t('saved.version') }}</th>
            <th class="px-3 py-1" />
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in list" :key="row.id" class="border-b border-border last:border-0">
            <td class="px-3 py-1 text-right">{{ row.id }}</td>
            <td class="px-3 py-1">{{ row.order.name }}</td>
            <td class="px-3 py-1 text-right">{{ shown(row.order.quantity, 0, language) }}</td>
            <td class="px-3 py-1">{{ row.created_by }}</td>
            <td class="px-3 py-1">{{ new Date(row.created_at).toLocaleString(language) }}</td>
            <td class="px-3 py-1 text-right">{{ row.settings_version }}</td>
            <td class="px-3 py-1">
              <Button size="sm" :aria-label="t('saved.openOne', { id: row.id })" @click="show(row.id)">
                {{ t('saved.open') }}
              </Button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <ResultView v-if="open" :saved="open" :can-approve="canApprove" @approved="emit('approved')" />
  </div>
</template>
