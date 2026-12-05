<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, json } from '../api/client.mjs'
import { useSession } from '../stores/session'
const router = useRouter()
const session = useSession()
const account = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)
async function login() {
  busy.value = true
  error.value = ''
  try {
    session.user = await api('/auth/login', json('POST', { email: account.value, password: password.value }))
    session.loaded = true
    await router.replace('/admin')
    if (router.currentRoute.value.path === '/admin/login') error.value = '当前账号没有运营权限，请使用管理员账号登录。'
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '登录失败，请重试。'
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <main class="operations-login">
    <form class="panel auth-form" @submit.prevent="login">
      <h1>PawVerse 运营后台</h1>
      <label>管理员账号<input v-model.trim="account" required autocomplete="username"></label>
      <label>密码<input v-model="password" required type="password" autocomplete="current-password"></label>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <button :disabled="busy">{{ busy ? '正在登录…' : '登录' }}</button>
    </form>
  </main>
</template>
<style scoped>
.operations-login { min-height: 100vh; display: grid; place-items: center; padding: 20px; }
form { width: min(100%, 420px); }
</style>
