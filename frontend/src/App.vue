<script setup lang="ts">
import {useSession} from './stores/session'
const session=useSession()
</script>
<template><div class="shell"><aside><RouterLink class="brand" to="/">◈ <span>PawVerse<small>爪宇宙</small></span></RouterLink><div class="nav-caption">每一天，都值得被记住</div><nav><RouterLink to="/dashboard"><span>⌂</span> 陪伴工作台</RouterLink><RouterLink to="/pets"><span>♡</span> 我的宠物</RouterLink><RouterLink to="/profile"><span>◎</span> 个人中心</RouterLink></nav><div class="sidebar-note"><span class="dot"></span> 陪它走过一生<p>从一个名字，<br>到一个只属于它的宇宙。</p></div><div class="account">{{session.user?.name || '欢迎来到爪宇宙'}}<small>PETVERSE · 早期体验版</small></div></aside><main><header><span>宠物乐园 <span class="muted">/ 一起，把日子过成回忆</span></span><RouterLink :to="session.user?'/profile':'/login'">{{session.user?'我的账户':'登录 / 注册'}} ↗</RouterLink></header><RouterView/></main></div></template>
