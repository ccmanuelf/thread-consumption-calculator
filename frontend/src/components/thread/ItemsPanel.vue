<script setup lang="ts">
import type { SavedResult } from '@/api'
import { IconNeedleThread, IconShoppingCart } from '@tabler/icons-vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { units } from '@/composables/useUnits'
import { language } from '@/i18n'
import { figure, perGarment, perOrder } from '@/lib/units'

// Beside the answer: each thread item as a tile, with what one garment takes, what the order weighs and the whole
// cones to buy, the exact count beside them (thread spec decision 1).
const props = defineProps<{ view: SavedResult | null }>()
const { t } = useI18n()
const items = computed(() => props.view?.results.items ?? [])
const n = (v: number, d: number) => figure(v, d, language.value)
</script>

<template>
  <section class="panel" aria-labelledby="items-heading" data-testid="items-panel">
    <h2 id="items-heading" class="hic">
      <IconShoppingCart class="ic" aria-hidden="true" />{{ t('items.title') }}
    </h2>
    <p v-if="!items.length" class="muted">{{ t('items.empty') }}</p>
    <ul v-else class="tiles">
      <li v-for="line in items" :key="line.item" class="tile" :data-item="line.item">
        <p class="name">
          <IconNeedleThread class="ic" aria-hidden="true" /><span>{{ line.name }}</span>
        </p>
        <p class="meta">{{ [line.color, `${n(line.tex, 1)} tex`].filter(Boolean).join(' · ') }}</p>
        <p class="buy"><b class="num" data-testid="cones-to-buy">{{ n(line.cones_to_buy, 0) }}</b> {{ t('items.cones', line.cones_to_buy) }}</p>
        <p class="detail num">
          {{ t('items.exact', { exact: n(line.cones_exact, 3) }) }}
        </p>
        <p class="detail num">
          {{ t('items.perGarment', { length: n(perGarment(line, units).length, 4), unit: perGarment(line, units).lengthUnit }) }}
          · {{ t('items.perOrder', { length: n(perOrder(line, units).length, 2), lengthUnit: perOrder(line, units).lengthUnit, weight: n(perOrder(line, units).weight, 4), unit: perOrder(line, units).weightUnit }) }}
        </p>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.panel { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius-xl); padding: 18px 20px; }
.hic { display: flex; align-items: center; gap: 8px; font-size: 17px; font-weight: 700; margin-bottom: 10px; }
.hic :deep(svg) { color: var(--subtle-foreground); }
.muted { color: var(--muted-foreground); font-size: 14px; margin: 0; }
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); gap: 10px; margin: 0; padding: 0; list-style: none; }
.tile { border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; background: var(--answer); }
.tile p { margin: 0; }
.name { display: flex; gap: 6px; align-items: center; font-weight: 700; font-size: 15px; }
.name :deep(svg) { color: var(--subtle-foreground); flex: none; }
.meta { font-size: 13px; color: var(--subtle-foreground); margin-bottom: 6px !important; }
.buy { font-size: 15px; color: var(--muted-foreground); }
.buy b { font: 800 30px/1.05 var(--font-display); color: var(--foreground); letter-spacing: -0.02em; }
.detail { font-size: 14px; color: var(--muted-foreground); }
@container (max-width: 700px) { .panel { padding: 14px; border-radius: var(--radius); } .meta { font-size: 14px; } }
</style>
