<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import {api,json} from '../api/client.mjs'
import {useSession} from '../stores/session'
const session=useSession()
const products=ref<any[]>([]),pets=ref<any[]>([]),orders=ref<any[]>([]),memberships=ref<any[]>([])
const cartLines=ref<any[]>([]),petId=ref(''),loading=ref(true),busy=ref(false),error=ref(''),notice=ref('')
const checkoutKey=ref('')
const cart=computed<Record<string,number>>(()=>Object.fromEntries(cartLines.value.map(p=>[p.id,p.quantity])))
const total=computed(()=>cartLines.value.reduce((sum,p)=>sum+p.quantity*p.price_cents,0))
const invalidCart=computed(()=>cartLines.value.some(p=>!p.valid))
const money=(cents:number)=>'¥'+(cents/100).toFixed(2)
async function load(){loading.value=true;error.value='';try{const [p,ps,o,m,c]=await Promise.all([api('/commerce/products'),api('/pets'),api('/commerce/orders'),api('/commerce/memberships'),api('/commerce/cart')]);products.value=p;pets.value=ps;orders.value=o;memberships.value=m;cartLines.value=c;if(!petId.value&&ps.length)petId.value=ps[0].id}catch(e:any){error.value=e.message}finally{loading.value=false}}
async function changeQuantity(p:any,quantity:number){
 if(busy.value)return;busy.value=true;error.value=''
 try{cartLines.value=await api('/commerce/cart/'+p.id,quantity>0?json('PUT',{quantity}):json('DELETE',{}));checkoutKey.value=''}catch(e:any){error.value=e.message}finally{busy.value=false}
}
function add(p:any){if(p.product_type==='physical_cps')return;return changeQuantity(p,Math.min(20,(cart.value[p.id]||0)+1))}
function remove(p:any){return changeQuantity(p,(cart.value[p.id]||0)-1)}
async function checkout(){
 if(!petId.value){error.value='请先创建宠物档案';return}
 if(busy.value||!cartLines.value.length||invalidCart.value)return
 busy.value=true;error.value='';notice.value=''
 if(!checkoutKey.value)checkoutKey.value='checkout-'+crypto.randomUUID()
 try{
  const order=await api('/commerce/orders',json('POST',{pet_id:petId.value,from_cart:true,idempotency_key:checkoutKey.value,items:cartLines.value.map(p=>({product_id:p.id,quantity:p.quantity}))}))
  checkoutKey.value='';cartLines.value=[]
  notice.value='订单已创建：'+order.order_no
  const result=await api('/commerce/orders/'+order.id+'/payment-intents',json('POST',{}))
  notice.value=result.payment.message+' 订单号：'+order.order_no
 }catch(e:any){error.value=e.message}finally{busy.value=false;const message=error.value;await load();if(message)error.value=message}
}
function cps(p:any){if(!petId.value){error.value='请先选择宠物档案以记录商品推荐归因';return}const form=document.createElement('form');form.method='POST';form.action='/api/commerce/products/'+p.id+'/cps-click';form.target='_blank';const input=document.createElement('input');input.type='hidden';input.name='pet_id';input.value=petId.value;form.appendChild(input);document.body.appendChild(form);form.submit();form.remove()}
async function pay(order:any){try{const r=await api('/commerce/orders/'+order.id+'/payment-intents',json('POST',{}));notice.value=r.payment.message;await load()}catch(e:any){error.value=e.message}}
async function cancel(order:any){try{await api('/commerce/orders/'+order.id+'/cancel',json('POST',{}));notice.value='待支付订单已取消，预占库存已释放';await load()}catch(e:any){error.value=e.message}}
onMounted(load)
</script>
<template>
<section class="page-heading"><div><div class="eyebrow">PAWVERSE MARKETPLACE</div><h1>宠物商城</h1><p>虚拟穿搭、赛事权益、会员服务与合作商品。每笔订单都关联到一只宠物。</p></div></section>
<p v-if="error" class="error" role="alert">{{error}}</p><p v-if="notice" class="success" role="status">{{notice}}</p>
<section v-if="loading" class="panel editor">正在加载真实商品目录…</section>
<template v-else>
<section class="panel editor" v-if="!pets.length"><h2>先建立宠物档案</h2><p>订单、虚拟道具和会员权益都必须绑定宠物，避免购买记录与宠物身份脱节。</p><RouterLink class="button" to="/pets/new">创建宠物档案</RouterLink></section>
<section v-else class="panel editor"><label>本次订单关联宠物<select v-model="petId" :disabled="busy" @change="checkoutKey=''"><option v-for="pet in pets" :key="pet.id" :value="pet.id">{{pet.name}} · {{pet.species==='cat'?'猫咪':'狗狗'}}</option></select></label></section>
<section class="shop-grid">
<article v-for="p in products" :key="p.id" class="panel shop-card">
<div class="eyebrow">{{p.product_type==='virtual_item'?'DIGITAL OUTFIT':p.product_type==='physical_cps'?'PARTNER GOODS':p.product_type==='event_fee'?'EVENT PASS':'MEMBERSHIP'}}</div>
<h2>{{p.title}}</h2><p>{{p.description}}</p>
<strong class="shop-price">{{money(p.price_cents)}}</strong>
<small v-if="p.stock_available!==null">可售库存：{{p.stock_available}}</small>
<button v-if="p.product_type==='physical_cps'" @click="cps(p)">前往合作商家购买 ↗</button>
<button v-else :disabled="busy" @click="add(p)">加入购物车</button>
</article>
<p v-if="!products.length" class="panel editor">当前没有已上架商品。平台管理员可在管理后台创建真实商品后上架。</p>
</section>
<section v-if="cartLines.length" class="panel editor"><h2>购物车</h2><div v-for="p in cartLines" :key="p.id" class="shop-line"><span>{{p.title}} × {{cart[p.id]}}<small v-if="!p.valid" class="error">{{p.invalid_reason}}</small></span><strong>{{money(p.price_cents*cart[p.id])}}</strong><div><button class="secondary" :disabled="busy" @click="remove(p)">－</button><button class="secondary" :disabled="busy||!p.valid" @click="add(p)">＋</button><button class="danger" :disabled="busy" @click="changeQuantity(p,0)">删除</button></div></div><p v-if="invalidCart" class="error">请删除失效商品或调整数量后结算。</p><div class="shop-total"><strong>合计 {{money(total)}}</strong><button :disabled="busy||!pets.length||invalidCart" @click="checkout">{{busy?'正在创建订单…':'提交订单'}}</button></div><p>订单创建后进入待支付；支付服务未配置时不会扣款，也不会提前发放会员或赛事权益。</p></section>
<section class="panel editor"><h2>我的订单</h2><p v-if="!orders.length">暂无订单。</p><article v-for="o in orders" :key="o.id" class="order-card"><div><strong>{{o.order_no}}</strong><p>{{o.items.map((x:any)=>x.title+' × '+x.quantity).join('、')}}</p><small>{{new Date(o.created_at).toLocaleString()}} · {{o.pet_id.slice(0,8)}}</small></div><div><strong>{{money(o.total_cents)}}</strong><badge class="order-state">{{o.status==='pending_payment'?'待支付':o.status==='cancelled'?'已取消':o.status}}</badge><button v-if="o.status==='pending_payment'" class="secondary" @click="pay(o)">检查支付配置</button><button v-if="o.status==='pending_payment'" class="danger" @click="cancel(o)">取消订单</button></div></article></section>
<section class="panel editor"><h2>已生效会员权益</h2><p v-if="!memberships.length">暂未开通会员。会员权益仅在真实支付确认后生效。</p><article v-for="m in memberships" :key="m.id" class="order-card"><strong>{{m.membership_key}}</strong><span>{{m.pet_id.slice(0,8)}} · {{new Date(m.starts_at).toLocaleDateString()}} 至 {{new Date(m.ends_at).toLocaleDateString()}}</span></article></section>
</template>
</template>
