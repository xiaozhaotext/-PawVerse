import {createRouter,createWebHistory} from 'vue-router'
import {useSession} from '../stores/session'
import Welcome from '../pages/Welcome.vue'
import Auth from '../pages/Auth.vue'
import Pets from '../pages/Pets.vue'
import PetEditor from '../pages/PetEditor.vue'
import Admin from '../pages/Admin.vue'
import Challenges from '../pages/Challenges.vue'
import Pageants from '../pages/Pageants.vue'
import HonorWall from '../pages/HonorWall.vue'
import ChallengeDetail from '../pages/ChallengeDetail.vue'
import Marathons from '../pages/Marathons.vue'
import Shop from '../pages/Shop.vue'
import MemorialServiceLeads from '../pages/MemorialServiceLeads.vue'
import AdminMemorialLeads from '../pages/AdminMemorialLeads.vue'
import MemorialPage from '../pages/MemorialPage.vue'
const router=createRouter({history:createWebHistory(),routes:[
 {path:'/',component:Welcome}, {path:'/login',component:Auth},{path:'/register',component:Auth},
 {path:'/dashboard',component:Pets,meta:{auth:true}},{path:'/pets',component:Pets,meta:{auth:true}},
 {path:'/pets/new',component:PetEditor,meta:{auth:true}},
 {path:'/pets/:id',component:()=>import('../pages/PetDetail.vue'),meta:{auth:true}},
 {path:'/pets/:id/:section',component:()=>import('../pages/PetDetail.vue'),meta:{auth:true}},
 {path:'/pets/:petId/memorial',component:MemorialPage,meta:{auth:true}},
 {path:'/memorials/share/:token',component:MemorialPage},
 {path:'/memorials/manage/:managePageId',component:MemorialPage,meta:{auth:true}},
 {path:'/memorials/:pageId',component:MemorialPage},
 {path:'/profile',component:()=>import('../pages/Profile.vue'),meta:{auth:true}},
 {path:'/me',redirect:'/profile'},
 {path:'/challenges',component:Challenges},
 {path:'/pageants',component:Pageants},
 {path:'/honors',component:HonorWall},
 {path:'/marathons',component:Marathons},
 {path:'/shop',component:Shop,meta:{auth:true}},
 {path:'/memorial-service',component:MemorialServiceLeads,meta:{auth:true}},
 {path:'/admin/memorial-leads',component:AdminMemorialLeads,meta:{auth:true,admin:true}},
 {path:'/share/challenges/:id',component:ChallengeDetail},
 {path:'/pageants/:id',component:ChallengeDetail},
 {path:'/challenges/:id',component:ChallengeDetail},
 {path:'/admin',component:Admin,meta:{auth:true,admin:true}},
 {path:'/:pathMatch(.*)*',redirect:'/dashboard'}]})
router.beforeEach(async to=>{const session=useSession();if(!session.loaded)await session.refresh();if(to.meta.auth&&!session.user)return '/login';if(to.path==='/memorial-service'){try{const response=await fetch('/api/site-config');if(!response.ok)return '/';const config=await response.json();if(!config?.features?.memorial)return '/'}catch{return '/'}}})
export default router