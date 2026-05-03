<script setup lang="ts">
import { useScreenerStore } from '../stores/screener'

const store = useScreenerStore()
</script>

<template>
  <div class="flex flex-wrap items-center gap-2">
    <span class="text-sm font-medium text-slate-700">Preset：</span>
    <button
      v-for="p in store.presets"
      :key="p.key"
      class="rounded px-3 py-1 text-sm transition"
      :class="
        store.activePresetKey === p.key && !store.isCustomized
          ? 'bg-blue-600 text-white shadow-sm'
          : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
      "
      :title="p.description"
      @click="store.applyPreset(p.key)"
    >
      {{ p.name }}
    </button>
    <span
      v-if="store.activePresetKey && store.isCustomized"
      class="ml-2 rounded bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800"
      title="已從 preset 改動，可繼續編輯"
    >
      已自訂
    </span>
  </div>
</template>
