<script setup lang="ts">
import type { SavedResult } from '@/api'
import { IconMathFunction, IconWeight } from '@tabler/icons-vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import AnswerCard from '@/components/calc/AnswerCard.vue'
import { motionAllowed } from '@/composables/useMotion'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'
import { reveal } from '@/lib/folds'
import { figure, shown, shownParts } from '@/lib/units'

// The answer card (rule 11): the thread one garment takes by weight, all items together, leads, as the BOM figure
// (thread spec decision 1); under it, one BOM line per thread item, then the order's weight. Cones to buy stay in the
// buying panel beside the answer, since they are a buying figure, not a consumption one.
const props = defineProps<{ view: SavedResult | null, empty: string, mathId?: string }>()
const { t } = useI18n()

const r = computed(() => props.view?.results ?? null)
// Names the product the numbers are for, as the order gives it, so a reader who did not fill the form knows.
const productLine = computed(() => {
  const order = r.value?.order
  const named = [order?.product, order?.description].filter(Boolean).join(' · ')
  return named ? t('answer.product', { product: named }) : t('answer.noProduct')
})
const us = computed(() => units.value === 'us')
// A garment takes a few thousandths of a pound, so pounds read in five decimals and grams in three.
const places = computed(() => (us.value ? 5 : 3))
const weightUnit = computed(() => (us.value ? 'lb' : 'g'))
const value = computed(() => {
  if (!r.value)
    return null
  const total = r.value.items.reduce((sum, line) => sum + (us.value ? line.per_garment_lb : line.per_garment_g), 0)
  return shown(total, places.value, language.value)
})
// Each thread item's line is shown so the lines add up to the total as shown (shownParts, the reports' rule); a line
// that is not zero but would read as zero reads in three significant figures instead, as the PDF's (exports._part).
const lines = computed(() => {
  const items = r.value?.items ?? []
  const weights = items.map(line => (us.value ? line.per_garment_lb : line.per_garment_g))
  const parts = shownParts(weights.reduce((a, b) => a + b, 0), weights, places.value)
  return items.map((line, k) => ({
    item: line.item,
    name: line.color ? `${line.name} (${line.color})` : line.name,
    weight: parts[k] === 0 && weights[k] ? figure(weights[k]!, places.value, language.value) : shown(parts[k]!, places.value, language.value),
  }))
})
// The order's weight reads in three significant figures, never fewer places than pounds' 2 or grams' 0 and never more
// than the per-garment figure: 2.64 lb or 1,197 g for an order, 0.00220 lb or 3.46 g for one garment.
function orderPlaces(weight: number) {
  const least = us.value ? 2 : 0
  if (!(weight > 0))
    return least
  return Math.min(places.value, Math.max(least, 2 - Math.floor(Math.log10(weight))))
}
const second = computed(() => {
  if (!r.value)
    return ''
  const weight = r.value.items.reduce((sum, line) => sum + (us.value ? line.per_order_lb : line.per_order_g), 0)
  return t('answer.second', {
    weight: shown(weight, orderPlaces(weight), language.value),
    weightUnit: weightUnit.value,
    quantity: t('answer.garments', { n: shown(r.value.order.quantity, 0, language.value) }, r.value.order.quantity === 1 ? 1 : 2),
  })
})

function seeTheMath() {
  if (!props.mathId)
    return
  // The math starts folded under the answer: open it, then take the reader to it.
  reveal(props.mathId)
  document.getElementById(props.mathId)?.scrollIntoView({ behavior: motionAllowed() ? 'smooth' : 'auto', block: 'start' })
  document.getElementById(`${props.mathId}-heading`)?.focus({ preventScroll: true })
}
</script>

<template>
  <AnswerCard :label="t('answer.label')" :value="value" :unit="weightUnit" :second="second" :empty="empty">
    <template #icon>
      <IconWeight class="ic" aria-hidden="true" />
    </template>
    <template #note>
      <slot name="note" />
    </template>
    <p v-if="value" class="prod" data-testid="answer-product">{{ productLine }}</p>
    <ul v-if="value" class="bom" data-testid="bom-lines" :aria-label="t('answer.bomLines')">
      <li v-for="line in lines" :key="line.item" :data-item="line.item">
        <span class="bname">{{ line.name }}</span>
        <span class="num"><b>{{ line.weight }}</b> {{ weightUnit }}</span>
      </li>
    </ul>
    <slot />
    <template #actions>
      <button v-if="value && mathId" type="button" class="hbtn" data-testid="see-math" @click="seeTheMath">
        <IconMathFunction class="ic" aria-hidden="true" />{{ t('calc.seeTheMath') }}
      </button>
      <slot name="actions" />
    </template>
  </AnswerCard>
</template>

<style scoped>
.bom { list-style: none; margin: 10px 0 0; padding: 0; display: grid; gap: 4px; max-width: 30rem; }
.prod { margin: 2px 0 6px; font-size: 15px; color: var(--foreground); }
.bom li { display: flex; justify-content: space-between; gap: 12px; font-size: 15px; color: var(--muted-foreground); border-top: 1px solid var(--border); padding-top: 4px; }
.bom .bname { min-width: 0; overflow-wrap: anywhere; }
.bom b { color: var(--foreground); font-weight: 700; }
</style>
