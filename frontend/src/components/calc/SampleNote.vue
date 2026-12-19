<script setup lang="ts">
import { useI18n } from 'vue-i18n'

// The sample note (rule 15). While the sample order is untouched, the note says where the sample comes from (for a
// calculator, the published study it follows, in general words, with no names). After any change, a single edited
// value included, the order is the user's own, and the note becomes the line that the system adapts to them.
defineProps<{ sample: boolean, source: string }>()
const { t } = useI18n()
</script>

<template>
  <p class="snote" data-testid="sample-note">
    <template v-if="sample">
      <b>{{ t('calc.sample.label') }}</b> {{ source }}
    </template>
    <template v-else>
      {{ t('calc.sample.own') }}
    </template>
  </p>
</template>

<style scoped>
.snote { font-size: 14px; color: var(--muted-foreground); margin: 4px 0 8px; }
.snote b { color: var(--foreground); }
</style>
