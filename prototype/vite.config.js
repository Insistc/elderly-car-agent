import {defineConfig} from 'vite';
import vue from '@vitejs/plugin-vue';
export default defineConfig({
  plugins:[vue()],
  server:{host:'127.0.0.1',proxy:{'^/api/':{target:'http://127.0.0.1:8000'}}},
  build:{
    rollupOptions:{
      output:{
        manualChunks(id){
          if(!id.includes('node_modules'))return;
          if(id.includes('/three/'))return 'three';
          if(id.includes('/echarts/')||id.includes('/zrender/'))return 'charts';
          if(id.includes('/element-plus/')||id.includes('/@element-plus/'))return 'element-plus';
          if(id.includes('/vue/')||id.includes('/@vue/'))return 'vue';
          return 'vendor';
        }
      }
    }
  }
});
