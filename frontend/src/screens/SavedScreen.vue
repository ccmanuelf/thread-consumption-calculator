<script setup lang="ts">
import type { Lang, SavedResult, SavedSummary } from '@/api'
import { IconHistory } from '@tabler/icons-vue'
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import CalcLayout from '@/components/calc/CalcLayout.vue'
import ItemsPanel from '@/components/thread/ItemsPanel.vue'
import ResultDetails from '@/components/thread/ResultDetails.vue'
import ThreadAnswer from '@/components/thread/ThreadAnswer.vue'
import { api } from '@/api'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'
import { personName, sampleText } from '@/lib/shipped'
import { shown } from '@/lib/units'

// Saved results: the list, and one result opened as the Run screen shows it, read again in the reader's language
// and units. A saved result is never edited.
defineProps<{ canApprove: boolean, solo: boolean }>()
const emit = defineEmits<{ approved: [] }>()

const { t } = useI18n()
const list = ref<SavedSummary[]>([])
const open = ref<SavedResult | null>(null)
// The server says whether older results remain below the page: the button asks for the next page.
const more = ref(false)

async function refresh() {
  const page = await api.results()
  list.value = page.rows
  more.value = page.more
}

async function older() {
  const page = await api.results(list.value[list.value.length - 1].id)
  list.value = [...list.value, ...page.rows]
  more.value = page.more
}

async function show(id: number) {
  open.value = await api.result(id, language.value as Lang, units.value)
}

watch([language, units], () => {
  if (open.value?.id)
    show(open.value.id)
})

onMounted(refresh)
defineExpose({ refresh })
</script>

<template>
  <div class="@container">
    <div class="shell-wrap pt-5">
      <section class="panel" aria-labelledby="saved-heading">
        <h2 id="saved-heading" class="hic"><IconHistory class="ic" aria-hidden="true" />{{ t('saved.title') }}</h2>
        <p v-if="!list.length" class="muted">{{ t('saved.none') }}</p>
        <div v-else class="scroll">
          <table data-testid="saved-list">
            <thead>
              <tr>
                <th class="r">#</th>
                <th>{{ t('saved.order') }}</th>
                <th class="r">{{ t('saved.quantity') }}</th>
                <th class="wide">{{ t('saved.by') }}</th>
                <th class="wide">{{ t('saved.at') }}</th>
                <th class="r wide">{{ t('saved.version') }}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in list" :key="row.id" :class="{ picked: open?.id === row.id }">
                <td class="r">{{ row.id }}</td>
                <td>{{ sampleText(row.order.name, language) }}</td>
                <td class="r num">{{ shown(row.order.quantity, 0, language) }}</td>
                <td class="wide">{{ personName(row.created_by, language, solo) }}</td>
                <td class="wide">{{ new Date(row.created_at).toLocaleString(language) }}</td>
                <td class="r wide">{{ row.settings_version }}</td>
                <td>
                  <button type="button" class="obtn" :aria-label="t('saved.openOne', { id: row.id })" @click="show(row.id)">
                    {{ t('saved.open') }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
          <button v-if="more" type="button" class="obtn older" data-testid="saved-older" @click="older">
            {{ t('saved.older') }}
          </button>
        </div>
      </section>
    </div>
    <CalcLayout v-if="open" data-testid="saved-result">
      <template #answer>
        <ThreadAnswer :view="open" :empty="''" math-id="saved-math">
          <p class="meta">{{ t('result.meta', { id: open.id, name: open.results.order.name, version: open.settings_version, by: personName(open.created_by, language, solo), at: new Date(open.created_at ?? '').toLocaleString(language) }) }}</p>
        </ThreadAnswer>
      </template>
      <template #side>
        <ItemsPanel :view="open" />
      </template>
      <div class="shell-wrap">
        <!-- Keyed by the result, so each saved result opens with its detail folded and its own approvals. -->
        <ResultDetails :key="open.id ?? ''" :view="open" math-id="saved-math" :can-approve="canApprove" @approved="emit('approved')" />
      </div>
    </CalcLayout>
  </div>
</template>

<style scoped>
.panel { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-xl); padding: 20px; }
.hic { display: flex; align-items: center; gap: 8px; font-size: 17px; font-weight: 700; margin-bottom: 10px; }
.hic :deep(svg) { color: var(--subtle-foreground); }
.muted { color: var(--muted-foreground); font-size: 14px; margin: 0; }
.meta { font-size: 14px; color: var(--muted-foreground); margin: 0; }
.scroll { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th { text-align: left; font-weight: 600; color: var(--muted-foreground); padding: 6px 10px; border-bottom: 1px solid var(--border-strong); }
td { padding: 4px 10px; border-bottom: 1px solid var(--border); }
tr.picked td { background: var(--secondary); }
.r { text-align: right; }
.older { margin-top: 10px; }
/* On a phone the list keeps the number, the order, its quantity and Open in view; who saved it and when show once
   it is opened. */
@container (max-width: 700px) { .panel { padding: 14px; border-radius: var(--radius); } .wide { display: none; } }
</style>
