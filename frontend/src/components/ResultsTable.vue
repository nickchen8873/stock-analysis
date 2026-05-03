<script setup lang="ts">
import { useScreenerStore } from '../stores/screener'

const store = useScreenerStore()

function fmt(n: number | null, digits = 2): string {
  return n === null || n === undefined ? '—' : n.toFixed(digits)
}

function fmtInt(n: number | null): string {
  return n === null || n === undefined ? '—' : String(n)
}

function tri(b: boolean | null): string {
  return b === null || b === undefined ? '—' : b ? '是' : '否'
}
</script>

<template>
  <section class="rounded-lg bg-white shadow-sm">
    <header class="flex items-center justify-between border-b border-slate-200 px-5 py-3">
      <h2 class="text-lg font-semibold">結果</h2>
      <div class="text-sm text-slate-500">
        <span v-if="store.loading">執行中…</span>
        <span v-else-if="store.result">
          {{ store.result.count }} 檔｜as_of:
          <span class="font-mono">{{ store.result.as_of ?? '無資料' }}</span>
        </span>
        <span v-else>尚未執行</span>
      </div>
    </header>

    <div v-if="store.result && store.result.items.length > 0" class="overflow-x-auto">
      <table class="min-w-full divide-y divide-slate-200 text-sm">
        <thead class="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th class="px-3 py-2 text-left">代號</th>
            <th class="px-3 py-2 text-left">名稱</th>
            <th class="px-3 py-2 text-left">市場</th>
            <th class="px-3 py-2 text-right">收盤</th>
            <th class="px-3 py-2 text-right">20MA</th>
            <th class="px-3 py-2 text-right">60MA</th>
            <th class="px-3 py-2 text-right">200MA</th>
            <th class="px-3 py-2 text-right">RVOL</th>
            <th class="px-3 py-2 text-right">ADX</th>
            <th class="px-3 py-2 text-right">MACD↑(d)</th>
            <th class="px-3 py-2 text-right">20×60↑(d)</th>
            <th class="px-3 py-2 text-right">命中</th>
            <th class="px-3 py-2 text-center">63 日新高</th>
            <th class="px-3 py-2 text-center">近 52w</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <tr
            v-for="item in store.result.items"
            :key="item.symbol"
            class="hover:bg-slate-50"
          >
            <td class="px-3 py-2 font-mono">{{ item.symbol }}</td>
            <td class="px-3 py-2">{{ item.name }}</td>
            <td class="px-3 py-2 text-xs text-slate-500">{{ item.market }}</td>
            <td class="px-3 py-2 text-right">{{ fmt(item.close) }}</td>
            <td class="px-3 py-2 text-right">{{ fmt(item.sma20) }}</td>
            <td class="px-3 py-2 text-right">{{ fmt(item.sma60) }}</td>
            <td class="px-3 py-2 text-right">{{ fmt(item.sma200) }}</td>
            <td class="px-3 py-2 text-right">{{ fmt(item.rvol20) }}</td>
            <td class="px-3 py-2 text-right">{{ fmt(item.adx14, 1) }}</td>
            <td class="px-3 py-2 text-right">{{ fmtInt(item.macd_cross_signal_recent_days) }}</td>
            <td class="px-3 py-2 text-right">{{ fmtInt(item.ma20_cross_60_recent_days) }}</td>
            <td class="px-3 py-2 text-right font-semibold">
              {{ item.flags.strict_start_hit_count }}
            </td>
            <td class="px-3 py-2 text-center">{{ tri(item.flags.is_n_day_high_63) }}</td>
            <td class="px-3 py-2 text-center">{{ tri(item.flags.near_52w_high) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-else class="px-5 py-8 text-center text-sm text-slate-500">
      <span v-if="store.result && store.result.count === 0">沒有符合條件的標的</span>
      <span v-else>點上方「執行篩選」按鈕</span>
    </div>
  </section>
</template>
