<script setup lang="ts">
import {onMounted,ref} from 'vue'
import {api} from '../api/client.mjs'
const items=ref<any[]>([]),loading=ref(true),error=ref(''),memorialEnabled=ref(false)
onMounted(async()=>{try{const config=await api('/site-config');memorialEnabled.value=Boolean(config?.features?.memorial);items.value=await api('/honors/wall')}catch(e:any){error.value=e.message}finally{loading.value=false}})
</script>
<template>
<section class="page-heading"><div><div class="eyebrow">PAWVERSE · HALL OF HONOR</div><h1>每一份热爱，都值得被铭记。</h1><p>这里记录已经正式公布的线上赛事荣誉。每一项都来自真实活动、真实作品与真实宠物档案。</p></div></section>
<div class="honor-wall-note">✧ 仅展示已公布的官方荣誉 · 结果发布后自动收录 · 不展示未发布奖项</div>
<p v-if="memorialEnabled" class="memorial-interest-link"><RouterLink to="/memorial-service">了解纪念服务相关信息 / 登记咨询意向</RouterLink><small>仅为自愿线索登记，不提供殡葬服务或墓位预订</small></p>
<p v-if="error" class="error">{{error}}</p><div v-if="loading" class="challenge-loading">正在读取荣誉档案…</div>
<section v-else-if="!items.length" class="empty panel"><h2>第一份荣誉，等待被创造</h2><p>参与线上选美与主题赛事，正式获奖后就会在这里留下记录。</p></section>
<section v-else class="honor-wall-grid"><article v-for="item in items" :key="item.id" class="honor-wall-card"><div class="honor-wall-image"><img v-if="item.image_url" :src="item.image_url" :alt="item.pet_name"><span v-else>✧</span></div><div class="honor-wall-body"><small>{{item.event_title}}</small><h2>{{item.label}}</h2><strong>{{item.pet_name}} · {{item.species==='cat'?'猫咪':'狗狗'}}</strong><p>{{item.work_title}}</p><time>{{new Date(item.created_at).toLocaleDateString()}}</time></div></article></section>
</template>