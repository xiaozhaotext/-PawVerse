import {defineConfig} from 'vite'
import vue from '@vitejs/plugin-vue'
export default defineConfig({plugins:[vue()],server:{proxy:{'/api':'http://127.0.0.1:8766'}},build:{rollupOptions:{input:{site:'index.html',operations:'admin.html'}},chunkSizeWarningLimit:800}})
