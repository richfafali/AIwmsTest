import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useEnvStore = defineStore('env', () => {
  // 全局环境类型：STG / UAT
  const envType = ref(localStorage.getItem('wms_env_type') || 'STG')

  // 测试管理模块所选的「本系统」环境配置（对应 env_configs.id）
  const envConfigId = ref(Number(localStorage.getItem('test_env_config_id')) || null)
  const envName = ref(localStorage.getItem('test_env_name') || '')

  const setEnvType = (val) => {
    envType.value = val
    localStorage.setItem('wms_env_type', val)
  }

  // 设置当前测试环境（传入环境配置对象或 null）
  const setTestEnv = (config) => {
    if (config && config.id) {
      envConfigId.value = config.id
      envName.value = config.name || ''
      localStorage.setItem('test_env_config_id', String(config.id))
      localStorage.setItem('test_env_name', envName.value)
    } else {
      envConfigId.value = null
      envName.value = ''
      localStorage.removeItem('test_env_config_id')
      localStorage.removeItem('test_env_name')
    }
  }

  return { envType, envConfigId, envName, setEnvType, setTestEnv }
})
