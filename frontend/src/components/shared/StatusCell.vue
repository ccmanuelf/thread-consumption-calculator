<script setup lang="ts">
import StatusChip from './StatusChip.vue'

// A grid cell renderer. The row supplies its tone in a `tone` field, and the cell's value is the word.
defineProps<{
  params: {
    value: string
    data: { tone: 'success' | 'warning' | 'danger' | 'neutral' }
  }
}>()
</script>

<template>
  <StatusChip :tone="params.data.tone" :label="params.value" />
</template>
