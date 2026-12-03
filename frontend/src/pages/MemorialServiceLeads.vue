<script setup lang="ts">
import {onMounted,ref} from 'vue'
import {api,json} from '../api/client.mjs'
const pets=ref<any[]>([]),leads=ref<any[]>([]),loading=ref(false),saving=ref(false),error=ref(''),success=ref('')
const petId=ref(''),contactName=ref(''),phone=ref(''),city=ref(''),intentType=ref('memorial_info'),budget=ref(''),preferred=ref(''),message=ref(''),consent=ref(false)
async function load(){
 loading.value=true;error.value=''
 try{leads.value=await api('/memorial-service-leads');try{pets.value=await api('/pets')}catch{pets.value=[]}}
 catch(e:any){error.value=e.message}finally{loading.value=false}
}
async function submit(){
 saving.value=true;error.value='';success.value=''
 try{
  await api('/memorial-service-leads',json('POST',{pet_id:petId.value||null,contact_name:contactName.value,phone:phone.value,city:city.value,intent_type:intentType.value,budget_range:budget.value,preferred_contact_time:preferred.value,message:message.value,consent:consent.value}))
  success.value='意向已登记。平台仅会按你授权的方式联系，不会自动创建纪念页或下单。'
  contactName.value='';phone.value='';city.value='';message.value='';consent.value=false
  await load()
 }catch(e:any){error.value=e.message}finally{saving.value=false}
}
async function withdraw(id:string){
 if(!confirm('撤回后平台将停止对此条意向进行后续联系，确认撤回？'))return
 try{await api('/memorial-service-leads/'+id+'/withdraw',{method:'POST'});success.value='已撤回联系授权';await load()}catch(e:any){error.value=e.message}
}
onMounted(load)
</script>
<template>
<main class="memorial-leads-page">
 <header class="lead-hero"><div class="eyebrow">PAWVERSE · CARE & MEMORY</div><h1>把想了解的事，先轻轻说出来。</h1><p>这里仅登记你主动提交的纪念服务咨询意向。提交不代表预约、购买或授权向第三方共享联系方式。</p></header>
 <div class="lead-boundary"><strong>温柔提醒</strong><span>本阶段只提供意向登记与人工咨询，不提供殡葬服务或墓位预订。数字纪念页可在宠物档案中生成。无需填写宠物离世信息。</span></div>
 <section class="lead-panel">
  <h2>登记咨询意向</h2><p class="muted">带 * 为必填。宠物档案关联为可选项。</p>
  <div class="lead-grid">
   <label>联系人姓名 *<input v-model="contactName" maxlength="80" autocomplete="name" placeholder="怎么称呼你"></label>
   <label>联系电话 *<input v-model="phone" maxlength="32" autocomplete="tel" placeholder="用于按授权联系"></label>
   <label>所在城市 *<input v-model="city" maxlength="80" autocomplete="address-level2" placeholder="例如：上海"></label>
   <label>关联宠物（可选）<select v-model="petId"><option value="">暂不关联</option><option v-for="pet in pets" :key="pet.id" :value="pet.id">{{pet.name}}</option></select></label>
   <label>咨询方向 *<select v-model="intentType"><option value="memorial_info">了解数字纪念相关信息</option><option value="consultation">希望人工沟通</option><option value="other">其他咨询</option></select></label>
   <label>预算范围（可选）<select v-model="budget"><option value="">暂不确定</option><option value="under_500">500 元以内</option><option value="500_2000">500–2,000 元</option><option value="2000_5000">2,000–5,000 元</option><option value="over_5000">5,000 元以上</option><option value="not_say">不方便说明</option></select></label>
   <label>方便联系时间（可选）<input v-model="preferred" maxlength="80" placeholder="例如：工作日 18:00 后"></label>
   <label class="wide">补充说明（可选）<textarea v-model="message" maxlength="1000" rows="4" placeholder="只填写你愿意分享的内容，不需要描述敏感经历。"></textarea></label>
  </div>
  <label class="consent"><input v-model="consent" type="checkbox"> 我已阅读并同意：PawVerse 为回应本次咨询收集以上信息，仅由授权工作人员联系我；未经另行授权，不向第三方服务商共享。可随时撤回联系授权。</label>
  <button class="lead-submit" :disabled="saving||!consent" @click="submit">{{saving?'正在提交…':'提交咨询意向'}}</button>
  <p v-if="error" class="error">{{error}}</p><p v-if="success" class="success">{{success}}</p>
 </section>
 <section class="lead-panel"><h2>我的意向记录</h2><p v-if="loading">正在读取…</p><p v-else-if="!leads.length" class="muted">暂时没有提交记录。</p>
  <article v-for="lead in leads" :key="lead.id" class="lead-record"><div><strong>{{lead.city}} · {{lead.intent_type==='consultation'?'人工沟通':lead.intent_type==='other'?'其他咨询':'数字纪念信息'}}</strong><small>{{new Date(lead.created_at).toLocaleString()}} · {{lead.status}}</small><small>联系电话：{{lead.phone}}</small></div><button v-if="!lead.consent_withdrawn_at" class="withdraw" @click="withdraw(lead.id)">撤回授权</button><span v-else class="muted">已撤回</span></article>
 </section>
</main>
</template>
<style scoped>
.memorial-leads-page{max-width:980px;margin:0 auto;padding:28px 20px 70px;color:var(--text,#554c50)}.lead-hero{padding:30px 0 22px}.eyebrow{font-size:11px;letter-spacing:2px;color:#a47c88}.lead-hero h1{font-size:clamp(26px,4vw,40px);margin:12px 0}.lead-hero p,.muted{color:#95878b;line-height:1.7}.lead-boundary{display:flex;gap:16px;align-items:flex-start;padding:16px 18px;border-radius:16px;background:#f8f2ed;color:#796b65;line-height:1.7}.lead-boundary strong{white-space:nowrap;color:#a17664}.lead-panel{margin-top:20px;padding:24px;border:1px solid #eee5e5;border-radius:20px;background:#fff}.lead-panel h2{margin:0 0 8px;font-size:20px}.lead-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:18px}.lead-grid label{display:grid;gap:8px;font-size:13px;color:#71656a}.lead-grid input,.lead-grid select,.lead-grid textarea{width:100%;border:1px solid #e9dfe2;border-radius:11px;padding:12px;background:#fff;color:#54494e;font:inherit}.lead-grid .wide{grid-column:1/-1}.consent{display:flex;gap:10px;align-items:flex-start;margin:18px 0;color:#82767a;font-size:12px;line-height:1.7}.consent input{margin-top:4px}.lead-submit{border:0;border-radius:12px;background:#8a9e91;color:white;padding:13px 24px;font-weight:650}.lead-submit:disabled{opacity:.45}.error{color:#b34c55}.success{color:#548467}.lead-record{display:flex;justify-content:space-between;gap:14px;align-items:center;padding:15px 0;border-top:1px solid #f0e9eb}.lead-record div{display:grid;gap:5px}.lead-record small{color:#96888d}.withdraw{border:1px solid #eadde0;background:#fff;border-radius:9px;padding:8px 12px;color:#94737d}@media(max-width:650px){.lead-grid{grid-template-columns:1fr}.lead-grid .wide{grid-column:auto}.lead-panel{padding:18px}.lead-record{align-items:flex-start;flex-direction:column}.lead-boundary{display:block}.lead-boundary strong{display:block;margin-bottom:5px}}
</style>
