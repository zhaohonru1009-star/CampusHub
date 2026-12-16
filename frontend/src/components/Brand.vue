<script setup lang="ts">
import { GraduationCap } from 'lucide-vue-next'
defineProps<{ compact?: boolean }>()
</script>
<template>
  <div class="brand">
    <span class="brand-icon"><GraduationCap :size="22" :stroke-width="1.9" /></span>
    <div v-if="!compact" class="brand-copy"><strong>CampusHub</strong><span>高校教务平台</span></div>
  </div>
</template>
