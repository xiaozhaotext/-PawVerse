<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import {api,json} from '../api/client.mjs'
const items=ref<any[]>([]),pets=ref<any[]>([]),selected=ref(''),petId=ref(''),distanceKm=ref('1'),checkinDate=ref(new Date().toISOString().slice(0,10)),note=ref(''),leaderboard=ref<any[]>([]),certificate=ref<any>(null),error=ref(''),success=ref(''),loading=ref(false),loggedIn=ref(false)
const active=computed(()=>items.value.find(x=>x.id===selected.value)||null)
async function load(){
 loading.value=true;error.value=''
 try{items.value=await api('/marathons');if(!selected.value&&items.value.length)selected.value=items.value[0].id
  try{pets.value=await api('/pets');loggedIn.value=true;if(!petId.value&&pets.value.length)petId.value=pets.value[0].id}catch{pets.value=[];loggedIn.value=false}
  if(selected.value){leaderboard.value=await api('/marathons/'+selected.value+'/leaderboard')}
 }catch(e:any){error.value=e.message}finally{loading.value=false}
}
async function join(){
 if(!active.value)return
 try{await api('/marathons/'+active.value.id+'/join',json('POST',{pet_id:petId.value}));success.value='报名成功，等候活动开始';await load()}catch(e:any){error.value=e.message}
}
async function checkin(){
 if(!active.value)return
 try{const result=await api('/marathons/'+active.value.id+'/checkins',json('POST',{checkin_date:checkinDate.value,distance_m:Math.round(Number(distanceKm.value)*1000),note:note.value}));success.value='今日里程已记录';active.value.my_progress=result.progress;note.value='';await load()}catch(e:any){error.value=e.message}
}
async function getCertificate(){
 if(!active.value)return
 try{certificate.value=await api('/marathons/'+active.value.id+'/certificate')}catch(e:any){error.value=e.message}
}
function choose(id:string){selected.value=id;certificate.value=null;api('/marathons/'+id+'/leaderboard').then(x=>leaderboard.value=x).catch(()=>leaderboard.value=[])}
function status(s:string){return ({draft:'筹备中',signup_open:'报名中',ongoing:'进行中',ended:'已结束',results_published:'结果已公布'} as any)[s]||s}
onMounted(load)
</script>
<template>
<section class="page-heading"><div><div class="eyebrow">PAWVERSE · ONLINE MARATHON</div><h1>和它一起，跑出每一步的意义。</h1><p>线上参与、每日记录、累计里程。把陪伴变成看得见的成长。</p></div></section>
<div v-if="error" class="error">{{error}}</div><div v-if="success" class="success" role="status">{{success}}</div>
<div v-if="loading" class="challenge-loading">正在加载线上马拉松…</div>
<section v-else-if="!items.length" class="empty panel"><div class="empty-symbol">♡</div><h2>下一场线上马拉松正在筹备</h2><p>活动开放后，你可以选择宠物报名、每日打卡并领取完赛证书。</p></section>
<section v-else class="marathon-layout">
 <aside class="marathon-list"><button v-for="item in items" :key="item.id" :class="{active:selected===item.id}" @click="choose(item.id)"><span class="marathon-list-icon">✦</span><span><strong>{{item.title}}</strong><small>{{status(item.event_status)}} · 目标 {{item.target_km}} km</small></span></button></aside>
 <main v-if="active" class="marathon-main">
  <section class="marathon-hero"><span class="eyebrow">MOVE TOGETHER · ONLINE ONLY</span><h2>{{active.title}}</h2><p>{{active.description}}</p><div class="marathon-hero-meta"><span><b>{{active.target_km}} km</b> 完赛目标</span><span><b>{{active.participant_count}}</b> 位参与者</span><span><b>{{status(active.event_status)}}</b> 活动状态</span></div></section>
  <section v-if="active.my_progress" class="panel marathon-progress"><div class="marathon-section-head"><div><h3>我们的里程</h3><p>每个自然日可提交一次手动打卡</p></div><strong>{{(active.my_progress.total_m/1000).toFixed(2)}} / {{active.target_km}} km</strong></div><div class="marathon-track"><span :style="{width:active.my_progress.progress_percent+'%'}"></span></div><div class="marathon-progress-foot"><span>完成 {{active.my_progress.progress_percent}}%</span><span>{{active.my_progress.status==='completed'?'已完赛':'继续加油'}}</span></div>
   <div v-if="active.event_status==='ongoing'&&active.my_progress.status!=='completed'" class="marathon-checkin"><h4>记录今天的里程</h4><label>打卡日期<input v-model="checkinDate" type="date"></label><label>今日距离（公里）<input v-model="distanceKm" type="number" min="0.001" max="100" step="0.001"></label><label>给这次陪伴留句话<input v-model="note" maxlength="300" placeholder="例如：今天一起完成了公园环线"></label><button class="button" :disabled="!distanceKm||Number(distanceKm)<=0||Number(distanceKm)>100" @click="checkin">提交今日打卡</button></div>
   <div v-if="active.my_progress.checkins?.length" class="marathon-checkins"><h4>打卡记录</h4><div v-for="item in active.my_progress.checkins" :key="item.id"><span>{{item.checkin_date}}</span><strong>{{(item.distance_m/1000).toFixed(2)}} km</strong><small>{{item.note||'今日陪伴已记录'}}</small></div></div>
   <div v-if="active.my_progress.certificate_code" class="marathon-certificate"><span>✧</span><div><strong>恭喜完赛！</strong><small>证书编号 {{active.my_progress.certificate_code}}</small></div><button class="button secondary" @click="getCertificate">查看完赛证书</button></div>
   <pre v-if="certificate" class="certificate-view">PAWVERSE · 完赛纪念证书\n\n{{certificate.pet_name}} 与家长\n完成 {{certificate.marathon_title}}\n累计里程 {{certificate.completed_km}} km\n证书编号 {{certificate.certificate_code}}</pre>
  </section>
  <section v-else-if="loggedIn&&active.event_status==='signup_open'" class="panel marathon-join"><h3>为它报名参加</h3><p>选择一只宠物作为本次线上马拉松的同行伙伴。</p><label>选择宠物<select v-model="petId"><option v-for="pet in pets" :key="pet.id" :value="pet.id">{{pet.name}}</option></select></label><button class="button" :disabled="!petId" @click="join">确认报名</button></section>
  <section v-else-if="!loggedIn" class="panel marathon-join"><h3>登录后参加</h3><p>登录账号并创建宠物档案，即可报名和记录每日里程。</p><RouterLink class="button" to="/login">登录 / 注册</RouterLink></section>
  <section class="panel marathon-board"><div class="marathon-section-head"><div><h3>同行里程榜</h3><p>按已记录的累计距离排序</p></div><span>{{leaderboard.length}} 位参与者</span></div><div v-for="(row,i) in leaderboard" :key="i" class="marathon-board-row"><b>{{i+1}}</b><span>{{row.pet_name}}</span><strong>{{(row.total_m/1000).toFixed(2)}} km</strong></div><p v-if="!leaderboard.length" class="muted">报名后，第一条里程记录将在这里出现。</p></section>
 </main>
</section>
</template>
