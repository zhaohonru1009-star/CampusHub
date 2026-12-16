<script setup lang="ts">
import { UsersRound } from 'lucide-vue-next'

defineProps<{ enrolled: number; capacity: number; remaining: number }>()
</script>

<template>
  <div class="course-seats" :class="{ 'seats-full': remaining === 0 }">
    <div class="seat-labels">
      <span><UsersRound :size="15" /> 已选 {{ enrolled }} / {{ capacity }}</span>
      <strong>剩余 {{ remaining }} 席</strong>
    </div>
    <meter min="0" :max="capacity" :value="enrolled" aria-label="教学班容量使用情况"></meter>
  </div>
</template>

<style scoped>
.course-seats {
  min-width: 0;
  padding: 10px 11px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--soft);
}
.seat-labels {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  color: var(--muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.seat-labels span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.seat-labels strong {
  color: #1d6248;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 750;
}
.seats-full strong {
  color: #965c14;
}
.dark .seat-labels strong {
  color: #8bdebb;
}
.dark .seats-full strong {
  color: #f4c780;
}
meter {
  display: block;
  width: 100%;
  height: 6px;
  border: 0;
  appearance: none;
  background: var(--border);
  border-radius: 12px;
  overflow: hidden;
}
meter::-webkit-meter-inner-element {
  display: block;
}
meter::-webkit-meter-bar {
  background: var(--border);
  border: 0;
  height: 6px;
}
meter::-webkit-meter-optimum-value {
  border-radius: 12px;
  background: #5d71cf;
}
meter::-moz-meter-bar {
  border-radius: 12px;
  background: #5d71cf;
}
.seats-full meter::-webkit-meter-optimum-value {
  background: #c48d36;
}
.seats-full meter::-moz-meter-bar {
  background: #c48d36;
}
</style>
