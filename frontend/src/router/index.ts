import {createRouter,createWebHistory} from 'vue-router'
import {useSession} from '../stores/session'
import Welcome from '../pages/Welcome.vue'
import Auth from '../pages/Auth.vue'
import Pets from '../pages/Pets.vue'
import PetEditor from '../pages/PetEditor.vue'
const router=createRouter({history:createWebHistory(),routes:[
 {path:'/',component:Welcome}, {path:'/login',component:Auth},{path:'/register',component:Auth},
 {path:'/dashboard',component:Pets,meta:{auth:true}},{path:'/pets',component:Pets,meta:{auth:true}},
 {path:'/pets/new',component:PetEditor,meta:{auth:true}},
 {path:'/pets/:id',component:()=>import('../pages/PetDetail.vue'),meta:{auth:true}},
 {path:'/pets/:id/:section',component:()=>import('../pages/PetDetail.vue'),meta:{auth:true}},
 {path:'/profile',component:()=>import('../pages/Profile.vue'),meta:{auth:true}},
 {path:'/:pathMatch(.*)*',redirect:'/dashboard'}]})
router.beforeEach(async to=>{const session=useSession();if(!session.loaded)await session.refresh();if(to.meta.auth&&!session.user)return '/login'})
export default router
