<script setup lang="ts">
// One step of "the math behind every number" (rule 16): a heading that folds, with the step's result beside it, and
// the step's formulas inside. Steps start open: the math section folds as a whole (lib/folds.ts), and once it is open
// every step shows.
defineProps<{ index: number, title: string, result: string }>()
const open = defineModel<boolean>('open', { default: true })
</script>

<template>
  <details class="mstep" :open="open" data-testid="math-step" @toggle="open = ($event.target as HTMLDetailsElement).open">
    <summary>{{ index }} · {{ title }}<span class="result">{{ result }}</span></summary>
    <slot />
  </details>
</template>

<style scoped>
.mstep { border-top: 1px solid var(--border); }
.mstep > summary { cursor: pointer; list-style: none; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; min-height: 44px; font-weight: 700; font-size: 16px; }
.mstep > summary::-webkit-details-marker { display: none; }
.mstep > summary::before { content: ""; flex: none; width: 8px; height: 8px; border-right: 2px solid var(--muted-foreground); border-bottom: 2px solid var(--muted-foreground); transform: rotate(-45deg); transition: transform var(--duration-fast); }
.mstep[open] > summary::before { transform: rotate(45deg); }
.result { font-weight: 500; color: var(--muted-foreground); font-size: 14px; }
</style>
