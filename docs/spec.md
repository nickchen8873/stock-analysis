# 任務：實作台股「一季向上」選股網站 v2

你現在在一個本地專案 repo 中工作。請先閱讀現有程式碼、資料夾結構與設定檔，再依照以下規格實作或重構成一個可運作的 v2 版本。若現有實作與以下規格衝突，以以下規格為準。

---

## 一、專案目標

建立一個可本地維護、可回測、可調參、可持續擴充的台股技術選股網站。

核心目標：
1. **寬鬆動能掃描**：每天都能篩出一些可觀察標的。
2. **嚴謹啟動**：條件較嚴，但不至於永遠 0 檔。
3. 未來可擴充：
   - 歷史回測
   - 自訂 preset
   - 指標解釋頁
   - 多策略共存

---

## 二、設計原則

1. 資料自己算，不依賴外部技術指標 API。
2. Preset 只是預設值，不是硬鎖。
3. 條件邏輯要可視化，AND / OR 必須在 UI 中明確呈現。
4. 後端負責驗證、計算、查詢、回傳結果。
5. 前端負責顯示與輸入。
6. 所有條件都要能在 JSON 裡明確表達。
7. 使用者套用 preset 後，仍可手動修改。
8. 必須有防呆，避免條件邏輯矛盾。

---

## 三、技術棧

### 前端
- Vue 3
- TypeScript
- Vite
- Tailwind CSS
- Pinia
- Vue Router

### 後端
- Python 3.11+
- FastAPI
- Pydantic
- SQLAlchemy 2.x
- Alembic
- pandas / numpy
- ta 或自行實作技術指標
- APScheduler 或 cron job

### 資料庫
- PostgreSQL

### 部署
- 本地開發：Docker Compose
- 正式：單機 VM / NAS / VPS

---

## 四、資料模型

請建立並使用以下資料表。

### 4.1 `stocks`
股票基本資料。

欄位：
- `id` (PK)
- `symbol`
- `name_zh`
- `market` (`TWSE` / `TPEx`)
- `industry`（可空）
- `first_listed_date`（可空）
- `is_active`
- `created_at`
- `updated_at`

### 4.2 `daily_prices`
每日行情。

欄位：
- `id` (PK)
- `stock_id` (FK → stocks.id)
- `trade_date`
- `open_px`
- `high_px`
- `low_px`
- `close_px`
- `adj_close_px`
- `volume`
- `turnover_twd`
- `is_limit_up`
- `is_limit_down`

唯一鍵：
- `(stock_id, trade_date)`

### 4.3 `technical_indicators`
每日技術指標快照。

欄位：
- `id` (PK)
- `stock_id` (FK)
- `trade_date`
- `sma20`
- `sma60`
- `sma200`
- `sma20_slope`
- `sma60_slope`
- `sma200_slope`
- `avg_volume20`
- `avg_volume50`
- `avg_turnover50`
- `rvol20`
- `adx14`
- `adx14_slope`
- `macd`
- `macd_signal`
- `macd_hist`
- `high_52w`
- `is_n_day_high_63`
- `ma20_above_60`
- `ma60_above_200`
- `ma20_cross_60_recent_days`
- `macd_cross_signal_recent_days`

唯一鍵：
- `(stock_id, trade_date)`

---

## 五、指標計算規格

### 5.1 SMA
- `sma20`：最近 20 個交易日收盤價平均
- `sma60`：最近 60 個交易日收盤價平均
- `sma200`：最近 200 個交易日收盤價平均

### 5.2 斜率
- `sma60_slope > 0` 代表季線上彎
- 建議公式：`(today_sma60 - sma60_n_days_ago) / n`

### 5.3 RVOL
- `rvol20 = 今日成交量 / 20 日平均成交量`

### 5.4 ADX
- 以標準 14 日 ADX 計算
- `adx14_slope` 為 ADX 的變化方向

