<template>
  <div v-if="can('GET', '/api/env-configs')" class="env-selector-wrap">
    <span class="env-indicator" :class="{ on: !!selectedId }" :title="`${envStore.envType} 环境`"></span>
    <el-select
      v-model="selectedId"
      class="env-selector"
      placeholder="选择环境"
      :loading="loading"
      :disabled="options.length === 0"
      @change="handleChange"
    >
      <el-option v-for="e in options" :key="e.id" :label="e.name" :value="e.id">
        <div class="env-option">
          <span class="env-option-name">{{ e.name }}</span>
          <span class="env-option-url">{{ e.base_url || '未配置地址' }}</span>
        </div>
      </el-option>
    </el-select>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { envConfigApi } from '../../api/envConfig'
import { useEnvStore } from '../../stores/env'
import { useAuthStore } from '../../stores/auth'
import { useAccess } from '../../security/useAccess'

const envStore = useEnvStore()
const auth = useAuthStore()
const can = useAccess()
const options = ref([])
const selectedId = ref(envStore.envConfigId)
const loading = ref(false)

const loadOptions = async () => {
  if (!can('GET', '/api/env-configs')) {
    options.value = []
    return
  }
  const requestedScope = auth.scopeId
  loading.value = true
  try {
    const res = await envConfigApi.list({
      category: '本系统',
      env_type: envStore.envType,
      status: '启用',
    })
    if (requestedScope !== auth.scopeId) return
    options.value = res.data?.items || []
    // 当前选中项不在新列表时，自动回退到第一个可用环境
    const matched = options.value.find((o) => o.id === selectedId.value)
    if (!matched) {
      const first = options.value[0] || null
      selectedId.value = first ? first.id : null
      envStore.setTestEnv(first)
    }
  } catch {
    options.value = []
  } finally {
    loading.value = false
  }
}

const handleChange = (id) => {
  const env = options.value.find((o) => o.id === id) || null
  envStore.setTestEnv(env)
}

watch(() => envStore.envType, loadOptions)
onMounted(loadOptions)
</script>

<style scoped>
.env-selector-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}

.env-indicator {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #c0c4cc;
  flex-shrink: 0;
  transition: background 0.25s ease, box-shadow 0.25s ease;
}

.env-indicator.on {
  background: #67c23a;
  box-shadow: 0 0 0 3px rgba(103, 194, 58, 0.18);
}

.env-selector {
  width: 200px;
}

.env-selector :deep(.el-select__wrapper) {
  border-radius: 8px;
  transition: box-shadow 0.25s ease;
}

.env-selector :deep(.el-select__wrapper:hover) {
  box-shadow: 0 0 0 1px var(--primary-color) inset;
}

.env-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.env-option-name {
  color: var(--text-primary);
}

.env-option-url {
  color: var(--text-secondary);
  font-size: 12px;
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
