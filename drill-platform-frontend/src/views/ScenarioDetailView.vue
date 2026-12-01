<template>
  <div v-loading="loading" class="redirect-wrap">
    <p>正在进入场景工作台...</p>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import http from '@/api/http'

const route = useRoute()
const router = useRouter()
const loading = ref(true)

onMounted(async () => {
  try {
    const { data } = await http.get(`/range/scenarios/${route.params.id}`)
    router.replace(`/scenarios/category/${data.category || 'vulfocus'}`)
  } catch {
    router.replace('/scenarios')
  }
})
</script>

<style scoped>
.redirect-wrap {
  padding: 60px;
  text-align: center;
  color: #94a3b8;
}
</style>
