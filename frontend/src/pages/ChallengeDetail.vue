<script setup lang="ts">
import {computed,onMounted,ref,watch} from 'vue'
import {useRoute} from 'vue-router'
import {api,json} from '../api/client.mjs'
const route=useRoute(),id=computed(()=>String(route.params.id))
const item=ref<any>(null),pets=ref<any[]>([]),works=ref<any[]>([]),petId=ref(''),workId=ref(''),caption=ref(''),busy=ref(false),error=ref(''),success=ref('')
const canSubmit=computed(()=>item.value?.status==='active'&&!item.value?.my_entry_id)
async function load(){
 error.value='';success.value=''
 try{
  item.value=await api('/challenges/'+id.value)
  pets.value=await api('/pets')
  const all=await Promise.all(pets.value.map(p=>api('/pets/'+p.id+'/works')))
  works.value=all.flat().map((w:any)=>({...w,pet_name:pets.value.find(p=>p.id===w.pet_id)?.name||'宠物作品'}))
  if(!petId.value&&pets.value.length)petId.value=pets.value[0].id
 }catch(e:any){error.value=e.message}
}
onMounted(load);watch(id,load)
async function submit(){busy.value=true;error.value='';success.value='';try{await api('/challenges/'+id.value+'/entries',json('POST',{pet_id:petId.value,work_id:workId.value,caption:caption.value}));success.value='报名成功，作品已提交';await load()}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function vote(entry:any){busy.value=true;error.value='';try{await api('/challenges/'+id.value+'/votes',json('POST',{entry_id:entry.id}));success.value='投票成功';await load()}catch(e:any){error.value=e.message}finally{busy.value=false}}
function date(v:string){return new Date(v).toLocaleString()}
</script>
<template>
<section class="page-heading"><div><div class="eyebrow">COMMUNITY EVENT</div><h1>{{item?.title||'活动详情'}}</h1><p>把你们的日常，变成值得分享的作品。</p></div><RouterLink class="button secondary" to="/challenges">返回活动列表</RouterLink></section>
<p v-if="error" class="error">{{error}}</p><p v-if="success" class="success" role="status">{{success}}</p>
<template v-if="item">
 <section class="challenge-detail-hero"><div><span class="challenge-kicker">PAWVERSE · SPECIAL EVENT</span><h2>{{item.title}}</h2><p>{{item.description}}</p><div class="challenge-dates"><span>征集开始 {{date(item.starts_at)}}</span><span>活动结束 {{date(item.ends_at)}}</span></div></div><div class="challenge-hero-flower">✿</div></section>
 <section class="challenge-detail-layout"><div><div class="challenge-section-title"><div><h2>参赛作品</h2><p>真实作品 · 真实投票 · 实时排名</p></div><span>{{item.entries.length}} 份作品</span></div>
  <div v-if="!item.entries.length" class="empty panel"><h3>还没有参赛作品</h3><p>成为第一个分享作品的人吧。</p></div>
  <div class="challenge-entry-grid"><article v-for="(entry,index) in item.entries" :key="entry.id" class="challenge-entry"><div class="challenge-entry-image"><img v-if="entry.image_url" :src="entry.image_url" :alt="entry.work_title"><div v-else>♡</div><span v-if="index===0&&entry.votes>0" class="entry-rank">人气领先</span></div><div class="challenge-entry-body"><div class="entry-title"><strong>{{entry.pet_name}}</strong><span>{{entry.votes}} 票</span></div><p>{{entry.caption||entry.work_title}}</p><div v-if="entry.award_label" class="entry-award">✧ {{entry.award_label}}</div><button class="entry-vote" :disabled="busy||item.status!=='active'||item.my_vote_entry_id||entry.user_id===item.current_user_id" @click="vote(entry)">{{item.my_vote_entry_id===entry.id?'已投票':item.my_vote_entry_id?'本场已投票':item.status!=='active'?'投票已结束':'♡ 为它投一票'}}</button></div></article></div>
 </div><aside class="challenge-side"><section class="panel"><div class="challenge-side-heading"><span>✿</span><div><h3>活动规则</h3><small>请认真阅读后参与</small></div></div><p class="challenge-rules">{{item.rules||'友好参与，尊重每一位宠物家长。'}}</p><div class="challenge-stat-row"><span>参赛作品</span><strong>{{item.entry_count}}</strong></div><div class="challenge-stat-row"><span>累计投票</span><strong>{{item.vote_count}}</strong></div><div class="challenge-stat-row"><span>活动状态</span><strong>{{({active:'进行中',closed:'已结束',results_published:'已公布'} as any)[item.status]||item.status}}</strong></div></section>
 <section v-if="canSubmit" class="panel challenge-submit"><h3>提交你的作品</h3><p>每位用户每场活动可提交一份作品。请先在宠物家园上传照片并保存为作品。</p><label>选择宠物<select v-model="petId"><option v-for="pet in pets" :key="pet.id" :value="pet.id">{{pet.name}}</option></select></label><label>选择已保存作品<select v-model="workId"><option value="">请选择作品</option><option v-for="w in works.filter(x=>x.pet_id===petId)" :key="w.id" :value="w.id">{{w.title}}</option></select></label><label>作品介绍<textarea v-model="caption" maxlength="500" placeholder="说说这张照片背后的故事…"></textarea></label><button :disabled="busy||!petId||!workId" @click="submit">提交参赛作品</button></section><section v-else-if="item.my_entry_id" class="panel"><h3>你已成功报名</h3><p>你的作品已经加入本场活动，感谢参与。</p></section></aside></section>
</template>
</template>
