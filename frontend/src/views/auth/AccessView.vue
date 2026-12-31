<template>
  <div class="page-container">
    <h2>我的访问权限</h2>
    <p>请选择已获授权的页面。需要更多权限时，请联系管理员。</p>
    <el-empty v-if="!reports.length" description="暂无已授权报告" />
    <p v-for="report in reports" :key="report.id">
      <router-link :to="`/reports/${report.id}`">查看报告 {{ report.id }}</router-link>
    </p>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { useAuthStore } from '../../stores/auth'
const auth = useAuthStore()
const reports = computed(() => (auth.user?.capabilities || []).flatMap(grant => {
  const match = grant.path.match(/^\/api\/reports\/plan\/(\d+)$/)
  return grant.method === 'GET' && match ? [{ id: match[1] }] : []
}))
</script>
