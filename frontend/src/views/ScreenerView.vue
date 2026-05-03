<script setup lang="ts">
import { onMounted } from 'vue'
import { useScreenerStore } from '../stores/screener'
import PresetBar from '../components/PresetBar.vue'
import StrictStartBlock from '../components/StrictStartBlock.vue'
import UniverseBlock from '../components/UniverseBlock.vue'
import TrendBlock from '../components/TrendBlock.vue'
import MomentumBlock from '../components/MomentumBlock.vue'
import MarketRegimeBlock from '../components/MarketRegimeBlock.vue'
import ResultsTable from '../components/ResultsTable.vue'

const store = useScreenerStore()
onMounted(() => store.loadPresets())
</script>

<template>
  <div class="min-h-screen bg-slate-50 text-slate-900">
    <header class="border-b bg-white">
      <div class="mx-auto max-w-6xl px-6 py-4">
        <h1 class="text-xl font-semibold">台股「一季向上」選股 v2</h1>
        <PresetBar class="mt-3" />
      </div>
    </header>

    <main class="mx-auto max-w-6xl space-y-6 px-6 py-6">
      <StrictStartBlock />
      <UniverseBlock />
      <TrendBlock />
      <MomentumBlock />
      <MarketRegimeBlock />

      <div class="flex items-center gap-3">
        <button
          class="rounded bg-blue-600 px-4 py-2 font-medium text-white shadow-sm hover:bg-blue-700 disabled:opacity-50"
          :disabled="store.loading"
          @click="store.run()"
        >
          {{ store.loading ? '執行中…' : '執行篩選' }}
        </button>
        <span v-if="store.error" class="text-sm text-red-600">{{ store.error }}</span>
      </div>

      <ResultsTable />
    </main>
  </div>
</template>
