<script setup lang="ts">
import {computed,onMounted,onBeforeUnmount,ref,watch} from 'vue'
import {useRoute} from 'vue-router'
import {api,json} from '../api/client.mjs'
const route=useRoute(),id=computed(()=>String(route.params.id)),watermark=computed(()=>String(route.query.wm||'')),isPageant=computed(()=>route.path.startsWith('/pageants')),detailApi=computed(()=>isPageant.value?'/pageants/':'/challenges/'),listPath=computed(()=>isPageant.value?'/pageants':'/challenges')
const item=ref<any>(null),pets=ref<any[]>([]),works=ref<any[]>([]),petId=ref(''),workId=ref(''),caption=ref(''),busy=ref(false),error=ref(''),success=ref('')
const lifecycle=computed(()=>item.value?.lifecycle_status||item.value?.status)
const canSubmit=computed(()=>['signup_open','ongoing','active'].includes(lifecycle.value)&&!!pets.value.length&&!item.value?.my_entry_id)
let refreshTimer:any=null
function deviceId(){let id=localStorage.getItem('pawverse-device-id');if(!id){id=crypto.randomUUID();localStorage.setItem('pawverse-device-id',id)}return id}
async function trackAttribution(action:string){if(!watermark.value)return;try{const day=new Date().toISOString().slice(0,10);await api('/events/w/'+watermark.value+'/track',json('POST',{action,idempotency_key:deviceId()+'-'+action+'-'+day}))}catch{}}
async function load(){
 error.value='';success.value=''
 try{
  item.value=await api(detailApi.value+id.value)
  await trackAttribution('visit')
  try{pets.value=await api('/pets')}catch{pets.value=[]}
  if(pets.value.length){const all=await Promise.all(pets.value.map(p=>api('/pets/'+p.id+'/works')));works.value=all.flat().map((w:any)=>({...w,pet_name:pets.value.find(p=>p.id===w.pet_id)?.name||'宠物作品'}));if(!petId.value)petId.value=pets.value[0].id}
 }catch(e:any){error.value=e.message}
}
onMounted(()=>{load();refreshTimer=setInterval(async()=>{try{const fresh=await api(detailApi.value+id.value);item.value=fresh}catch{}},5000)});onBeforeUnmount(()=>{if(refreshTimer)clearInterval(refreshTimer)});watch(id,load)
async function submit(){busy.value=true;error.value='';success.value='';try{await api('/challenges/'+id.value+'/entries',json('POST',{pet_id:petId.value,work_id:workId.value,caption:caption.value}));await load();await trackAttribution('submit');success.value='报名成功，作品已提交'}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function vote(entry:any){busy.value=true;error.value='';try{await api('/challenges/'+id.value+'/votes',{...json('POST',{entry_id:entry.id}),headers:{'X-Device-ID':deviceId()}});await load();await trackAttribution('vote');success.value='投票成功'}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function assist(entry:any){busy.value=true;error.value='';try{const r=await api('/challenges/'+id.value+'/entries/'+entry.id+'/assist',{...json('POST',{}),headers:{'X-Device-ID':deviceId()}});await load();success.value=r.duplicate?'你已经助力过啦':'好友助力成功，仅增加作品曝光，不增加票数'}catch(e:any){error.value=e.message}finally{busy.value=false}}
function date(v:string){return new Date(v).toLocaleString()}
</script>
<template>
<section class="page-heading"><div><div class="eyebrow">{{isPageant?'PAWVERSE · ONLINE PAGEANT':'COMMUNITY EVENT'}}</div><h1>{{item?.title||'活动详情'}}</h1><p>{{isPageant?'真实宠物作品展示 · 公开投票 · 荣誉沉淀进宠物档案。':'公开分享 · 实时榜单 · 好友助力只增加曝光，不增加票数。'}}</p></div><RouterLink class="button secondary" :to="listPath">返回{{isPageant?'选美列表':'活动列表'}}</RouterLink></section>
<p v-if="error" class="error">{{error}}</p><p v-if="success" class="success" role="status">{{success}}</p>
<template v-if="item">
 <section class="challenge-detail-hero"><div><span class="challenge-kicker">{{isPageant?'PAWVERSE · BEAUTY PAGEANT':'PAWVERSE · SPECIAL EVENT'}}</span><h2>{{item.title}}</h2><p>{{item.description}}</p><div class="challenge-dates"><span>征集开始 {{date(item.starts_at)}}</span><span>活动结束 {{date(item.ends_at)}}</span></div></div><div class="challenge-hero-flower">✿</div></section>
 <section class="challenge-detail-layout"><div><div class="challenge-section-title"><div><h2>{{isPageant?'参赛宠物展示与综合排名':'实时作品榜单'}}</h2><p>{{isPageant?item.score_formula+'；猫组、狗组分别排名，评委评分与有效大众票均可复核。':'每 5 秒刷新 · 排名只按有效投票数计算'}}</p></div><span>{{item.entries.length}} 份作品</span></div>
  <div v-if="!item.entries.length" class="empty panel"><h3>还没有参赛作品</h3><p>成为第一个分享作品的人吧。</p></div>
  <div class="challenge-entry-grid"><article v-for="(entry,index) in item.entries" :key="entry.id" class="challenge-entry"><div class="challenge-entry-image"><img v-if="entry.image_url" :src="entry.image_url" :alt="entry.work_title"><div v-else>♡</div><span v-if="index===0&&entry.votes>0" class="entry-rank">人气领先</span></div><div class="challenge-entry-body"><div class="entry-title"><strong>{{entry.pet_name}}</strong><span>{{entry.votes}} 票 · 曝光 {{entry.exposures||0}}</span></div><div v-if="isPageant" class="pageant-score-line"><span>{{entry.pageant_group==='cat'?'猫咪组':'狗狗组'}} · 第 {{entry.group_rank}} 名</span><strong>综合 {{entry.weighted_score}} 分</strong><small>评委 {{entry.judge_average}} / 大众票折算 {{entry.public_vote_score}}</small></div><p>{{entry.caption||entry.work_title}}</p><div v-if="entry.award_label" class="entry-award">✧ {{entry.award_label}}</div><div class="entry-actions"><button class="entry-vote" :disabled="busy||lifecycle!=='voting'||item.my_vote_entry_id||entry.is_mine||!pets.length" @click="vote(entry)">{{item.my_vote_entry_id===entry.id?'已投票':item.my_vote_entry_id?'本场已投票':entry.is_mine?'不能给自己投票':lifecycle!=='voting'?'投票阶段未开放':!pets.length?'登录后投票':'♡ 为它投一票'}}</button><button v-if="!isPageant" class="entry-vote secondary" :disabled="busy" @click="assist(entry)">好友助力 · +曝光</button></div></div></article></div>
 </div><aside class="challenge-side"><section class="panel"><div class="challenge-side-heading"><span>✿</span><div><h3>活动规则</h3><small>请认真阅读后参与</small></div></div><p class="challenge-rules">{{item.rules||'友好参与，尊重每一位宠物家长。'}}</p><div class="challenge-stat-row"><span>参赛作品</span><strong>{{item.entry_count}}</strong></div><div class="challenge-stat-row"><span>累计投票</span><strong>{{item.vote_count}}</strong></div><div class="challenge-stat-row"><span>活动状态</span><strong>{{({draft:'草稿',signup_open:'报名中',ongoing:'进行中',voting:'投票中',ended:'已结束',results_published:'结果已公布',active:'进行中',closed:'已结束'} as any)[lifecycle]||lifecycle}}</strong></div></section>
 <section v-if="!pets.length" class="panel challenge-submit"><h3>浏览活动中</h3><p>作品和实时榜单可公开查看。登录后即可报名或投票。</p><RouterLink class="button" to="/login">登录参与</RouterLink></section><section v-if="canSubmit" class="panel challenge-submit"><h3>{{isPageant?'为宠物报名参赛':'提交你的作品'}}</h3><p>{{isPageant?'每位用户每场选美可为一只宠物提交一份真实照片作品，请先在宠物家园保存作品。上传后将在公开展示区参与投票。':'每位用户每场活动可提交一份作品。请先在宠物家园上传照片并保存为作品。'}}</p><label>选择宠物<select v-model="petId"><option v-for="pet in pets" :key="pet.id" :value="pet.id">{{pet.name}}</option></select></label><label>选择已保存作品<select v-model="workId"><option value="">请选择作品</option><option v-for="w in works.filter(x=>x.pet_id===petId)" :key="w.id" :value="w.id">{{w.title}}</option></select></label><label>作品介绍<textarea v-model="caption" maxlength="500" placeholder="说说这张照片背后的故事…"></textarea></label><button :disabled="busy||!petId||!workId" @click="submit">提交参赛作品</button></section><section v-else-if="item.my_entry_id" class="panel"><h3>你已成功报名</h3><p>你的作品已经加入本场活动，感谢参与。</p></section></aside></section>
</template>
</template>
