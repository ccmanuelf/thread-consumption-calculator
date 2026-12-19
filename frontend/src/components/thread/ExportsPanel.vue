<script setup lang="ts">
import type { ExportFormat } from '@/api'
import { IconDownload } from '@tabler/icons-vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/api'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'

// The exports of a saved result, placed right under the answer card so "the exports are under the answer" is true
// wherever the screen puts the answer.
const props = defineProps<{ id: number }>()
const { t } = useI18n()
const formats: ExportFormat[] = ['pdf', 'xlsx', 'csv', 'json']
const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone
const exportUrl = (format: ExportFormat) => api.exportUrl(props.id, format, units.value, language.value, 'bom', timeZone)
</script>

<template>
  <section class="panel" aria-labelledby="exports-heading" data-testid="exports">
    <div class="ph">
      <h3 id="exports-heading" class="hic"><IconDownload class="ic" aria-hidden="true" />{{ t('result.exportTitle', { id }) }}</h3>
      <span class="muted">{{ t('result.exportLead') }}</span>
    </div>
    <div class="links">
      <a v-for="format in formats" :key="format" :href="exportUrl(format)" download class="obtn" :data-format="format">
        {{ t(`result.export.${format}`) }}
      </a>
    </div>
  </section>
</template>

<style scoped>
.panel { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-xl); padding: 16px 20px; margin-top: 12px; min-width: 0; }
.ph { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
.ph h3 { font-size: 17px; font-weight: 700; }
.hic { display: inline-flex; align-items: center; gap: 8px; }
.hic :deep(svg) { color: var(--subtle-foreground); }
.muted { color: var(--muted-foreground); font-size: 14px; }
.links { display: flex; flex-wrap: wrap; gap: 8px; }
@container (max-width: 700px) { .panel { padding: 14px; border-radius: var(--radius); } }
</style>
