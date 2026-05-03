import { createRouter, createWebHistory } from 'vue-router'
import ScreenerView from './views/ScreenerView.vue'

export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'screener', component: ScreenerView },
  ],
})
