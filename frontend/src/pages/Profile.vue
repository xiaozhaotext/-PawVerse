<script setup lang="ts">
import {useSession} from '../stores/session';import {useRouter} from 'vue-router';import {ref,onMounted} from 'vue';import {api} from '../api/client.mjs'
const session=useSession(),router=useRouter(),messages=ref<any[]>([]),error=ref('')
onMounted(async()=>{try{messages.value=await api('/notifications')}catch(e:any){error.value=e.message}})
async function logout(){try{await session.logout();router.push('/login')}catch(e:any){error.value=e.message}}
</script>
<template><section class="page-heading"><div><div class="eyebrow">YOUR SPACE</div><h1>个人中心</h1></div></section><section class="panel editor"><h2>{{session.user?.name}}</h2><p>{{session.user?.email}}</p><p>账户 ID：{{session.user?.id}}</p><button class="secondary" @click="logout">退出登录</button><p class="error" v-if="error">{{error}}</p></section><section class="panel editor"><h2>消息通知</h2><p v-if="!messages.length">暂时没有新消息。</p><p v-for="m in messages" :key="m.id">{{m.message}}</p></section></template>
