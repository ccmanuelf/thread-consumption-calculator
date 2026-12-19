<script setup lang="ts">
import { useI18n } from 'vue-i18n'

// The guide's switch (rule 13): a real switch, in words, in plain view, never hidden in a menu. On a phone the
// shorter word "Guide" stands in for "Step-by-step guide"; the state word stays.
defineProps<{ on: boolean }>()
defineEmits<{ toggle: [] }>()
const { t } = useI18n()
</script>

<template>
  <button
    type="button"
    class="gsw"
    role="switch"
    :aria-checked="on"
    data-testid="guide-switch"
    @click="$emit('toggle')"
  >
    <span class="track" aria-hidden="true" />
    <span class="long">{{ t('calc.guide.name') }}</span><span class="short">{{ t('calc.guide.short') }}</span>
    <span class="state">{{ on ? t('calc.guide.on') : t('calc.guide.off') }}</span>
  </button>
</template>

<style scoped>
.gsw { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 16px 0 12px; border: 1px solid var(--input); border-radius: 12px; background: var(--card); color: var(--foreground); font-weight: 600; font-size: 15px; cursor: pointer; white-space: nowrap; }
.track { position: relative; flex: none; width: 40px; height: 24px; border-radius: 12px; border: 1.5px solid var(--input); background: var(--card); transition: background-color var(--duration-fast), border-color var(--duration-fast); }
.track::after { content: ""; position: absolute; top: 2.5px; left: 3px; width: 16px; height: 16px; border-radius: 50%; background: var(--input); transition: transform var(--duration-fast) var(--ease-out), background-color var(--duration-fast); }
.gsw[aria-checked="true"] .track { background: var(--muted-foreground); border-color: var(--muted-foreground); }
.gsw[aria-checked="true"] .track::after { background: var(--card); transform: translateX(15px); }
.state { font-weight: 700; }
.short { display: none; }
@container (max-width: 700px) { .long { display: none; } .short { display: inline; } }
</style>
