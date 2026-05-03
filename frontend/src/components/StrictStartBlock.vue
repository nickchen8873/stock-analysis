<script setup lang="ts">
import { useScreenerStore } from '../stores/screener'

const store = useScreenerStore()
</script>

<template>
  <section class="rounded-lg bg-white p-5 shadow-sm">
    <div class="flex items-baseline justify-between">
      <h2 class="text-lg font-semibold">嚴謹啟動條件</h2>
      <span class="text-xs text-slate-500">spec 7.2 / 8.1 / 8.2</span>
    </div>
    <p class="mt-1 text-sm text-slate-600">
      五個啟動條件中至少命中 N 個才通過；可勾選哪些條件要評估。
    </p>

    <label class="mt-3 inline-flex items-center gap-2">
      <input type="checkbox" v-model="store.config.strict_start.enabled" class="h-4 w-4" />
      <span class="font-medium">啟用嚴謹啟動</span>
    </label>

    <fieldset
      class="mt-4 space-y-2"
      :disabled="!store.config.strict_start.enabled"
      :class="{ 'opacity-50': !store.config.strict_start.enabled }"
    >
      <label class="flex items-center gap-2">
        <input type="checkbox" v-model="store.config.strict_start.conditions.golden_cross" class="h-4 w-4" />
        <span>最近 10 日內 MA20 黃金交叉 MA60</span>
      </label>
      <label class="flex items-center gap-2">
        <input type="checkbox" v-model="store.config.strict_start.conditions.high_breakout" class="h-4 w-4" />
        <span>63 日新高 或 接近 52 週高點 ≥ 90%</span>
      </label>
      <label class="flex items-center gap-2">
        <input type="checkbox" v-model="store.config.strict_start.conditions.adx_rising" class="h-4 w-4" />
        <span>ADX ≥ 20 且上升</span>
      </label>
      <label class="flex items-center gap-2">
        <input type="checkbox" v-model="store.config.strict_start.conditions.rvol" class="h-4 w-4" />
        <span>RVOL ≥ 1.3</span>
      </label>
      <label class="flex items-center gap-2">
        <input type="checkbox" v-model="store.config.strict_start.conditions.macd_cross" class="h-4 w-4" />
        <span>MACD 最近 10 日內上穿 signal</span>
      </label>

      <div class="mt-4 flex flex-wrap items-center gap-3">
        <label class="flex items-center gap-2">
          <span class="text-sm font-medium">最少命中</span>
          <input
            type="number"
            min="0"
            :max="store.enabledStrictCount"
            :disabled="store.enabledStrictCount === 0"
            v-model.number="store.config.strict_start.min_hit_count"
            class="w-20 rounded border border-slate-300 px-2 py-1"
          />
          <span class="text-sm">項</span>
        </label>
        <span class="text-sm text-slate-500">
          目前已啟用 <strong class="text-slate-800">{{ store.enabledStrictCount }}</strong> 項
        </span>
        <span
          v-if="store.config.strict_start.enabled && store.enabledStrictCount === 0"
          class="text-sm text-red-600"
        >
          ※ 全部沒勾，無法當作嚴謹啟動，結果會是 0 檔
        </span>
      </div>
    </fieldset>
  </section>
</template>
