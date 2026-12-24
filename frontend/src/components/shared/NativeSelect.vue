<script setup lang="ts">
// A plain select styled like the inputs. The browser's own list is the most reliable one on every device.
const model = defineModel<string>({ required: true })
defineProps<{ options: { value: string, label: string }[] }>()
</script>

<template>
  <select
    v-model="model"
    data-slot="select"
    class="h-8 @max-[700px]:h-11 rounded-md border border-input bg-card px-2 text-body outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-50"
  >
    <option v-for="option in options" :key="option.value" :value="option.value">
      {{ option.label }}
    </option>
  </select>
</template>
