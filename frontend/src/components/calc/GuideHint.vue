<script setup lang="ts">
import { IconCompass } from '@tabler/icons-vue'

// The guide's next step (rule 13): one line, in one fixed place above the inputs, naming the next field to fill.
// The field it names gets a band and a side bar, and points to this line with aria-describedby, so a screen reader
// reads the hint with the field. Its height stays put as the text changes, so the inputs never jump.
defineProps<{ id: string, text: string }>()
</script>

<template>
  <p :id="id" class="gslot" data-testid="guide-hint">
    <IconCompass class="ic" aria-hidden="true" /><span>{{ text }}</span>
  </p>
</template>

<style scoped>
.gslot { display: flex; gap: 8px; align-items: flex-start; min-height: 52px; font-size: 14px; color: var(--foreground); font-weight: 600; margin: 0 0 12px; padding: 4px 12px; border-left: 4px solid var(--muted-foreground); background: var(--secondary); border-radius: 0 8px 8px 0; }
.gslot :deep(svg) { margin-top: 2px; color: var(--subtle-foreground); }
@container (max-width: 700px) { .gslot { min-height: 72px; } }
</style>
