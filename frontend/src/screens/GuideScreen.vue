<script setup lang="ts">
import { computed } from 'vue'
import { language } from '@/i18n'
import { readGuide } from '@/lib/guide'
import en from '@/guide/en.md?raw'
import es from '@/guide/es.md?raw'

const blocks = computed(() => readGuide(language.value === 'es' ? es : en))
</script>

<template>
  <article class="flex max-w-3xl flex-col gap-3" data-testid="guide">
    <template v-for="(block, index) in blocks" :key="index">
      <h2 v-if="block.kind === 'title'" class="text-heading-3">
        {{ block.text }}
      </h2>
      <h3 v-else-if="block.kind === 'section'" :id="block.id" class="mt-2 text-heading-2">
        {{ block.text }}
      </h3>
      <p v-else-if="block.kind === 'paragraph'">
        <template v-for="(span, i) in block.spans" :key="i">
          <strong v-if="span.kind === 'bold'">{{ span.text }}</strong>
          <code v-else-if="span.kind === 'code'" class="rounded-sm bg-muted px-1 font-mono">{{ span.text }}</code>
          <template v-else>
            {{ span.text }}
          </template>
        </template>
      </p>
      <pre v-else class="overflow-x-auto rounded-md border border-border bg-card p-3 font-mono text-label">{{ block.lines.join('\n') }}</pre>
    </template>
  </article>
</template>
