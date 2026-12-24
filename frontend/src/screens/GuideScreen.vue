<script setup lang="ts">
import type { Role } from '@/api'
import { computed } from 'vue'
import { atLeast } from '@/api'
import { language } from '@/i18n'
import { readGuide, splitGuide } from '@/lib/guide'
import en from '@/guide/en.md?raw'
import es from '@/guide/es.md?raw'

// The User Guide. Its last part, for PowerUser and Admin, shows only to them: what they can change, where the change
// notes live, and the costs.
const props = defineProps<{ role: Role | null }>()
const blocks = computed(() => {
  const parts = splitGuide(language.value === 'es' ? es : en)
  return readGuide(atLeast(props.role, 'poweruser') ? `${parts.everyone}\n${parts.powerUser}` : parts.everyone)
})
</script>

<template>
  <article class="guide" data-testid="guide">
    <template v-for="(block, index) in blocks" :key="index">
      <h2 v-if="block.kind === 'title'" class="gtitle">
        {{ block.text }}
      </h2>
      <h3 v-else-if="block.kind === 'section'" :id="block.id" class="gsec">
        {{ block.text }}
      </h3>
      <p v-else-if="block.kind === 'paragraph'">
        <template v-for="(span, i) in block.spans" :key="i">
          <strong v-if="span.kind === 'bold'">{{ span.text }}</strong>
          <code v-else-if="span.kind === 'code'" class="code">{{ span.text }}</code>
          <template v-else>
            {{ span.text }}
          </template>
        </template>
      </p>
      <pre v-else class="ex">{{ block.lines.join('\n') }}</pre>
    </template>
  </article>
</template>

<style scoped>
.guide { display: flex; flex-direction: column; gap: 12px; max-width: 75ch; padding-bottom: 28px; font-size: 16px; line-height: 1.55; }
.gtitle { font: 700 26px/1.2 var(--font-display); }
.gsec { font: 700 19px/1.3 var(--font-display); margin-top: 14px; }
.code { background: var(--secondary); border-radius: 4px; padding: 0 4px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.ex { white-space: pre-wrap; overflow-wrap: anywhere; border: 1px solid var(--border); background: var(--card); border-radius: 10px; padding: 12px; font-size: 14px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
</style>
