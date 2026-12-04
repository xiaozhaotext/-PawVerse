<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import {api,json} from '../api/client.mjs'
const products=ref<any[]>([]),orders=ref<any[]>([]),events=ref<any[]>([]),busy=ref(false),error=ref(''),notice=ref(''),editing=ref(''),search=ref('')
const fresh=()=>({sku:'',title:'',description:'',product_type:'virtual_item',price:'',stock_on_hand:0,unlimited:false,external_url:'',event_id:'',membership_days:30})
const form=ref(fresh())
const labels:Record<string,string>={virtual_item:'虚拟商品',physical_cps:'实物 CPS 推荐',event_fee:'赛事报名',membership:'会员'}
const visible=computed(()=>products.value.filter(p=>(p.title+' '+p.sku).toLowerCase().includes(search.value.toLowerCase())))
const pending=computed(()=>orders.value.filter(o=>o.status==='pending_payment').length)
const money=(n:number)=>'¥'+(n/100).toFixed(2)
async function load(){const [p,o,e]=await Promise.all([api('/admin/commerce/products'),api('/admin/commerce/orders'),api('/admin/events')]);products.value=p;orders.value=o;events.value=e}
async function refresh(){error.value='';try{await load()}catch(e:any){error.value=e.message}}
function edit(p:any){editing.value=p.id;form.value={...fresh(),...p,price:(p.price_cents/100).toFixed(2),unlimited:p.stock_on_hand===null,stock_on_hand:p.stock_on_hand??0,event_id:p.event_id||'',membership_days:p.membership_days||30};notice.value='';error.value=''}
function reset(){editing.value='';form.value=fresh()}
async function save(){
 if(busy.value)return;error.value='';notice.value=''
 if(!/^\d+(\.\d{1,2})?$/.test(form.value.price)){error.value='请输入有效金额，最多两位小数';return}
 busy.value=true
 try{const f=form.value;const parts=f.price.split('.');const cents=Number(parts[0])*100+Number((parts[1]||'').padEnd(2,'0'));await api('/admin/commerce/products'+(editing.value?'/'+editing.value:''),json(editing.value?'PATCH':'POST',{
  sku:f.sku,title:f.title,description:f.description,product_type:f.product_type,price_cents:cents,currency:'CNY',stock_on_hand:f.unlimited?null:Number(f.stock_on_hand),external_url:f.product_type==='physical_cps'?f.external_url:'',event_id:f.product_type==='event_fee'?f.event_id:null,membership_days:f.product_type==='membership'?Number(f.membership_days):null
 }));notice.value=editing.value?'商品已更新':'商品草稿已保存';reset();await load()}catch(e:any){error.value=e.message}finally{busy.value=false}
}
async function change(p:any,action:string){if(busy.value)return;busy.value=true;error.value='';notice.value='';try{await api('/admin/commerce/products/'+p.id+(action==='archive'?'':'/'+action),json(action==='archive'?'DELETE':'POST',{}));notice.value=action==='publish'?'商品已上架':action==='unpublish'?'商品已下架':'商品已归档，历史订单保持不变';await load()}catch(e:any){error.value=e.message}finally{busy.value=false}}
onMounted(refresh)
</script>
<template>
<div class="commerce-admin">
 <p v-if="error" role="alert" class="error">{{error}}</p><p v-if="notice" role="status" class="success">{{notice}}</p>
 <section class="commerce-summary"><article class="panel"><small>商品记录</small><strong>{{products.length}}</strong></article><article class="panel"><small>已上架</small><strong>{{products.filter(p=>p.status==='active').length}}</strong></article><article class="panel"><small>最近订单（最多 500 笔）</small><strong>{{orders.length}}</strong></article><article class="panel"><small>其中待支付</small><strong>{{pending}}</strong></article></section>
 <section class="panel editor"><h2>{{editing?'编辑商品':'新建商品'}}</h2><p>录入真实商品资料后上架。CPS 商品跳转合作商家；当前平台支付未接通时，订单保持待付款。</p>
 <form class="commerce-form" @submit.prevent="save">
  <label>商品名称<input v-model="form.title" required minlength="2" maxlength="160"></label>
  <label>SKU 编码<input v-model="form.sku" required minlength="2" maxlength="64" pattern="[A-Za-z0-9._-]+"></label>
  <label>商品类型<select v-model="form.product_type"><option v-for="(label,key) in labels" :key="key" :value="key">{{label}}</option></select></label>
  <label>售价（元）<input v-model="form.price" required inputmode="decimal" placeholder="0.00"></label>
  <label><span><input type="checkbox" v-model="form.unlimited">不限数量</span><small>有限库存商品请取消勾选并填写库存总量。</small></label>
  <label v-if="!form.unlimited">库存总量<input v-model.number="form.stock_on_hand" type="number" min="0" max="10000000" required></label>
  <label v-if="form.product_type==='physical_cps'">合作商家链接<input v-model="form.external_url" type="url" required placeholder="https://"></label>
  <label v-if="form.product_type==='membership'">会员有效天数<input v-model.number="form.membership_days" type="number" min="1" max="3650" required></label>
  <label v-if="form.product_type==='event_fee'">关联赛事<select v-model="form.event_id" required><option value="">请选择赛事</option><option v-for="event in events" :key="event.id" :value="event.id">{{event.title}}</option></select></label>
  <label class="wide">商品介绍<textarea v-model="form.description" maxlength="5000" rows="4"></textarea></label>
  <div class="wide commerce-actions"><button :disabled="busy">{{editing?'保存修改':'保存商品草稿'}}</button><button v-if="editing" type="button" class="secondary" :disabled="busy" @click="reset">取消编辑</button></div>
 </form></section>
 <section class="panel editor"><div class="commerce-actions"><h2>商品与库存</h2><button class="secondary" :disabled="busy" @click="refresh">刷新数据</button></div><label>搜索商品或 SKU<input v-model="search" type="search"></label>
 <p v-if="!visible.length">暂无匹配商品。先录入真实资料，再上架展示。</p>
 <article v-for="p in visible" :key="p.id" class="commerce-row"><div><h3>{{p.title}}</h3><small>{{p.sku}} · {{labels[p.product_type]}} · {{p.status==='active'?'已上架':p.status==='archived'?'已归档':'未上架'}}</small><p>{{money(p.price_cents)}} · 总库存 {{p.stock_on_hand??'不限'}} · 预占 {{p.stock_reserved}} · 可售 {{p.stock_available??'不限'}}</p></div><div class="commerce-actions"><button class="secondary" :disabled="busy" @click="edit(p)">编辑</button><button v-if="p.status!=='active'" :disabled="busy" @click="change(p,'publish')">上架</button><button v-else class="secondary" :disabled="busy" @click="change(p,'unpublish')">下架</button><button v-if="p.status!=='archived'" class="danger" :disabled="busy" @click="change(p,'archive')">归档</button></div></article>
 </section>
 <section class="panel editor"><h2>订单与付款记录</h2><p v-if="!orders.length">暂无订单。</p><article v-for="o in orders" :key="o.id" class="commerce-row"><div><h3>{{o.order_no}}</h3><p>{{o.buyer_email}} · 宠物：{{o.pet_name}}</p><p>{{o.items.map((i:any)=>i.title+' / '+i.sku+' × '+i.quantity).join('；')}}</p><small>{{new Date(o.created_at).toLocaleString()}}</small><p v-for="payment in o.payments" :key="payment.id">{{payment.message}}</p></div><div><strong>{{money(o.total_cents)}}</strong><p>{{o.status==='pending_payment'?'待支付':o.status==='cancelled'?'已取消':o.status}}</p></div></article></section>
</div>
</template>
<style scoped>
.commerce-admin{display:grid;gap:20px}.commerce-summary{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.commerce-summary article{padding:20px;display:grid;gap:8px}.commerce-summary strong{font-size:28px;color:#357c73}.commerce-form{display:grid;grid-template-columns:1fr 1fr;gap:18px}.commerce-form label{display:grid;gap:8px}.wide{grid-column:1/-1}.commerce-actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.commerce-row{display:flex;justify-content:space-between;gap:20px;padding:22px 0;border-bottom:1px solid #eedfdf;overflow-wrap:anywhere}.commerce-row h3{margin:0 0 8px}.commerce-row small{color:#776c71}.commerce-form input[type=checkbox]{width:auto}.commerce-form textarea{width:100%;box-sizing:border-box}@media(max-width:800px){.commerce-summary{grid-template-columns:1fr 1fr}.commerce-form{grid-template-columns:1fr}.commerce-row{flex-direction:column}}
</style>
