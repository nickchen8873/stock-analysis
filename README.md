# 台股「一季向上」選股網站 v2

依 `docs/spec.md` 實作，分前後端 monorepo。

## 啟動 PostgreSQL

```bash
docker compose up -d
```

預設帳密：`stock / stock`，DB：`stock_analysis`，Port：`5432`。

## 後端

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# *nix:    source .venv/bin/activate
pip install -e ".[dev]"

# 設定 .env（從根目錄 .env.example 複製到 backend/.env）
cp ../.env.example .env

# 套用 migration
alembic upgrade head

# 啟動 API（之後）
uvicorn app.main:app --reload
```

健康檢查：<http://localhost:8000/healthz>

## 前端

```bash
cd frontend
npm install
npm run dev
```

開瀏覽器 <http://localhost:5300>。Vite dev server 會把 `/api/*` 代理到後端 `http://localhost:8000`，所以前端只需要 `npm run dev`，不用設環境變數。

> **為什麼不是 Vite 預設的 5173？** Windows 上 Hyper-V / Docker / WSL2 常會動態保留一段 TCP port，剛好包到 5173；我們改用 5300 避開。若 5300 在你機器上也被保留（會出現 `EACCES`），跑 `netsh interface ipv4 show excludedportrange protocol=tcp` 找空檔，改 `frontend/vite.config.ts` 的 `port` 與 `backend/app/main.py` 的 CORS 即可。

> 前提：後端 `uvicorn` 已啟動。

## 模組進度

- [x] M1：DB schema（stocks / daily_prices / technical_indicators）+ 開發環境
- [x] M2：技術指標計算
- [x] M3：篩選 API（POST /api/screener/run、GET/POST /api/presets）
- [x] M4：前端 UI + Preset
- [x] M5：匯入 / 重算腳本 + spec 12 驗收
- [x] M6：TWSE / TPEx EOD 抓取

## 常用腳本（從 `backend/` 跑）

```bash
# 抓 TWSE + TPEx 真實資料（單日，含技術指標重算）
python -m scripts.fetch_eod                              # 今天
python -m scripts.fetch_eod --date 2026-04-30
python -m scripts.fetch_eod --start-date 2025-04-01 --end-date 2026-04-30   # backfill
python -m scripts.fetch_eod --twse-only --no-recompute   # 只抓 TWSE，不重算

# 從 CSV 匯入真資料（symbol, trade_date, open/high/low/close/volume…）
python -m scripts.import_prices path/to/data.csv

# 重新計算技術指標（單檔或全部）
python -m scripts.compute_indicators
python -m scripts.compute_indicators --symbol 2330

# 灌 10 檔合成股票 × 400 天（離線/沒網路時 demo 用）
python -m scripts.seed_demo --clear

# 跑 spec 第十二節驗收（資料層 / 指標層 / 篩選層）
python -m scripts.verify

# 跑單元測試
pytest
```

### TWSE / TPEx 資料源細節

- **TWSE**: `https://www.twse.com.tw/exchangeReport/MI_INDEX`（每日全市場收盤行情）
- **TPEx**: `https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes`
- 篩選範圍：4 位數純數字代號（共同股、TDR、4 碼 ETF）；5/6 碼的權證、債券型 ETF、特別股自動排除
- 同日內 TWSE 與 TPEx **平行抓取**（≈ 4× 加速 vs 串行）
- Python 3.13 對 X.509 strict 檢查太嚴格（TWSE 中間 CA 缺 SKI 擴充欄位），fetch_eod
  自動關掉 `VERIFY_X509_STRICT` 但仍驗證憑證鏈

### EOD 排程（spec 11）— Windows 工作排程器

從 PowerShell 跑一次 installer，會註冊兩個 daily task：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\scripts\setup_schedule.ps1
```

| 工作名稱 | 時間 | 用途 |
|---|---|---|
| `Stock EOD 1600 main` | 每日 16:00 | 主抓取（spec 11 主 job） |
| `Stock EOD 2000 backup` | 每日 20:00 | 補抓（spec 11 補抓 job） |

兩個 task 都跑 `run_eod.ps1`，內部呼叫 `python -m scripts.fetch_eod` —— 抓今天 + 增量 recompute（~1 分鐘以內）。
Log 寫到 `logs/eod_YYYY-MM-DD.log`，每天一個檔。

**前提**：Docker Postgres (`stock_analysis_pg`) 在 task 觸發時必須是啟動狀態。建議把 Docker Desktop 設為開機自啟。

驗證安裝：
```powershell
schtasks /query /tn "Stock EOD 1600 main"
schtasks /query /tn "Stock EOD 2000 backup"
```

手動觸發測試：
```powershell
schtasks /run /tn "Stock EOD 1600 main"
```

移除：
```powershell
schtasks /delete /tn "Stock EOD 1600 main" /f
schtasks /delete /tn "Stock EOD 2000 backup" /f
```

---

### 手動跑 EOD（不用排程）

```bash
python -m scripts.fetch_eod   # 預設 = 今天，並增量重算指標
```

## 結構

```
backend/   FastAPI + SQLAlchemy + Alembic
frontend/  Vue 3 + TS + Vite + Tailwind + Pinia
docs/      規格
```
