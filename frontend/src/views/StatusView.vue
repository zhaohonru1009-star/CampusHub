<script setup lang="ts">
import { useRoute } from 'vue-router'
import { ArrowLeft } from 'lucide-vue-next'
import Brand from '../components/Brand.vue'
const route = useRoute()
</script>
<template>
  <main class="status-page">
    <Brand /><strong>{{ route.meta.code }}</strong>
    <h1>{{ route.meta.title }}</h1>
    <p>{{ route.meta.code === 403 ? '当前账号没有访问此页面的权限。' : '请检查访问地址，或返回工作台。' }}</p>
    <RouterLink to="/home" class="btn btn-primary"><ArrowLeft :size="17" /> 返回工作台</RouterLink>
  </main>
</template>
