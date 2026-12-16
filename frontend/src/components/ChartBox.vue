<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { init, use, type ECharts, type EChartsCoreOption } from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { useSession } from '../store'
use([BarChart, LineChart, PieChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])
const props = defineProps<{ option: EChartsCoreOption; label: string }>()
const el = ref<HTMLDivElement>()
const session = useSession()
let chart: ECharts | undefined
let observer: ResizeObserver | undefined
function draw() {
  chart?.setOption(
    {
      color: ['#5662e7', '#36a6c3', '#34aa86', '#f0aa57', '#8579e7', '#ec7b91'],
      textStyle: { color: session.dark ? '#c8d0e3' : '#43536e' },
      ...props.option,
    },
    true,
  )
}
onMounted(() => {
  if (el.value) {
    chart = init(el.value, session.dark ? 'dark' : undefined)
    draw()
    observer = new ResizeObserver(() => chart?.resize())
    observer.observe(el.value)
  }
})
watch(() => [props.option, session.dark], draw, { deep: true })
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>
<template><div ref="el" class="chart-box" role="img" :aria-label="label"></div></template>
