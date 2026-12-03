<script setup lang="ts">
import {onMounted,ref} from 'vue'
import {api} from '../api/client.mjs'
const site=ref<any>(null)
onMounted(async()=>{try{site.value=await api('/site-config')}catch{}})
</script>
<template><section class="welcome"><div class="eyebrow">A LITTLE WORLD. A LIFETIME OF LOVE.</div><h1>{{site?.pages?.home?.title || '它的每一面，'}}<br v-if="!site?.pages?.home?.title"><span v-if="!site?.pages?.home?.title">都值得被珍藏。</span></h1><p>{{site?.pages?.home?.subtitle || '给现实里的小伙伴，一个数字世界的家。记录成长、换上新装，把平凡的一天留成回忆。'}}</p><div class="actions"><RouterLink class="button" to="/register">开启我们的故事 ↗</RouterLink><RouterLink class="button secondary" to="/login">已有账号</RouterLink></div><div class="welcome-art" aria-label="宠物家园插画"><div class="orbit"></div><div class="cat-art"><i></i><i></i><b>• ᴥ •</b></div><span class="art-label">每一个小生命<br><strong>都有自己的宇宙</strong></span></div></section><section class="intro-grid"><article><small>IDENTITY</small><h3>一个专属身份</h3><p>从名字、生日到独一无二的小性格。</p></article><article><small>COMPANIONSHIP</small><h3>一座陪伴家园</h3><p>和它玩耍、互动，试试今天的新装。</p></article><article><small>MEMORIES</small><h3>一本成长手记</h3><p>那些不起眼的小事，也值得认真收藏。</p></article></section></template>