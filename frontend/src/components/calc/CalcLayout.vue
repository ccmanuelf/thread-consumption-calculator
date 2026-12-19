<script setup lang="ts">
// The slim lead layout (visual standard rule 11): the answer card leads. Narrow, everything stacks: the answer, the
// inputs, then the side panel. From 980px the answer and the side panel share the left column and the inputs sit
// beside them, so the answer stays in view while the user types. From 1500px the three sit side by side.
</script>

<template>
  <div class="@container">
    <div class="calc-top shell-wrap">
      <div class="calc-answer">
        <slot name="answer" />
      </div>
      <div class="calc-inputs">
        <slot name="inputs" />
      </div>
      <div v-if="$slots.side" class="calc-side">
        <slot name="side" />
      </div>
    </div>
    <slot />
  </div>
</template>

<style scoped>
.calc-top { display: grid; grid-template-columns: minmax(0, 1fr); grid-template-areas: "ans" "inputs" "side"; gap: 16px; padding-top: 20px; align-items: start; }
.calc-answer { grid-area: ans; }
.calc-inputs { grid-area: inputs; }
.calc-side { grid-area: side; }
@container (min-width: 980px) {
  .calc-top { grid-template-columns: minmax(330px, 0.8fr) minmax(0, 1.25fr); grid-template-areas: "ans inputs" "side inputs"; grid-template-rows: auto 1fr; gap: 20px 28px; }
}
@container (min-width: 1500px) {
  .calc-top { grid-template-columns: minmax(340px, 0.8fr) minmax(0, 1.3fr) minmax(320px, 0.75fr); grid-template-areas: "ans inputs side"; grid-template-rows: auto; }
}
@container (max-width: 700px) {
  .calc-top { padding-top: 12px; }
}
</style>
