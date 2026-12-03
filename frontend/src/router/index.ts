import {createRouter,createWebHistory} from 'vue-router'
import {useSession} from '../stores/session'
import Welcome from '../pages/Welcome.vue'
import Auth from '../pages/Auth.vue'
import Pets from '../pages/Pets.vue'
import PetEditor from '../pages/PetEditor.vue'
import Admin from '../pages/Admin.vue'
import Challenges from '../pages/Challenges.vue'
import ChallengeDetail from '../pages/ChallengeDetail.vue'
const router=createRouter({history:createWebHistory(),routes:[
 {path:'/',component:Welcome}, {path:'/login',component:Auth},{path:'/register',component:Auth},
 {path:'/dashboard',component:Pets,meta:{auth:true}},{path:'/pets',component:Pets,meta:{auth:true}},
 {path:'/pets/new',component:PetEditor,meta:{auth:true}},
 {path:'/pets/:id',component:()=>import('../pages/PetDetail.vue'),meta:{auth:true}},
 {path:'/pets/:id/:section',component:()=>import('../pages/PetDetail.vue'),meta:{auth:true}},
 {path:'/profile',component:()=>import('../pages/Profile.vue'),meta:{auth:true}},\n {path:'/challenges',component:Challenges,meta:{auth:true}},\n {path:'/challenges/:id',component:ChallengeDetail,meta:{auth:true}},
 {path:'/admin',component:Admin,meta:{auth:true,admin:true}},
 {path:'/:pathMatch(.*)*',redirect:'/dashboard'}]})
router.beforeEach(async to=>{const session=useSession();if(!session.loaded)await session.refresh();if(to.meta.auth&&!session.user)return '/login';if(to.meta.admin&&session.user){try{const r=await fetch('/api/admin/me',{credentials:'same-origin'});if(!r.ok)return '/dashboard'}catch{return '/dashboard'}}})
export default router