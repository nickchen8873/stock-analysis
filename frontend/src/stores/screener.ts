import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import * as api from '../api'
import { defaultConfig, type PresetSummary, type ScreenerConfig, type ScreenerResult } from '../types'

export const useScreenerStore = defineStore('screener', () => {
  const config = ref<ScreenerConfig>(defaultConfig())
  const presets = ref<PresetSummary[]>([])
  const activePresetKey = ref<string | null>(null)
  const isCustomized = ref(false)
  const result = ref<ScreenerResult | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  let baseSnapshot = ''

  // Spec 9.4: applying a preset replaces config; manual edit afterwards
  // marks the config as "已自訂" but does not lock fields.
  function applyPreset(key: string) {
    const p = presets.value.find((p) => p.key === key)
    if (!p) return
    config.value = JSON.parse(JSON.stringify(p.config))
    baseSnapshot = JSON.stringify(p.config)
    activePresetKey.value = key
    isCustomized.value = false
  }

  watch(
    config,
    (cur) => {
      if (activePresetKey.value && baseSnapshot) {
        isCustomized.value = JSON.stringify(cur) !== baseSnapshot
      }
    },
    { deep: true },
  )

  // Spec 8.1 / 8.2 防呆: clamp min_hit_count to enabled count whenever
  // the enabled set shrinks below it.
  const enabledStrictCount = computed(() => {
    const c = config.value.strict_start.conditions
    return [c.golden_cross, c.high_breakout, c.adx_rising, c.rvol, c.macd_cross].filter(Boolean)
      .length
  })

  // Fire on either enabled-count drop OR direct edit of the number field.
  watch(
    [enabledStrictCount, () => config.value.strict_start.min_hit_count],
    ([cap, n]) => {
      const ss = config.value.strict_start
      if (Number.isNaN(n) || n < 0) ss.min_hit_count = 0
      else if (n > cap) ss.min_hit_count = cap
    },
  )

  async function loadPresets() {
    try {
      presets.value = await api.getPresets()
      if (presets.value.length > 0 && activePresetKey.value === null) {
        // Default to 寬鬆動能掃描 on first load.
        applyPreset('loose_momentum')
      }
    } catch (e) {
      error.value = (e as Error).message
    }
  }

  async function run() {
    loading.value = true
    error.value = null
    try {
      result.value = await api.runScreener({ config: config.value, as_of: null })
    } catch (e) {
      error.value = (e as Error).message
    } finally {
      loading.value = false
    }
  }

  return {
    config,
    presets,
    activePresetKey,
    isCustomized,
    result,
    loading,
    error,
    enabledStrictCount,
    applyPreset,
    loadPresets,
    run,
  }
})
