<template>
  <div class="auth-page">
    <canvas ref="canvasRef" class="particle-bg"></canvas>
    <div class="auth-container">
      <div class="auth-card">
        <div class="auth-header">
          <el-icon size="36" color="#409eff"><Box /></el-icon>
          <h1>注册账号</h1>
          <p>加入 WMS 智测平台</p>
        </div>
        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="handleRegister">
          <el-form-item prop="display_name">
            <el-input v-model="form.display_name" :prefix-icon="UserFilled" placeholder="昵称" size="large" />
          </el-form-item>
          <el-form-item prop="username">
            <el-input v-model="form.username" :prefix-icon="User" placeholder="用户名（至少3个字符）" size="large" />
          </el-form-item>
          <el-form-item prop="password">
            <el-input v-model="form.password" :prefix-icon="Lock" type="password" placeholder="密码（至少6个字符）" size="large" show-password />
          </el-form-item>
          <el-form-item prop="confirmPassword">
            <el-input v-model="form.confirmPassword" :prefix-icon="Lock" type="password" placeholder="确认密码" size="large" show-password @keyup.enter="handleRegister" />
          </el-form-item>
          <el-button type="primary" size="large" style="width: 100%; margin-top: 8px;" :loading="loading" @click="handleRegister">注 册</el-button>
        </el-form>
        <div class="auth-footer">
          已有账号？<el-link type="primary" @click="$router.push('/login')">返回登录</el-link>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { User, Lock, UserFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../../stores/auth'

const router = useRouter()
const authStore = useAuthStore()
const formRef = ref(null)
const loading = ref(false)
const canvasRef = ref(null)
let animId = null

const form = reactive({ display_name: '', username: '', password: '', confirmPassword: '' })

const validateConfirm = (rule, value, callback) => {
  if (value !== form.password) callback(new Error('两次输入的密码不一致'))
  else callback()
}

const rules = {
  display_name: [{ required: true, message: '请输入昵称', trigger: 'blur' }],
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, message: '用户名至少 3 个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 个字符', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    { validator: validateConfirm, trigger: 'blur' },
  ],
}

const handleRegister = async () => {
  await formRef.value.validate()
  loading.value = true
  try {
    await authStore.register(form.username, form.password, form.display_name)
    ElMessage.success('注册成功，已自动登录')
    router.push('/dashboard')
  } catch (e) {
    // handled by interceptor
  } finally {
    loading.value = false
  }
}

// ===== 粒子线条动画背景 =====
const initParticles = () => {
  const canvas = canvasRef.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  let particles = []
  const PARTICLE_COUNT = 80
  const MAX_DIST = 130

  const resize = () => {
    canvas.width = window.innerWidth
    canvas.height = window.innerHeight
  }
  resize()
  window.addEventListener('resize', resize)

  for (let i = 0; i < PARTICLE_COUNT; i++) {
    particles.push({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      vx: (Math.random() - 0.5) * 0.5,
      vy: (Math.random() - 0.5) * 0.5,
      r: Math.random() * 2 + 1,
    })
  }

  const animate = () => {
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    particles.forEach(p => {
      p.x += p.vx
      p.y += p.vy
      if (p.x < 0 || p.x > canvas.width) p.vx *= -1
      if (p.y < 0 || p.y > canvas.height) p.vy *= -1
    })
    for (let i = 0; i < particles.length; i++) {
      for (let j = i + 1; j < particles.length; j++) {
        const dx = particles[i].x - particles[j].x
        const dy = particles[i].y - particles[j].y
        const dist = Math.sqrt(dx * dx + dy * dy)
        if (dist < MAX_DIST) {
          ctx.strokeStyle = `rgba(64, 158, 255, ${(1 - dist / MAX_DIST) * 0.3})`
          ctx.lineWidth = 0.8
          ctx.beginPath()
          ctx.moveTo(particles[i].x, particles[i].y)
          ctx.lineTo(particles[j].x, particles[j].y)
          ctx.stroke()
        }
      }
    }
    particles.forEach(p => {
      ctx.fillStyle = 'rgba(64, 158, 255, 0.6)'
      ctx.beginPath()
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2)
      ctx.fill()
    })
    animId = requestAnimationFrame(animate)
  }
  animate()
}

onMounted(initParticles)
onBeforeUnmount(() => { if (animId) cancelAnimationFrame(animId) })
</script>

<style scoped>
.auth-page {
  width: 100vw;
  height: 100vh;
  background: linear-gradient(135deg, #1a2332 0%, #2c3e50 50%, #1a2a3a 100%);
  position: relative;
  overflow: hidden;
}
.particle-bg {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  z-index: 1;
}
.auth-container {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
}
.auth-card {
  width: 400px;
  background: rgba(255, 255, 255, 0.95);
  border-radius: 16px;
  padding: 40px 36px;
  box-shadow: 0 8px 40px rgba(0, 0, 0, 0.3);
  backdrop-filter: blur(10px);
}
.auth-header {
  text-align: center;
  margin-bottom: 28px;
}
.auth-header h1 {
  font-size: 24px;
  font-weight: 700;
  color: #303133;
  margin-top: 12px;
}
.auth-header p {
  color: #909399;
  font-size: 13px;
  margin-top: 6px;
}
.auth-footer {
  text-align: center;
  margin-top: 20px;
  font-size: 14px;
  color: #606266;
}
.auth-card :deep(.el-input__wrapper) {
  border-radius: 8px;
}
</style>