### 5.5 MACD
- 標準 12 / 26 / 9
- `macd_hist = macd - macd_signal`

### 5.6 52 週高點
- `high_52w = 最近 252 個交易日的最高收盤價`
- 統一定義為「收盤高點」，不要混成日內最高價

### 5.7 黃金交叉 / MACD 交叉最近天數
- `ma20_cross_60_recent_days`
  - `0`：當天發生 20MA 上穿 60MA
  - `n`：n 天前發生
  - `NULL`：追蹤區間內未發生
- `macd_cross_signal_recent_days`
  - `0`：當天 MACD 上穿 signal
  - `n`：n 天前發生
  - `NULL`：追蹤區間內未發生

---

## 六、篩選配置 JSON

請建立一個乾淨、可序列化、可前後端共用的 JSON schema。

```json
{
  "universe": {
    "markets": ["TWSE", "TPEx"],
    "min_close": 10,
    "max_close": null,
    "min_avg_volume20": 100000,
    "min_avg_turnover50": 10000000,
    "exclude_disposition": true,
    "exclude_full_delivery": true
  },
  "trend": {
    "close_above_sma60": true,
    "sma60_slope_positive": true,
    "bull_alignment_required": true
  },
  "momentum": {
    "mode": "or",
    "rvol_min": 1.2,
    "macd_cross_recent_days": 10
  },
  "strict_start": {
    "enabled": true,
    "min_hit_count": 2,
    "conditions": {
      "golden_cross": true,
      "high_breakout": true,
      "adx_rising": true,
      "rvol": true,
      "macd_cross": true
    }
  },
  "market_regime": {
    "use_200dma_filter": false,
    "use_10month_ma_filter": false
  },
  "data_policy": {
    "use_adjusted_close": true,
    "missing_method": "ffill"
  }
}

---

## 七、Preset 定義
### 7.1 寬鬆動能掃描

目的：每天至少找得到一些標的。

預設條件：

min_close = 5
min_avg_volume20 = 500000
min_avg_turnover50 = 10000000
close_above_sma60 = true
sma60_slope_positive = true
bull_alignment_required = false
momentum.mode = "or"
rvol_min = 1.2
macd_cross_recent_days = 10
strict_start.enabled = false

動能條件：

rvol20 >= 1.2
或 macd_cross_signal_recent_days <= 10

### 7.2 嚴謹啟動

目的：偏嚴格，但仍要偶爾有結果。

必備條件：

close >= 10
avg_volume20 >= 1_000_000
avg_turnover50 >= 50_000_000
close > sma60
sma60_slope > 0
ma20_above_60 = true
ma60_above_200 = true

啟動條件（五選）：

最近 10 日內 MA20 黃金交叉 MA60
63 日新高 或 接近 52 週高點 ≥ 90%
ADX ≥ 20 且上升
RVOL ≥ 1.3
MACD 最近 10 日內上穿 signal

規則：

只有當命中數 >= min_hit_count 才通過
min_hit_count 預設為 2

---

## 八、防呆規格
### 8.1 啟動條件全沒勾
若 strict_start.conditions 全部為 false：
前端應禁用 min_hit_count
或自動設為 0
後端不可把這種組合當作嚴謹啟動

### 8.2 min_hit_count > enabled_count
前端要 clamp
後端也要再 clamp 一次
min_hit_count = min(min_hit_count, enabled_count)

### 8.3 動能模式
momentum.mode 只能是：
"and"
"or"

### 8.4 空值處理
NULL / NaN 一律視為不符合條件
但不要讓它造成整體查詢爆掉

---

## 九、前端 UI 規格
### 9.1 頁面結構

從上到下：

嚴謹啟動條件區塊
市場與標的的範圍
個股趨勢結構
啟動觸發
量能確認
趨勢強度與動能
進場不過度延伸
結果區

### 9.2 嚴謹啟動條件區塊

內容：

五個 checkbox
一個「最少命中幾項」數字輸入
顯示目前已啟用條件數
顯示規則說明文字

### 9.3 動能模式 UI

在「趨勢強度與動能」區塊中加上：

動能條件組合方式：
AND
OR

說明文字：

AND：RVOL 與 MACD 都要成立
OR：RVOL 或 MACD 任一成立即可

### 9.4 Preset 行為
點選寬鬆動能掃描：momentum.mode = "or"
點選嚴謹啟動：五個啟動條件全勾選，min_hit_count = 2
手動修改條件：UI 顯示為已自訂，preset 不應再鎖死欄位

---

## 十、後端 API
### 10.1 POST /api/screener/run

Request：

{
  "config": { ...v2 JSON... },
  "as_of": "2025-11-26"
}

Response：

{
  "as_of": "2025-11-26",
  "count": 42,
  "items": [
    {
      "symbol": "2330",
      "name": "台積電",
      "market": "TWSE",
      "close": 1100,
      "sma20": 1080,
      "sma60": 1050,
      "sma200": 980,
      "rvol20": 1.34,
      "adx14": 27.2,
      "macd_cross_signal_recent_days": 4,
      "ma20_cross_60_recent_days": null,
      "flags": {
        "strict_start_hit_count": 3,
        "is_n_day_high_63": true,
        "near_52w_high": true
      }
    }
  ]
}

### 10.2 GET /api/presets

回傳預設 preset 與使用者自訂 preset。

### 10.3 POST /api/presets

儲存目前 config 成 preset。

### 10.4 POST /api/backtest/run（後續）

回傳回測指標：

CAGR
MDD
Sharpe
Trades
Win rate

---

## 十一、EOD 資料更新流程

每天收盤後：

抓 daily_prices
更新 / 重算 technical_indicators
確認所有 active 股票都有當日一筆技術指標
不允許出現：
某些股票停在前一天
幽靈 stock_id
當日指標缺一大截

建議排程：

主 job：16:00 台北時間
補抓 job：20:00 台北時間

---

## 十二、驗收標準

### 12.1 資料層

每檔 active 股票在最新交易日都有一筆 daily_prices 與 technical_indicators
technical_indicators.stock_id 全都能對到 stocks.id
不應有測試殘留 stock_id

### 12.2 指標層
macd_hist ≈ macd - macd_signal
ma20_above_60 = (sma20 > sma60)
ma60_above_200 = (sma60 > sma200)
rvol20 >= 0
adx14 在合理範圍內

### 12.3 篩選層
寬鬆動能掃描：平常日應能篩出一批股票
嚴謹啟動：不要求天天有，但不能永遠 0 檔
動能模式 AND / OR 必須可在 UI 上修改，且會反映到後端

### 12.4 UI 層
Preset 可套用
Preset 可手動覆蓋
最少命中數有防呆
沒勾條件時不應允許不合理輸入

---

## 十三、實作順序

請照這個順序實作：

建立資料表與 migration
實作 daily_prices 匯入
實作 technical_indicators 計算 job
實作 POST /api/screener/run
建立前端篩選 UI
建立 preset 邏輯
加入 AND / OR 與嚴謹啟動防呆
補測試與驗證腳本

---

## 十四、交付要求

### 需要交付的內容
可運行的前後端 MVP
資料庫 schema / migrations
技術指標計算腳本
篩選 API
前端完整 UI
preset 切換
防呆邏輯
基本測試或驗證腳本
README 與啟動說明
不要做的事
不要把 preset 邏輯寫死在 UI 裡
不要讓前端與後端各自維護不同的條件定義
不要先做太多抽象層
不要先做回測全功能，除非核心篩選先完成

---

## 十五、輸出格式要求

請你：
先讀現有 repo
列出你會修改的檔案
先實作資料層與 API
再實作前端
每完成一個重要模組就說明測試結果
若遇到不確定的地方，先採用最簡單、最穩定的實作