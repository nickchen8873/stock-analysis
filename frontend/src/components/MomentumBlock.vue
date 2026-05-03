<script setup lang="ts">
import { useScreenerStore } from '../stores/screener'

const store = useScreenerStore()
</script>

<template>
  <section class="rounded-lg bg-white p-5 shadow-sm">
    <h2 class="text-lg font-semibold">趨勢強度與動能</h2>

    <div class="mt-3">
      <span class="text-sm font-medium">動能條件組合方式</span>
      <div class="mt-2 flex gap-6">
        <label class="flex items-center gap-2">
          <input
            type="radio"
            name="momentum-mode"
            value="and"
            v-model="store.config.momentum.mode"
            class="h-4 w-4"
          />
          <span>AND</span>
        </label>
        <label class="flex items-center gap-2">
          <input
            type="radio"
            name="momentum-mode"
            value="or"
            v-model="store.config.momentum.mode"
            class="h-4 w-4"
          />
          <span>OR</span>
        </label>
      </div>
      <p class="mt-2 text-sm text-slate-500">
        <strong>AND</strong>：RVOL 與 MACD 都要成立<br />
        <strong>OR</strong>：RVOL 或 MACD 任一成立即可
      </p>
    </div>

    <div class="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
      <label class="flex flex-col gap-1">
        <span class="text-sm font-medium">RVOL 下限</span>
        <input
          type="number"
          step="0.1"
          v-model.number="store.config.momentum.rvol_min"
          class="rounded border border-slate-300 px-2 py-1"
        />
      </label>
      <label class="flex flex-col gap-1">
        <span class="text-sm font-medium">MACD 上穿 signal 後日數 ≤</span>
        <input
          type="number"
          min="0"
          v-model.number="store.config.momentum.macd_cross_recent_days"
          class="rounded border border-slate-300 px-2 py-1"
        />
      </label>
    </div>
  </section>
</template>
