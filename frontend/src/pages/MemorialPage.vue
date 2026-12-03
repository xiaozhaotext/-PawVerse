<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import {useRoute,RouterLink} from 'vue-router'
import {api,json} from '../api/client.mjs'
const route=useRoute(),page=ref<any>(null),exists=ref(false),busy=ref(false),error=ref(''),notice=ref(''),memorialText=ref(''),visibility=ref('private')
const ownerPetId=computed(()=>route.params.petId?String(route.params.petId):'')
const managePageId=computed(()=>route.params.managePageId?String(route.params.managePageId):'')
const shareToken=computed(()=>route.params.token?String(route.params.token):'')
const publicId=computed(()=>route.params.pageId?String(route.params.pageId):'')
const ownerMode=computed(()=>!!ownerPetId.value||!!managePageId.value)
const assetBase=computed(()=>shareToken.value?'/api/memorials/share/'+shareToken.value:'/api/memorials/'+(page.value?.id||publicId.value))
async function load(){
 error.value=''
 if(ownerMode.value){
  try{page.value=managePageId.value?await api('/memorial-pages/'+managePageId.value):await api('/pets/'+ownerPetId.value+'/memorial');exists.value=true;memorialText.value=page.value.memorial_text;visibility.value=page.value.visibility}
  catch(e:any){if(e.message.includes('尚未生成')){exists.value=false;page.value=null}else error.value=e.message}
 }else{
  page.value=shareToken.value?await api('/memorials/share/'+shareToken.value):await api('/memorials/'+publicId.value)
  exists.value=true
 }
}
onMounted(()=>load().catch(e=>error.value=e.message))
async function create(){busy.value=true;error.value='';try{page.value=await api('/pets/'+ownerPetId.value+'/memorial',json('POST',{}));exists.value=true;memorialText.value=page.value.memorial_text;visibility.value=page.value.visibility;notice.value='纪念页已生成，时间线来自现有档案记录'}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function save(){busy.value=true;error.value='';try{page.value=await api('/memorial-pages/'+page.value.id,json('PATCH',{memorial_text:memorialText.value,visibility:visibility.value}));notice.value='纪念文字与可见性已保存'}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function refresh(){busy.value=true;try{page.value=await api('/memorial-pages/'+page.value.id+'/refresh',json('POST',{}));memorialText.value=page.value.memorial_text;notice.value='已从宠物档案同步最新事实记录'}catch(e:any){error.value=e.message}finally{busy.value=false}}
function deviceHeaders(){let id=localStorage.getItem('pawverse-memorial-device');if(!id){id=crypto.randomUUID();localStorage.setItem('pawverse-memorial-device',id)}return {'x-device-id':id}}
async function interact(kind:string){busy.value=true;error.value='';try{const suffix=shareToken.value?'?token='+encodeURIComponent(shareToken.value):'';page.value=await api('/memorials/'+page.value.id+'/interactions/'+kind+suffix,{...json('POST',{}),headers:deviceHeaders()});notice.value=kind==='flower'?'已献上一朵花':'已点亮一份思念'}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function copyLink(){if(page.value.visibility==='private'){notice.value='请先将可见性改为“持链接的人”或“公开展示”，再复制分享链接';return}const url=location.origin+(page.value.visibility==='public'?'/memorials/'+page.value.id:page.value.share_url);await navigator.clipboard.writeText(url);notice.value='分享链接已复制'}
function escapeXml(s:string){return s.replace(/[<>&'"]/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;',"'":'&apos;','"':'&quot;'}[c] as string))}
function exportImage(){const lines=[page.value.pet_name+' · 一生纪念',page.value.memorial_text||'珍贵的陪伴，值得被铭记。',...page.value.timeline.map((x:any)=>(x.happened_at||'').slice(0,10)+'  '+x.title+'  '+(x.content||''))];const svg='<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="'+Math.max(520,180+lines.length*48)+'" viewBox="0 0 1200 '+Math.max(520,180+lines.length*48)+'"><rect width="100%" height="100%" fill="#f7f5ef"/><text x="72" y="92" font-size="42" fill="#29433c" font-family="serif">'+escapeXml(lines[0])+'</text>'+lines.slice(1).map((line,i)=>'<text x="72" y="'+(168+i*48)+'" font-size="24" fill="#46554f" font-family="sans-serif">'+escapeXml(line.slice(0,90))+'</text>').join('')+'</svg>';const blob=new Blob([svg],{type:'image/svg+xml'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=(page.value.pet_name||'pet')+'-memorial.svg';a.click();URL.revokeObjectURL(url)}
function exportPdf(){window.print()}
</script>
<template>
<main class="memorial-page" v-if="exists&&page">
 <header class="memorial-hero"><div class="memorial-kicker">PAWVERSE · A LIFE TO REMEMBER</div><h1>{{page.pet_name}}</h1><p>{{page.pet_species==='cat'?'猫咪':'狗狗'}} · {{page.pet_birthday?'生日 '+page.pet_birthday:'每一段相伴，都值得珍藏'}}</p><div class="memorial-ornament">✧</div></header>
 <section class="memorial-letter"><div class="memorial-kicker">A LETTER FROM THE FAMILY</div><p>{{page.memorial_text||'那些一起度过的日子，已经成为生命中温柔而真实的一部分。'}}</p><textarea v-if="ownerMode" v-model="memorialText" maxlength="5000" placeholder="写下一段想对它说的话…"></textarea></section>
 <section class="memorial-timeline"><div class="memorial-kicker">THE JOURNEY</div><h2>一起走过的时光</h2><p v-if="!page.timeline.length">目前档案中还没有可展示的时间记录。新的真实记录会在同步时加入。</p>
  <article v-for="(item,index) in page.timeline" :key="index" class="memorial-event"><time>{{(item.happened_at||'').slice(0,10)}}</time><div class="memorial-event-content"><span class="memorial-type">{{({profile:'档案',growth:'成长',memory:'回忆',photo:'照片',work:'作品',honor:'荣誉',marathon:'完赛'} as any)[item.type]||'记录'}}</span><h3>{{item.title}}</h3><p v-if="item.content">{{item.content}}</p><img v-if="item.asset_url" :src="item.asset_url" alt="纪念影像"></div></article>
 </section>
 <section class="memorial-interactions"><button :disabled="ownerMode||busy" @click="interact('flower')">✿ 献花 · {{page.flowers}}</button><button :disabled="ownerMode||busy" @click="interact('light')">✧ 点亮 · {{page.lights}}</button><small v-if="ownerMode">访客可以献花与点亮，主人负责珍藏内容</small></section>
 <section v-if="ownerMode" class="memorial-owner panel"><h2>纪念页管理</h2><label>谁可以看<select v-model="visibility"><option value="private">仅自己</option><option value="link">持链接的人</option><option value="public">公开展示</option></select></label><div class="actions"><button :disabled="busy" @click="save">保存纪念页</button><button class="secondary" :disabled="busy" @click="refresh">同步最新档案</button><button class="secondary" @click="copyLink">复制分享链接</button></div><div class="actions"><button class="secondary" @click="exportPdf">打印 / 保存 PDF</button><button class="secondary" @click="exportImage">导出图片 SVG</button></div><p class="small-note">时间线仅汇总已有档案、作品、完赛、已公布荣誉与回忆，不生成推测内容。</p></section>
 <section v-else class="memorial-export"><button class="secondary" @click="exportPdf">打印 / 保存 PDF</button><button class="secondary" @click="exportImage">导出图片 SVG</button></section>
 <p v-if="notice" class="success" role="status">{{notice}}</p><p v-if="error" class="error" role="alert">{{error}}</p>
 <RouterLink v-if="ownerPetId" class="button secondary" :to="'/pets/'+ownerPetId">返回宠物档案</RouterLink>
</main>
<section v-else-if="ownerMode&&!exists" class="panel memorial-start"><div class="memorial-kicker">A LIFE TO REMEMBER</div><h1>为它珍藏一生</h1><p>一键整理已经存在的宠物档案、作品、完赛、已公布荣誉与回忆。纪念页默认仅自己可见，之后可由主人自主调整。</p><button :disabled="busy" @click="create">{{busy?'正在整理…':'一键生成纪念页'}}</button><p v-if="error" class="error">{{error}}</p><RouterLink v-if="ownerPetId" :to="'/pets/'+ownerPetId">返回宠物档案</RouterLink><RouterLink v-else to="/profile">返回个人中心</RouterLink></section>
<section v-else class="panel"><h2>纪念页暂不可见</h2><p>{{error||'该纪念页不存在、已关闭分享或仅主人可见。'}}</p></section>
</template>
<style scoped>
.memorial-page{max-width:920px;margin:28px auto;padding:28px 22px;color:#35443d;background:#f7f5ef;border-radius:24px}.memorial-hero{text-align:center;padding:72px 24px 56px;background:linear-gradient(145deg,#e8eee7,#f8f4e9);border-radius:22px}.memorial-kicker{letter-spacing:.18em;font-size:11px;color:#829187}.memorial-hero h1{font-family:Georgia,serif;font-size:clamp(42px,8vw,72px);font-weight:500;margin:22px 0 10px}.memorial-hero p{color:#78847b}.memorial-ornament{font-size:32px;margin-top:28px;color:#b49c70}.memorial-letter,.memorial-timeline{padding:48px 5%;}.memorial-letter>p{font:22px/1.9 Georgia,serif;white-space:pre-wrap}.memorial-letter textarea{width:100%;min-height:130px;padding:14px;border:1px solid #d9ded6;border-radius:12px;background:#fffdf8}.memorial-timeline h2{font:34px Georgia,serif}.memorial-event{display:grid;grid-template-columns:120px 1fr;gap:22px;padding:24px 0;border-top:1px solid #dfe3dc}.memorial-event time{font-size:13px;color:#89948b}.memorial-event-content h3{margin:8px 0}.memorial-event-content p{white-space:pre-wrap;color:#647168}.memorial-type{font-size:11px;color:#9a8057;letter-spacing:.1em}.memorial-event img{display:block;max-width:min(100%,420px);max-height:340px;object-fit:contain;border-radius:12px;margin-top:14px}.memorial-interactions,.memorial-export,.actions{display:flex;flex-wrap:wrap;gap:12px;align-items:center}.memorial-interactions{justify-content:center;padding:28px;border-top:1px solid #dfe3dc}.memorial-interactions button{border:1px solid #cbd5ca;background:#fffdf8;border-radius:999px;padding:12px 22px;color:#40584b}.memorial-interactions small,.small-note{width:100%;text-align:center;color:#89948b}.memorial-owner{padding:24px;margin:20px 0}.memorial-owner label{display:grid;gap:8px;margin:18px 0}.memorial-owner select{max-width:320px;padding:10px;border:1px solid #d6ddd5;border-radius:10px}.memorial-start{max-width:680px;margin:60px auto;padding:40px}.memorial-start h1{font:42px Georgia,serif}.memorial-start p{line-height:1.8;color:#68766d}@media print{body{background:white!important}.memorial-page{margin:0;padding:0;max-width:none;border-radius:0}.memorial-owner,.memorial-interactions button,.memorial-export,.button,.success,.error{display:none!important}.memorial-hero{break-inside:avoid}.memorial-event{break-inside:avoid}}
</style>
