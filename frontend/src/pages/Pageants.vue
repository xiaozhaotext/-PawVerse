<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref} from 'vue'
import {api} from '../api/client.mjs'
const items=ref<any[]>([]),loading=ref(true),error=ref('')
let timer:any
async function load(){try{items.value=await api('/pageants')}catch(e:any){error.value=e.message}finally{loading.value=false}}
onMounted(()=>{load();timer=setInterval(load,10000)})
onBeforeUnmount(()=>clearInterval(timer))
function status(s:string){return ({draft:'筹备中',signup_open:'报名中',ongoing:'作品展示',voting:'人气投票',ended:'评审收官',results_published:'荣誉已公布'} as any)[s]||s}
function time(v:string){return new Date(v).toLocaleString()}
</script>
<template>
<section class="page-heading"><div><div class="eyebrow">PAWVERSE · ONLINE PAGEANT</div><h1>每一种可爱，都值得被看见。</h1><p>上传真实宠物作品，参与线上展示与投票，让每份陪伴都留下可追溯的荣誉。</p></div></section>
<div class="pageant-principles"><strong>线上宠物选美</strong><span>真实作品 · 公开投票 · 禁止自投 · 荣誉归档到宠物档案</span></div>
<p v-if="error" class="error">{{error}}</p><div v-if="loading" class="challenge-loading">正在加载选美活动…</div>
<section v-else-if="!items.length" class="empty panel"><div class="empty-symbol">✧</div><h2>下一场线上选美正在筹备</h2><p>活动发布后会在这里展示真实报名作品和投票数据。</p></section>
<section v-else class="pageant-grid"><RouterLink v-for="item in items" :key="item.id" :to="'/pageants/'+item.id" class="pageant-card"><div class="pageant-card-art"><span>PAWVERSE BEAUTY</span><b>✧</b><small>{{status(item.lifecycle_status)}}</small></div><div class="pageant-card-body"><div class="challenge-meta"><span>线上选美</span><span>{{time(item.starts_at)}}</span></div><h2>{{item.title}}</h2><p>{{item.description}}</p><div class="challenge-card-foot"><span>{{item.entry_count}} 份参赛作品</span><span>{{item.vote_count}} 票</span><b>进入选美 ↗</b></div></div></RouterLink></section>
</template>
