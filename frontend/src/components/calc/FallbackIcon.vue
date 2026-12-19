<script setup lang="ts">
import type { Component } from 'vue'

// Rule 18's fallback: a Phosphor icon (MIT), only where Tabler has none. It is drawn at Tabler's size, 18px, and in
// Phosphor's bold weight, the one nearest Tabler's stroke: Tabler's 2-unit stroke on its 24-unit grid draws 1.5px at
// 18px; Phosphor's strokes on its 256-unit grid draw 1.69px bold and 1.13px regular. So the two sets read as one.
defineProps<{ icon: Component }>()
</script>

<template>
  <component :is="icon" :size="18" weight="bold" class="ic" aria-hidden="true" data-icon-set="phosphor" />
</template>
