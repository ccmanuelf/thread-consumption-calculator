import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, isReactive, nextTick, ref } from 'vue'
import ChartCanvas from '@/components/shared/ChartCanvas.vue'

// jsdom has no canvas, so ECharts is replaced here and only here. The component, its watch, its event handlers and
// Vue's reactivity are real. What ECharts really draws is checked in the browser tests.
interface Drawn {
  xAxis: { data: string[] }
  series: { data: ({ value: number } | number)[] }[]
}

type Handler = (event: { offsetX: number, offsetY: number }) => void

interface FakeChart {
  option: Drawn
  setOption: ReturnType<typeof vi.fn>
  dispose: ReturnType<typeof vi.fn>
  handlers: Record<string, Handler>
  // The plot spans x 100 to 400 and y 0 to 200; each of three columns is 100 wide.
  containPixel: (finder: unknown, point: number[]) => boolean
  convertFromPixel: (finder: unknown, point: number[]) => number[]
}

const charts = vi.hoisted(() => [] as FakeChart[])

vi.mock('echarts/core', () => ({
  use: () => {},
  init: () => {
    const chart: FakeChart = {
      option: undefined as never,
      setOption: vi.fn((option: Drawn) => {
        chart.option = option
      }),
      dispose: vi.fn(),
      handlers: {},
      containPixel: (_finder, [x, y]) => x! >= 100 && x! <= 400 && y! >= 0 && y! <= 200,
      convertFromPixel: (_finder, [x, y]) => [(x! - 150) / 100, 200 - y!],
    }
    Object.assign(chart, {
      getZr: () => ({
        on: (name: string, handler: Handler) => {
          chart.handlers[name] = handler
        },
        setCursorStyle: () => {},
      }),
      resize: () => {},
    })
    charts.push(chart)
    return chart
  },
}))
vi.mock('echarts/charts', () => ({ BarChart: {} }))
vi.mock('echarts/components', () => ({ GridComponent: {}, LegendComponent: {}, TooltipComponent: {} }))
vi.mock('echarts/renderers', () => ({ CanvasRenderer: {} }))

const resizeObservers = vi.hoisted(() => [] as { disconnect: ReturnType<typeof vi.fn> }[])
vi.stubGlobal('ResizeObserver', class {
  observe = () => {}
  disconnect = vi.fn()
  constructor() {
    resizeObservers.push(this)
  }
})

afterEach(() => {
  vi.restoreAllMocks()
})

function mountWithSeries() {
  const series = ref([{ label: 'Assigned', data: [1, 2, 3], role: 'main' as const }])
  const labels = ref(['a', 'b', 'c'])
  const picks: number[] = []
  const app = createApp({
    render: () => h(ChartCanvas, {
      labels: labels.value,
      series: series.value,
      ariaLabel: 'chart',
      onPick: (index: number) => picks.push(index),
    }),
  })
  app.mount(document.createElement('div'))
  return { app, series, picks, chart: charts[charts.length - 1]! }
}

describe('ChartCanvas', () => {
  it('redraws when a series is changed in place', async () => {
    const { series, chart } = mountWithSeries()
    const before = chart.setOption.mock.calls.length
    series.value[0]!.data[1] = 99
    await nextTick()
    expect(chart.option.series[0]!.data[1]).toMatchObject({ value: 99 })
    expect(chart.setOption.mock.calls.length).toBeGreaterThan(before)
  })

  it('gives ECharts a copy of the labels, because it keeps the arrays it receives', () => {
    const { chart } = mountWithSeries()
    expect(isReactive(chart.option.xAxis.data)).toBe(false)
  })

  it('picks the column under a click anywhere inside the plot, and nothing outside it', () => {
    const { chart, picks } = mountWithSeries()
    chart.handlers.click!({ offsetX: 260, offsetY: 20 }) // column 1, near the top of the plot
    chart.handlers.click!({ offsetX: 50, offsetY: 100 }) // left of the plot, where the axis labels are
    chart.handlers.click!({ offsetX: 260, offsetY: 230 }) // under the plot
    expect(picks).toEqual([1])
  })

  it('picks nothing past the last column', () => {
    const { chart, picks } = mountWithSeries()
    chart.handlers.click!({ offsetX: 400, offsetY: 100 }) // the plot's right edge, which rounds to a fourth column
    expect(picks).toEqual([])
  })

  it('lets go of the chart and both observers when it is removed', () => {
    const disconnect = vi.spyOn(MutationObserver.prototype, 'disconnect')
    const { app, chart } = mountWithSeries()
    const resize = resizeObservers[resizeObservers.length - 1]!
    app.unmount()
    expect(chart.dispose).toHaveBeenCalled()
    expect(resize.disconnect).toHaveBeenCalled()
    expect(disconnect).toHaveBeenCalled()
  })
})
