<script setup lang="ts">
import {useSession} from '../stores/session'
import {useRouter} from 'vue-router'
import {ref,onMounted} from 'vue'
import {api,json} from '../api/client.mjs'
const session=useSession(),router=useRouter()
const messages=ref<any[]>([]),achievements=ref<any[]>([]),error=ref(''),notice=ref('')
const currentPassword=ref(''),newPassword=ref(''),busy=ref(false)
onMounted(async()=>{
 try{[messages.value,achievements.value]=await Promise.all([api('/notifications'),api('/achievements')])}
 catch(e:any){error.value=e.message}
})
async function logout(){try{await session.logout();router.push('/login')}catch(e:any){error.value=e.message}}
async function changePassword(){
 busy.value=true;error.value='';notice.value=''
 try{
  const r=await api('/auth/password/change',json('POST',{current_password:currentPassword.value,new_password:newPassword.value}))
  notice.value=r.message;currentPassword.value='';newPassword.value=''
 }catch(e:any){error.value=e.message}finally{busy.value=false}
}
</script>
<template>
<section class="page-heading"><div><div class="eyebrow">YOUR SPACE</div><h1>个人中心</h1><p>陪伴的每一步，都值得被记录。</p></div></section>
<section class="panel editor">
 <h2>{{session.user?.name}}</h2><p>{{session.user?.email}}</p>
 <p>账户 ID：{{session.user?.id}}</p>
 <button class="secondary" @click="logout">退出登录</button>
 <p class="error" v-if="error">{{error}}</p>
</section>
<section class="panel editor">
 <h2>修改密码</h2>
 <form @submit.prevent="changePassword">
  <label>当前密码<input v-model="currentPassword" type="password" required autocomplete="current-password"></label>
  <label>新密码<input v-model="newPassword" type="password" required minlength="8" maxlength="128" autocomplete="new-password"></label>
  <button :disabled="busy">{{busy?'正在保存…':'更新密码'}}</button>
 </form>
 <p v-if="notice" class="success" role="status">{{notice}}</p>
</section>
<section class="panel editor">
 <div class="eyebrow">PAWVERSE HONORS</div><h2>我的荣誉</h2>
 <p v-if="!achievements.length">还没有获得活动荣誉。参加一次宠物挑战，让第一枚荣誉成为新的回忆吧。</p>
 <div v-else class="achievement-list">
  <article v-for="a in achievements" :key="a.id" class="achievement-card">
   <div class="achievement-medal">✧</div>
   <div><strong>{{a.award_label}}</strong><p>{{a.pet_name}} · {{a.challenge_title}}</p><small>{{new Date(a.created_at).toLocaleDateString()}}</small></div>
   <RouterLink :to="'/challenges/'+a.challenge_id">查看活动 ↗</RouterLink>
  </article>
 </div>
</section>
<section class="panel editor">
 <div class="eyebrow">NOTIFICATIONS</div><h2>消息通知</h2>
 <p v-if="!messages.length">暂时没有新消息。</p>
 <article v-for="m in messages" :key="m.id" class="notification-item">
  <p>{{m.message}}</p><small>{{new Date(m.created_at).toLocaleString()}}</small>
 </article>
</section>
</template>
