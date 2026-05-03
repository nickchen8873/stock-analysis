<script setup lang="ts">
import { useScreenerStore } from '../stores/screener'

const store = useScreenerStore()
</script>

<template>
  <section class="rounded-lg bg-white p-5 shadow-sm">
    <h2 class="text-lg font-semibold">個股趨勢結構</h2>
    <div class="mt-3 space-y-2">
      <label class="flex items-center gap-2">
        <input type="checkbox" class="h-4 w-4" v-model="store.config.trend.close_above_sma60" />
        <span>收盤 &gt; 60 日均線</span>
      </label>
      <label class="flex items-center gap-2">
        <input type="checkbox" class="h-4 w-4" v-model="store.config.trend.sma60_slope_positive" />
        <span>60 日均線斜率為正（季線上彎）</span>
      </label>
      <label class="flex items-center gap-2">
        <input type="checkbox" class="h-4 w-4" v-model="store.config.trend.bull_alignment_required" />
        <span>多頭排列：20MA &gt; 60MA &gt; 200MA</span>
      </label>
    </div>
  </section>
</template>
