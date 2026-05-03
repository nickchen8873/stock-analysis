<script setup lang="ts">
import { useScreenerStore } from '../stores/screener'

const store = useScreenerStore()
</script>

<template>
  <section class="rounded-lg bg-white p-5 shadow-sm">
    <h2 class="text-lg font-semibold">市場大盤環境</h2>
    <p class="mt-1 text-xs text-slate-400">尚未接大盤指數資料，目前兩個開關無作用。</p>
    <div class="mt-3 space-y-2">
      <label class="flex items-center gap-2">
        <input type="checkbox" class="h-4 w-4" v-model="store.config.market_regime.use_200dma_filter" />
        <span>大盤 200 日均線過濾</span>
      </label>
      <label class="flex items-center gap-2">
        <input
          type="checkbox"
          class="h-4 w-4"
          v-model="store.config.market_regime.use_10month_ma_filter"
        />
        <span>大盤 10 月線過濾</span>
      </label>
    </div>
  </section>
</template>
