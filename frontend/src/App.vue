<script setup lang="ts">
import {ref,watch} from 'vue'
import {useSession} from './stores/session'
const session=useSession()
const isAdmin=ref(false),showAdminEntry=ref(false)
watch(()=>session.user,async user=>{if(!user){isAdmin.value=false;showAdminEntry.value=false;return}try{const response=await fetch('/api/admin/me',{credentials:'same-origin'});isAdmin.value=response.ok;if(response.ok){showAdminEntry.value=true}else{const status=await fetch('/api/admin/bootstrap-status',{credentials:'same-origin'});const data=status.ok?await status.json():{initialized:true};showAdminEntry.value=!data.initialized}}catch{isAdmin.value=false;showAdminEntry.value=false}},{immediate:true})
</script>
<template>
<div class="shell">
 <aside class="app-sidebar">
  <RouterLink class="brand" to="/"><span class="brand-mark">✿</span><span>PawVerse<small>爪宇宙</small></span></RouterLink>
  <div class="nav-caption">YOUR LITTLE UNIVERSE</div>
  <nav>
   <RouterLink to="/dashboard"><span class="nav-icon">⌂</span>陪伴工作台</RouterLink>
   <RouterLink to="/pets"><span class="nav-icon">♡</span>我的宠物</RouterLink>
   <RouterLink to="/challenges"><span class="nav-icon">✿</span>活动挑战</RouterLink>
   <RouterLink to="/pageants"><span class="nav-icon">✧</span>线上选美</RouterLink>
   <RouterLink to="/honors"><span class="nav-icon">♕</span>荣誉墙</RouterLink>
   <RouterLink to="/marathons"><span class="nav-icon">↗</span>线上马拉松</RouterLink>
   <RouterLink to="/shop"><span class="nav-icon">▣</span>宠物商城</RouterLink>
   <RouterLink to="/profile"><span class="nav-icon">◉</span>个人中心</RouterLink>
   <RouterLink v-if="session.user && showAdminEntry" to="/admin"><span class="nav-icon">✧</span>{{isAdmin?'平台管理':'初始化管理后台'}}</RouterLink>
  </nav>
  <div class="sidebar-note"><div class="sidebar-note-icon">♡</div><strong>陪它走过一生</strong><p>从一个名字，到一个只属于它的宇宙。</p><span class="sidebar-spark">✦</span></div>
  <div class="account"><span class="account-avatar">{{(session.user?.name||'P').slice(0,1)}}</span><span>{{session.user?.name||'欢迎来到爪宇宙'}}<small>{{session.user?.email||'PETVERSE · 早期体验版'}}</small></span></div>
 </aside>
 <main class="app-main">
  <header class="app-header"><div><span class="header-kicker">PETVERSE JOURNAL</span><span class="muted"> / 一起，把日子过成回忆</span></div><RouterLink class="header-account" :to="session.user?'/profile':'/login'">{{session.user?'我的账户':'登录 / 注册'}} <span>↗</span></RouterLink></header>
  <RouterView/>
 </main>
</div>
</template>
