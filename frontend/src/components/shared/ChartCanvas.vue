<script setup lang="ts">
import type { BarSeriesOption } from 'echarts/charts'
import type { GridComponentOption, LegendComponentOption, TooltipComponentOption } from 'echarts/components'
import type { ComposeOption, ECharts } from 'echarts/core'
import { BarChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { init, use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

// ECharts is the chart library for every interactive chart (design-system rules.md, rule 7). Only the parts this
// chart uses are registered, so the build carries no other chart type.
use([BarChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])

type Option = ComposeOption<BarSeriesOption | GridComponentOption | LegendComponentOption | TooltipComponentOption>

interface Series {
  label: string
  data: number[]
  role: 'main' | 'comparison'
}

const props = withDefaults(defineProps<{
  labels: string[]
  series: Series[]
  ariaLabel: string
  selectedIndex?: number | null
  badIndexes?: number[]
  axisLabel?: string
}>(), {
  selectedIndex: null,
  badIndexes: () => [],
  axisLabel: '',
})

const emit = defineEmits<{ pick: [index: number] }>()

const container = ref<HTMLDivElement>()
let chart: ECharts | undefined
let themeObserver: MutationObserver | undefined
let resizeObserver: ResizeObserver | undefined

// ECharts draws on a canvas, so colors are read from the tokens each time it draws.
function token(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

function buildOption(): Option {
  const family = getComputedStyle(document.body).fontFamily
  const text = { color: token('--subtle-foreground'), fontFamily: family, fontSize: 12 }
  const withLegend = props.series.length > 1

  // Rule 7: neutral by default, destructive for a bad status, cobalt for the selected bar.
  function mainColor(index: number) {
    if (index === props.selectedIndex)
      return token('--primary')
    if (props.badIndexes.includes(index))
      return token('--destructive')
    return token('--chart-1')
  }

  return {
    animation: false,
    textStyle: { fontFamily: family },
    // The axis labels and the axis name stay inside the canvas.
    grid: {
      left: 8,
      right: 8,
      top: withLegend ? 40 : 12,
      bottom: 4,
      outerBoundsMode: 'same',
      outerBoundsContain: 'all',
    },
    legend: {
      show: withLegend,
      top: 0,
      left: 0,
      icon: 'rect',
      itemWidth: 12,
      itemHeight: 12,
      // A click on a legend entry would hide its series, which would break the link with the grid (rule 7).
      selectedMode: false,
      textStyle: { color: token('--muted-foreground'), fontFamily: family, fontSize: 12 },
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'none' },
      // Drawn on the canvas with the rest of the chart, so it takes its colors from the same tokens.
      renderMode: 'richText',
      backgroundColor: token('--foreground'),
      // In this mode ECharts always draws a 1px border, in its own gray unless given one, and a shadow by default;
      // neither has a token, so the border takes the panel's color and the shadow is off.
      borderColor: token('--foreground'),
      borderRadius: 6,
      shadowBlur: 0,
      shadowOffsetX: 0,
      shadowOffsetY: 0,
      shadowColor: 'transparent',
      padding: [6, 8],
      // One weight for names and values: ECharts draws values at 900, and Source Sans 3 is loaded at 400 to 700 only.
      textStyle: { color: token('--card'), fontFamily: family, fontSize: 12, fontWeight: 400 },
    },
    xAxis: {
      type: 'category',
      // A copy: the app's labels can be reactive, and ECharts keeps what it is given. The series build new arrays.
      data: [...props.labels],
      axisLine: { lineStyle: { color: token('--border') } },
      axisTick: { show: false },
      // Every bar keeps its name while the names fit. ECharts' own spacing drops names that would still fit at
      // phone width; only names that really overlap are hidden.
      axisLabel: { ...text, interval: 0, hideOverlap: true },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      name: props.axisLabel,
      nameLocation: 'middle',
      nameRotate: 90,
      nameGap: 40,
      nameTextStyle: text,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: text,
      splitLine: { lineStyle: { color: token('--chart-grid') } },
    },
    series: props.series.map((series) => {
      const main = series.role === 'main'
      return {
        type: 'bar',
        name: series.label,
        data: series.data.map((value, index) => (main ? { value, itemStyle: { color: mainColor(index) } } : value)),
        itemStyle: {
          // The series color is the one the legend shows, so the legend stays neutral whatever bar is selected.
          color: token(main ? '--chart-1' : '--chart-2'),
          // --chart-2 alone is too faint against a card, so comparison bars carry an outline. ECharts places bars at
          // fractional pixels and centers the stroke on the edge, so a 1px outline is blended across two pixels and
          // falls under 3:1; at 2px, at least one whole pixel is drawn in full.
          borderColor: token('--muted-foreground'),
          borderWidth: main ? 0 : 2,
          borderRadius: [4, 4, 0, 0],
        },
        // Left on, hover would lighten the bar, a color no token defines.
        emphasis: { disabled: true },
        barCategoryGap: '30%',
        barGap: '11%',
      }
    }),
  }
}

// The column under a point inside the plot, or null outside it. A click anywhere in a column selects its row, not
// only a click on the bar itself.
function columnAt(x: number, y: number): number | null {
  if (!chart || !chart.containPixel({ gridIndex: 0 }, [x, y]))
    return null
  const [column] = chart.convertFromPixel({ gridIndex: 0 }, [x, y]) as number[]
  const index = Math.round(column ?? Number.NaN)
  return Number.isInteger(index) && index >= 0 && index < props.labels.length ? index : null
}

function draw() {
  if (!container.value)
    return
  if (!chart) {
    chart = init(container.value, undefined, { renderer: 'canvas' })
    const zr = chart.getZr()
    zr.on('click', (event) => {
      const index = columnAt(event.offsetX, event.offsetY)
      if (index !== null)
        emit('pick', index)
    })
    // The pointer marks where a click selects a row: the whole plot.
    zr.on('mousemove', (event) => {
      zr.setCursorStyle(columnAt(event.offsetX, event.offsetY) === null ? 'default' : 'pointer')
    })
  }
  chart.setOption(buildOption(), { notMerge: true })
}

onMounted(() => {
  draw()
  // The fonts load after the first paint, and the canvas keeps whatever font it drew with.
  document.fonts?.ready.then(draw)
  themeObserver = new MutationObserver(draw)
  themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
  // The card changes width with the window, and the canvas is drawn at a fixed size until told otherwise.
  if (typeof ResizeObserver !== 'undefined' && container.value) {
    resizeObserver = new ResizeObserver(() => chart?.resize())
    resizeObserver.observe(container.value)
  }
})

onBeforeUnmount(() => {
  themeObserver?.disconnect()
  resizeObserver?.disconnect()
  chart?.dispose()
})

// Deep, so a series changed in place redraws too, not only a new array.
watch(() => [props.labels, props.series, props.selectedIndex, props.badIndexes, props.axisLabel], draw, { deep: true })
</script>

<template>
  <div ref="container" class="h-72 w-full" role="img" :aria-label="ariaLabel" />
</template>
