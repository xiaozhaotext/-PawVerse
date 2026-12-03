<script setup lang="ts">
import {onMounted,ref} from 'vue'
import {api} from '../api/client.mjs'
const site=ref<any>(null)
onMounted(async()=>{try{site.value=await api('/site-config')}catch{}})
</script>
<template>
<div class="welcome-page">
 <section class="welcome-hero">
  <div class="welcome-copy">
   <div class="eyebrow"><span class="eyebrow-dot"></span> A LITTLE WORLD. A LIFETIME OF LOVE.</div>
   <h1>{{site?.pages?.home?.title || '它的每一面，'}}<br><em v-if="!site?.pages?.home?.title">都值得被珍藏。</em></h1>
   <p>{{site?.pages?.home?.subtitle || '给现实里的小伙伴，一个数字世界的家。记录成长、换上新装，把平凡的一天留成回忆。'}}</p>
   <div class="actions"><RouterLink class="button" to="/register">开启我们的故事 <span>↗</span></RouterLink><RouterLink class="button secondary" to="/login">已有账号</RouterLink></div>
   <div class="welcome-proof"><span>✿</span> 为每一段真实陪伴，留一个数字空间</div>
  </div>
  <div class="hero-art">
   <div class="art-glow"></div><div class="art-orbit orbit-one"></div><div class="art-orbit orbit-two"></div>
   <div class="pet-illustration"><div class="pet-ear ear-left"></div><div class="pet-ear ear-right"></div><div class="pet-face"><span class="eye eye-left"></span><span class="eye eye-right"></span><span class="nose"></span><span class="mouth"></span><span class="cheek cheek-left"></span><span class="cheek cheek-right"></span></div><div class="pet-body"></div></div>
   <div class="floating-note note-top"><span>✦</span><div><strong>Little moments</strong><small>值得被珍藏</small></div></div>
   <div class="floating-note note-bottom"><span>♡</span><div><strong>Forever together</strong><small>陪它走过一生</small></div></div>
   <div class="art-caption">A HOME FOR EVERY PAW</div>
  </div>
 </section>
 <section class="welcome-features">
  <div class="feature-intro"><span>THE JOY OF COMPANIONSHIP</span><h2>把喜欢它这件事，<br>变成一个温柔的世界。</h2></div>
  <article class="feature-card feature-pink"><div class="feature-symbol">✿</div><small>01 / IDENTITY</small><h3>专属数字身份</h3><p>从名字、生日到独一无二的小性格，认真记录它是谁。</p><span class="feature-arrow">↗</span></article>
  <article class="feature-card feature-mint"><div class="feature-symbol">⌂</div><small>02 / COMPANIONSHIP</small><h3>一座陪伴家园</h3><p>和它互动、玩耍，为今天换一套可爱的装扮。</p><span class="feature-arrow">↗</span></article>
  <article class="feature-card feature-cream"><div class="feature-symbol">♡</div><small>03 / MEMORIES</small><h3>一本成长手记</h3><p>那些看似平凡的小事，也值得被认真收藏。</p><span class="feature-arrow">↗</span></article>
 </section>
 <footer class="welcome-footer"><span>✿ PAWVERSE</span><span>陪它走过一生。</span><span>MADE WITH LOVE</span></footer>
</div>
</template>