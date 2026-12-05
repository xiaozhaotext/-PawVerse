<script setup lang="ts">
import {ref,computed} from 'vue';import {useRoute,useRouter} from 'vue-router';import {api,json} from '../api/client.mjs';import {useSession} from '../stores/session'
const route=useRoute(),router=useRouter(),session=useSession(),email=ref(''),password=ref(''),name=ref(''),error=ref(''),notice=ref(''),busy=ref(false)
const register=computed(()=>route.path==='/register')
const recovery=ref(false),recoveryRequested=ref(false),resetToken=ref(''),newPassword=ref('')
async function submit(){busy.value=true;error.value='';notice.value='';try{session.user=await api('/auth/'+(register.value?'register':'login'),json('POST',{email:email.value,password:password.value,name:name.value||'宠物家长'}));await router.push('/dashboard')}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function requestReset(){busy.value=true;error.value='';notice.value='';try{const r=await api('/auth/password/forgot',json('POST',{email:email.value}));recoveryRequested.value=true;notice.value=r.message+' 请在本机打开 '+r.recovery_file+'。'}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function confirmReset(){busy.value=true;error.value='';notice.value='';try{const r=await api('/auth/password/reset',json('POST',{token:resetToken.value,new_password:newPassword.value}));notice.value=r.message;recovery.value=false;recoveryRequested.value=false;resetToken.value='';newPassword.value=''}catch(e:any){error.value=e.message}finally{busy.value=false}}
</script>
<template><section class="auth-layout"><div><div class="eyebrow">WELCOME HOME</div><h1>故事，从这里<br>温柔地开始。</h1><p>陪伴不只是今天，<br>还有许多个一起长大的明天。</p></div><form class="panel auth-form" @submit.prevent="recovery?(recoveryRequested?confirmReset():requestReset()):submit()">
<h2>{{recovery?'找回账号密码':register?'创建你的账号':'欢迎回家'}}</h2>
<template v-if="!recovery">
<label v-if="register">你的称呼<input v-model="name" required maxlength="80" autocomplete="nickname"></label>
<label>{{register?'邮箱':'邮箱或管理员账号'}}<input v-model="email" :type="register?'email':'text'" required :autocomplete="register?'email':'username'"></label>
<label>密码<input v-model="password" type="password" required :minlength="register?8:5" maxlength="128" :autocomplete="register?'new-password':'current-password'"><small v-if="register">至少 8 位字符</small></label>
</template>
<template v-else>
<label>注册邮箱<input v-model="email" type="email" required autocomplete="email"></label>
<p v-if="!recoveryRequested" class="muted">本地 Windows 版本会在本机生成一次性重置凭证，不会假装发送邮件。</p>
<template v-else>
<p class="muted">请打开本机文件 %LOCALAPPDATA%\\PawVerse\\storage\\password-reset.txt，复制凭证。凭证 30 分钟有效且只能使用一次。</p>
<label>一次性重置凭证<input v-model="resetToken" required autocomplete="off"></label>
<label>新密码<input v-model="newPassword" type="password" required minlength="8" maxlength="128" autocomplete="new-password"></label>
</template>
</template>
<p v-if="error" class="error" role="alert">{{error}}</p><p v-if="notice" class="success" role="status">{{notice}}</p>
<button :disabled="busy">{{busy?'正在处理…':recovery?(recoveryRequested?'重置密码':'生成本机重置凭证'):register?'注册并进入':'登录'}}</button>
<button v-if="!register&&!recovery" type="button" class="secondary" @click="recovery=true;error='';notice=''">忘记密码？</button>
<button v-if="recovery" type="button" class="secondary" @click="recovery=false;recoveryRequested=false;error='';notice=''">返回登录</button>
<RouterLink v-if="!recovery" :to="register?'/login':'/register'">{{register?'已有账号？去登录':'还没有账号？创建账号'}} →</RouterLink>
</form></section></template>