<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { motionAllowed } from '@/composables/useMotion'
import { useStableHeight } from '@/composables/useStableHeight'

// The answer card (visual standard rule 11): the one number the user came for leads, big, on a calm surface, with its
// unit and a second line under it. With no answer yet it says what to enter instead of showing a stale or zero
// number. When the answer is a minimum (an order not complete yet), the number and every line derived from it say
// "at least". While the big number is scrolled out of view, a slim bar keeps it at the top of the window. On a
// phone the card never shrinks back once it has grown, so a chip appearing does not make the page jump.
const props = withDefaults(defineProps<{
  label: string
  /** The number as it is shown, or null when there is no answer yet. */
  value: string | null
  unit: string
  /** The line under the number, e.g. "0.63 of an 8 h shift". */
  second?: string
  /** What to enter to get an answer; shown when value is null. */
  empty: string
  /** The answer is a minimum: some input is not counted yet. */
  atLeast?: boolean
  /** The heading while the answer is a minimum, e.g. "At least this many hours". */
  atLeastLabel?: string
  tone?: 'normal' | 'warning'
  /** Starts the card's ids and test ids, so two cards on one page (the quick check's and Calculate's) never share
   * one: 'answer' gives answer-label, answer-card, answer-value, answer-second and answer-empty. */
  idBase?: string
}>(), { second: '', atLeast: false, atLeastLabel: '', tone: 'normal', idBase: 'answer' })

const { t } = useI18n()
const card = ref<HTMLElement | null>(null)
const number = ref<HTMLElement | null>(null)
const changed = ref(false)
const showSlim = ref(false)
const said = ref('')
let flashTimer: ReturnType<typeof setTimeout> | undefined
let sayTimer: ReturnType<typeof setTimeout> | undefined
let observer: IntersectionObserver | undefined

useStableHeight(card)

watch(() => props.value, (now, before) => {
  // A changed value is highlighted for half a second (rule 12), unless motion is off.
  if (now != null && before != null && now !== before && motionAllowed()) {
    changed.value = true
    clearTimeout(flashTimer)
    flashTimer = setTimeout(() => (changed.value = false), 500)
  }
  // Said to a screen reader once the typing pauses, not on every key.
  clearTimeout(sayTimer)
  sayTimer = setTimeout(() => {
    said.value = now == null ? props.empty : `${props.atLeast ? `${t('calc.atLeast')} ` : ''}${now} ${props.unit}`
  }, 700)
})

onMounted(() => {
  if (typeof IntersectionObserver !== 'function')
    return
  // Made even while there is no answer yet (an answer worked out by the server arrives after the card mounts), so the
  // number is watched as soon as it appears.
  observer = new IntersectionObserver(([entry]) => {
    showSlim.value = !entry.isIntersecting && entry.boundingClientRect.top < 0
  })
  if (number.value)
    observer.observe(number.value)
})
// The number leaves the page while there is no answer and comes back as a new element: watch the new one.
watch(number, (el, old) => {
  if (old)
    observer?.unobserve(old)
  if (el)
    observer?.observe(el)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  clearTimeout(flashTimer)
  clearTimeout(sayTimer)
})

function backToCard() {
  card.value?.scrollIntoView({ behavior: motionAllowed() ? 'smooth' : 'auto', block: 'start' })
  card.value?.focus({ preventScroll: true })
}
</script>

<template>
  <section
    ref="card"
    class="answer"
    :class="{ warning: tone === 'warning', partial: atLeast }"
    tabindex="-1"
    :aria-labelledby="`${idBase}-label`"
    :data-testid="`${idBase}-card`"
  >
    <h2 :id="`${idBase}-label`" class="answer-label">
      <slot name="icon" />
      <span>{{ atLeast && value != null && atLeastLabel ? atLeastLabel : label }}</span>
    </h2>
    <slot name="note" />
    <template v-if="value == null">
      <p class="answer-empty" :data-testid="`${idBase}-empty`">{{ empty }}</p>
      <slot name="empty" />
    </template>
    <template v-else>
      <div class="answer-row">
        <span ref="number" class="big num" :class="{ changed }" :data-testid="`${idBase}-value`">{{ value }}</span>
        <span class="unit">{{ unit }}</span>
      </div>
      <p v-if="second" class="second num" :data-testid="`${idBase}-second`">{{ second }}</p>
      <slot name="meter" />
      <slot />
    </template>
    <div class="actions">
      <slot name="actions" />
    </div>
    <p class="sr-only" aria-live="polite" aria-atomic="true">{{ said }}</p>
  </section>
  <div v-if="value != null" class="slim" :class="{ show: showSlim }" :aria-hidden="!showSlim">
    <button type="button" class="slim-in" :tabindex="showSlim ? 0 : -1" @click="backToCard">
      <span v-if="atLeast">{{ t('calc.atLeast') }}</span>
      <span class="slim-big num">{{ value }}</span>
      <span>{{ unit }}</span>
      <span v-if="second" class="slim-second">{{ second }}</span>
    </button>
  </div>
</template>

<style scoped>
.answer { background: var(--answer); border: 1px solid var(--border); border-radius: var(--radius-xl); padding: 18px 20px 20px; transition: background-color var(--duration-slow) var(--ease-out), border-color var(--duration-slow) var(--ease-out); }
.answer.warning { background: var(--warning-soft); border-color: var(--warning-line); }
.answer-label { display: flex; align-items: center; gap: 8px; font: 600 16px/1.3 var(--font-sans); letter-spacing: 0; color: var(--muted-foreground); }
.answer-label :deep(svg) { color: var(--subtle-foreground); }
.answer-row { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 12px; margin: 2px 0; }
.big { font: 800 clamp(52px, 7cqi, 88px)/0.95 var(--font-display); letter-spacing: -0.03em; color: var(--foreground); border-radius: 6px; transition: background-color var(--duration-base), box-shadow var(--duration-base); }
.big.changed { background-color: var(--primary-soft); box-shadow: 0 0 0 3px var(--primary-soft); }
.partial .big, .partial .unit, .partial .second { color: var(--subtle-foreground); }
.unit { font: 600 22px/1.1 var(--font-display); color: var(--muted-foreground); }
.second { font-size: 16px; font-weight: 600; color: var(--muted-foreground); margin: 0 0 10px; }
.answer-empty { font: 700 24px/1.25 var(--font-display); color: var(--muted-foreground); margin: 6px 0 4px; max-width: 18ch; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.actions:empty { display: none; }
.slim { position: fixed; top: 0; left: 0; right: 0; z-index: 6; pointer-events: none; }
.slim-in { pointer-events: auto; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; width: 100%; min-height: 44px; padding: 6px 28px; border: 0; border-bottom: 1px solid var(--border-strong); color: var(--foreground); background: color-mix(in srgb, var(--answer) 94%, transparent); backdrop-filter: blur(8px); box-shadow: var(--shadow-card); cursor: pointer; text-align: left; visibility: hidden; transform: translateY(calc(-100% * var(--motion-scale))); transition: transform var(--duration-base) var(--ease-out), visibility 0s linear var(--duration-base); font-size: 14px; }
.slim.show .slim-in { visibility: visible; transform: none; transition: transform var(--duration-base) var(--ease-out); }
.slim-big { font: 800 22px/1 var(--font-display); letter-spacing: -0.02em; }
.slim-second { color: var(--muted-foreground); }
</style>
