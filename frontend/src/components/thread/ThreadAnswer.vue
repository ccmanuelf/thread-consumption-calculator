<script setup lang="ts">
import type { SavedResult } from '@/api'
import { IconMathFunction, IconRuler2 } from '@tabler/icons-vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import AnswerCard from '@/components/calc/AnswerCard.vue'
import { motionAllowed } from '@/composables/useMotion'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'
import { reveal } from '@/lib/folds'
import { shown } from '@/lib/units'

// The answer card (rule 11): the thread one garment takes, all items together, leads; the second line is the order's
// weight and the cones to buy, the BOM and buying figures (thread spec decision 1).
const props = defineProps<{ view: SavedResult | null, empty: string, mathId?: string }>()
const { t } = useI18n()

const r = computed(() => props.view?.results ?? null)
const us = computed(() => units.value === 'us')
const value = computed(() => {
  if (!r.value)
    return null
  const total = r.value.items.reduce((sum, line) => sum + (us.value ? line.per_garment_yd : line.per_garment_m), 0)
  return shown(total, 2, language.value)
})
const second = computed(() => {
  if (!r.value)
    return ''
  const weight = r.value.items.reduce((sum, line) => sum + (us.value ? line.per_order_lb : line.per_order_g), 0)
  const cones = r.value.items.reduce((sum, line) => sum + line.cones_to_buy, 0)
  return t('answer.second', {
    weight: shown(weight, 4, language.value),
    weightUnit: us.value ? 'lb' : 'g',
    quantity: t('answer.garments', { n: shown(r.value.order.quantity, 0, language.value) }, r.value.order.quantity === 1 ? 1 : 2),
    cones: shown(cones, 0, language.value),
  }, cones)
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
  <AnswerCard :label="t('answer.label')" :value="value" :unit="us ? 'yd' : 'm'" :second="second" :empty="empty">
    <template #icon>
      <IconRuler2 class="ic" aria-hidden="true" />
    </template>
    <template #note>
      <slot name="note" />
    </template>
    <slot />
    <template #actions>
      <button v-if="value && mathId" type="button" class="hbtn" data-testid="see-math" @click="seeTheMath">
        <IconMathFunction class="ic" aria-hidden="true" />{{ t('calc.seeTheMath') }}
      </button>
      <slot name="actions" />
    </template>
  </AnswerCard>
</template>
