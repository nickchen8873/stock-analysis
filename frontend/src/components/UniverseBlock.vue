<script setup lang="ts">
import { useScreenerStore } from '../stores/screener'

const store = useScreenerStore()

function toggleMarket(m: string) {
  const arr = store.config.universe.markets
  const i = arr.indexOf(m)
  if (i >= 0) arr.splice(i, 1)
  else arr.push(m)
}

function setNullable(key: 'min_close' | 'max_close' | 'min_avg_volume20' | 'min_avg_turnover50', e: Event) {
  const v = (e.target as HTMLInputElement).value
  store.config.universe[key] = v === '' ? null : Number(v)
}
</script>

<template>
  <section class="rounded-lg bg-white p-5 shadow-sm">
    <h2 class="text-lg font-semibold">市場與標的範圍</h2>

    <div class="mt-3">
      <span class="text-sm font-medium">市場</span>
      <div class="mt-1 flex gap-4">
        <label class="flex items-center gap-2">
          <input
            type="checkbox"
            class="h-4 w-4"
            :checked="store.config.universe.markets.includes('TWSE')"
            @change="toggleMarket('TWSE')"
          />
          <span>TWSE 上市</span>
        </label>
        <label class="flex items-center gap-2">
          <input
            type="checkbox"
            class="h-4 w-4"
            :checked="store.config.universe.markets.includes('TPEx')"
            @change="toggleMarket('TPEx')"
          />
          <span>TPEx 上櫃</span>
        </label>
      </div>
    </div>

    <div class="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
      <label class="flex flex-col gap-1">
        <span class="text-sm font-medium">最低收盤價</span>
        <input
          type="number"
          step="any"
          :value="store.config.universe.min_close ?? ''"
          @input="setNullable('min_close', $event)"
          class="rounded border border-slate-300 px-2 py-1"
        />
      </label>
      <label class="flex flex-col gap-1">
        <span class="text-sm font-medium">最高收盤價</span>
        <input
          type="number"
          step="any"
          :value="store.config.universe.max_close ?? ''"
          @input="setNullable('max_close', $event)"
          class="rounded border border-slate-300 px-2 py-1"
        />
      </label>
      <label class="flex flex-col gap-1">
        <span class="text-sm font-medium">20 日均量下限（股）</span>
        <input
          type="number"
          step="any"
          :value="store.config.universe.min_avg_volume20 ?? ''"
          @input="setNullable('min_avg_volume20', $event)"
          class="rounded border border-slate-300 px-2 py-1"
        />
      </label>
      <label class="flex flex-col gap-1">
        <span class="text-sm font-medium">50 日均額下限（元）</span>
        <input
          type="number"
          step="any"
          :value="store.config.universe.min_avg_turnover50 ?? ''"
          @input="setNullable('min_avg_turnover50', $event)"
          class="rounded border border-slate-300 px-2 py-1"
        />
      </label>
    </div>

    <div class="mt-4 flex flex-col gap-2">
      <label class="flex items-center gap-2">
        <input type="checkbox" class="h-4 w-4" v-model="store.config.universe.exclude_disposition" />
        <span>排除處置股</span>
        <span class="text-xs text-slate-400">（尚未接資料來源，目前無作用）</span>
      </label>
      <label class="flex items-center gap-2">
        <input type="checkbox" class="h-4 w-4" v-model="store.config.universe.exclude_full_delivery" />
        <span>排除全額交割股</span>
        <span class="text-xs text-slate-400">（尚未接資料來源，目前無作用）</span>
      </label>
    </div>
  </section>
</template>
