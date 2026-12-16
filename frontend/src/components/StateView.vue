<script setup lang="ts">
import { CircleAlert, Inbox, LoaderCircle } from 'lucide-vue-next'
withDefaults(defineProps<{ loading?: boolean; error?: string; empty?: boolean; text?: string }>(), {
  text: '暂时没有数据',
})
defineEmits<{ retry: [] }>()
</script>
<template>
  <div v-if="loading || error || empty" class="state-view" role="status">
    <LoaderCircle v-if="loading" class="spin" :size="26" /><CircleAlert v-else-if="error" :size="26" /><Inbox
      v-else
      :size="26"
    />
    <p>{{ loading ? '正在加载…' : error || text }}</p>
    <button v-if="error" class="btn btn-outline" @click="$emit('retry')">重试</button>
  </div>
  <slot v-else />
</template>
