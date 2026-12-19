<script setup lang="ts">
import { computed } from 'vue'

// How full the horizon is, at a glance beside the answer: a row of thin ticks fills with the share used. Past the
// horizon, the ticks rescale so the horizon sits at a line, and the ticks past it turn amber. Its words are in the
// answer card; the bar itself is hidden from screen readers.
const props = withDefaults(defineProps<{ used: number, horizon: number, ticks?: number }>(), { ticks: 48 })

const cells = computed(() => {
  const total = props.ticks
  if (!(props.horizon > 0) || !(props.used >= 0))
    return Array.from({ length: total }, () => 'empty')
  if (props.used <= props.horizon) {
    const filled = Math.round((props.used / props.horizon) * total)
    return Array.from({ length: total }, (_, i) => (i < filled ? 'filled' : 'empty'))
  }
  const at = Math.min(total - 1, Math.max(1, Math.round((props.horizon / props.used) * total)))
  return Array.from({ length: total }, (_, i) => (i < at ? 'filled' : i === at ? 'over horizon' : 'over'))
})
</script>

<template>
  <div class="ticks" aria-hidden="true" data-testid="tick-bar">
    <i v-for="(cell, i) in cells" :key="i" :class="cell" />
  </div>
</template>

<style scoped>
.ticks { display: flex; align-items: center; gap: 3px; height: 28px; margin: 4px 0; max-width: 100%; overflow: hidden; }
.ticks i { flex: 0 0 2px; height: 20px; border-radius: 1px; background: var(--tick); transition: background-color var(--duration-fast); }
.ticks i.filled { background: var(--primary); }
.ticks i.over { background: var(--warning); }
.ticks i.horizon { position: relative; overflow: visible; }
.ticks i.horizon::before { content: ""; position: absolute; left: -3px; top: -4px; bottom: -4px; width: 2px; border-radius: 1px; background: var(--foreground); }
</style>
