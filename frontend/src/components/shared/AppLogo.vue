<script setup lang="ts">
// The app's own mark: one file, public/logo.svg, which is also the browser tab's icon (index.html). The app's name
// always sits beside or near it, so the mark is decoration and screen readers skip it.
withDefaults(defineProps<{ size?: number }>(), { size: 32 })
</script>

<template>
  <img src="/logo.svg" alt="" aria-hidden="true" :width="size" :height="size" class="shrink-0" data-testid="app-logo">
</template>
