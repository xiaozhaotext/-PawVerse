import {defineStore} from 'pinia'
import {api} from '../api/client.mjs'
export const useSession=defineStore('session',{state:()=>({user:null as any,loaded:false}),actions:{async refresh(){try{this.user=await api('/auth/me')}catch{this.user=null}this.loaded=true},async logout(){await api('/auth/logout',{method:'POST'});this.user=null}}})
