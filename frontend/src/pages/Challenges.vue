<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref} from 'vue'
import {api} from '../api/client.mjs'
const items=ref<any[]>([]),loading=ref(true),error=ref('')
let refreshTimer:any=null
async function load(){loading.value=true;error.value='';try{items.value=await api('/challenges')}catch(e:any){error.value=e.message}finally{loading.value=false}}
onMounted(()=>{load();refreshTimer=setInterval(load,10000)})
onBeforeUnmount(()=>{if(refreshTimer)clearInterval(refreshTimer)})
function statusLabel(s:string){return ({draft:'草稿',signup_open:'报名中',ongoing:'进行中',voting:'投票中',ended:'已结束',published:'已发布',closed:'已结束',results_published:'结果已发布'} as any)[s]||s}
function time(v:string){return new Date(v).toLocaleString()}
</script>
<template>
<section class="page-heading"><div><div class="eyebrow">PAWVERSE COMMUNITY</div><h1>一起玩，留下作品。</h1><p>每一次穿搭、每一张照片，都可能成为值得纪念的高光时刻。</p></div></section>
<div class="challenge-intro"><div><span>✿ COMMUNITY EVENTS</span><h2>把热爱，分享给更多人。</h2><p>参加主题挑战，展示你和它的创意作品。好友无需登录即可浏览作品与实时榜单。</p></div><div class="challenge-intro-mark">♡</div></div>
<p v-if="error" class="error">{{error}}</p><div v-if="loading" class="challenge-loading">正在加载活动…</div>
<section v-else-if="!items.length" class="empty panel"><div class="empty-symbol">✿</div><h2>新的挑战正在筹备中</h2><p>活动上线后，你可以在这里报名、展示作品和为喜欢的宠物投票。</p></section>
<section v-else class="challenge-grid"><RouterLink v-for="item in items" :key="item.id" :to="'/challenges/'+item.id" class="challenge-card"><div class="challenge-card-art"><span>PAWVERSE EVENT</span><b>✿</b><small>{{statusLabel(item.lifecycle_status||item.status)}}</small></div><div class="challenge-card-body"><div class="challenge-meta"><span>主题活动</span><span>{{time(item.starts_at)}}</span></div><h2>{{item.title}}</h2><p>{{item.description}}</p><div class="challenge-card-foot"><span>♡ {{item.entry_count}} 份作品</span><span>✧ {{item.vote_count}} 票</span><b>进入活动 ↗</b></div></div></RouterLink></section>
</template>
