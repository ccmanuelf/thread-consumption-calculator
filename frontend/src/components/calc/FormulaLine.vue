<script setup lang="ts">
import type { Formula } from '@/lib/formula'

// One named formula (rule 16): the formula in plain-word names, then the same formula with this run's numbers and
// its result, so it can be checked with a calculator.
defineProps<{ formula: Formula }>()
</script>

<template>
  <div class="fx" data-testid="formula">
    <p class="fx-f">
      <template v-for="(part, i) in formula.formula" :key="i">
        <b v-if="i === 0 && part.type === 'name'">{{ part.text }}</b>
        <span v-else-if="part.type === 'name'" class="vn">{{ part.text }}</span>
        <template v-else>{{ part.text }}</template>
      </template>
    </p>
    <p class="fx-v">
      <template v-for="(part, i) in formula.values" :key="i">
        <b v-if="i === formula.values.length - 1">{{ part.text }}</b>
        <template v-else>{{ part.text }}</template>
      </template>
      <template v-if="formula.unit">&nbsp;{{ formula.unit }}</template>
    </p>
  </div>
</template>

<style scoped>
.fx { padding: 8px 0 10px; border-top: 1px dashed var(--border); }
.fx:first-child { border-top: 0; }
.fx p { margin: 0; overflow-wrap: anywhere; }
.fx-f { font-size: 15px; line-height: 1.55; }
.fx-f b { font-weight: 700; }
.vn { background: var(--secondary); border-radius: 4px; padding: 0 4px; }
.fx-v { font-size: 14px; line-height: 1.5; color: var(--muted-foreground); margin-top: 2px !important; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.fx-v b { color: var(--foreground); }
</style>
