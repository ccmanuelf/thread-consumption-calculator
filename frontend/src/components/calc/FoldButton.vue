<script setup lang="ts">
import { IconChevronDown } from '@tabler/icons-vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

// The button that opens and closes one folded section of working detail (lib/folds.ts). It sits in the section's
// header, says what it does in words, and names its section for a screen reader, so the fold buttons under one answer
// each read as their words followed by their own section's heading, not as identical "Show"s.
// The section's content carries the id named in `controls`.
const props = defineProps<{ controls: string, name?: string, show?: string, hide?: string }>()
const open = defineModel<boolean>('open', { default: false })
const { t } = useI18n()
const label = computed(() => (open.value ? (props.hide ?? t('calc.fold.hide')) : (props.show ?? t('calc.fold.show'))))
// The spoken name starts with the words on the button, then the section's (WCAG 2.5.3, label in name).
const spoken = computed(() => (props.name ? `${label.value} ${props.name}` : undefined))
</script>

<template>
  <button
    type="button"
    class="obtn fold-btn"
    :aria-expanded="open ? 'true' : 'false'"
    :aria-controls="controls"
    :aria-label="spoken"
    data-testid="fold-toggle"
    @click="open = !open"
  >
    <IconChevronDown class="ic chev" :class="{ up: open }" aria-hidden="true" />
    <span>{{ label }}</span>
  </button>
</template>

<style scoped>
.fold-btn { margin-left: auto; min-height: 40px; }
@container (max-width: 700px) { .fold-btn { min-height: 44px; } }
.chev { transition: transform var(--duration-fast); }
.chev.up { transform: rotate(180deg); }
</style>
