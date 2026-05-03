# 部署到 Lightsail Tokyo

從零到 https://quarupscan.com 上線的完整步驟。整個流程約 1 小時（含等 backfill）。

---

## 1. 開 AWS Lightsail instance

1. 登入 [Lightsail console](https://lightsail.aws.amazon.com/)，**Region = Tokyo (ap-northeast-1)**。
2. Create instance：
   - Platform: **Linux/Unix**
   - Blueprint: **OS Only → Ubuntu 24.04 LTS**
   - Plan: **$10/月（2 vCPU / 2 GB / 60 GB SSD）**
   - Name: `stock-analysis` 或隨便
3. Create.
4. 等 instance 進入 Running 狀態，記下 **public IPv4 address**（例如 `13.231.xxx.xxx`）。
5. 在 Lightsail networking tab 把它**設成 static IP**（免費；不然重開機 IP 會變）。
6. Networking → Firewall：確認 22 / 80 / 443 都開（預設只有 22 開）。
   - 加 `HTTP / TCP / 80`
   - 加 `HTTPS / TCP / 443`
   - 加 `HTTPS / UDP / 443`（HTTP/3）

---

## 2. 設 DNS

在 Cloudflare（或你買域名的地方）：

| Type | Name | Content | Proxy | TTL |
|---|---|---|---|---|
| A | `quarupscan.com` | `13.231.xxx.xxx`（你的 static IP） | 🟠 DNS only | Auto |
| A | `www` | `13.231.xxx.xxx` | 🟠 DNS only | Auto |

> **重要**：先把 Cloudflare proxy 關掉（橘色雲改成灰色），不然 Let's Encrypt 走 HTTP-01 challenge 會失敗。等拿到憑證、也設好 SSL=Full(strict) 後再開。

驗證 DNS 已生效（從你本機）：

```bash
dig +short quarupscan.com
# 應該回 13.231.xxx.xxx
```

DNS propagation 通常 1–5 分鐘，最久 24 小時。

---

## 3. SSH 進 VM

Lightsail 預設用內建 key，左上角頭像 → Account → SSH keys 下載你的 default key。改名 `lightsail.pem`，放到 `~/.ssh/`，權限：

```bash
chmod 600 ~/.ssh/lightsail.pem
```

連進去：

```bash
ssh -i ~/.ssh/lightsail.pem ubuntu@13.231.xxx.xxx
```

成功後你會在 `ubuntu@ip-xxx:~$` prompt。

---

## 4. 把專案傳上去

從**你本機**（不是 VM 上）跑：

```bash
# 在 D:\Project\stock-analysis
rsync -avz --delete \
  --exclude='.venv' --exclude='node_modules' --exclude='.tmp' \
  --exclude='__pycache__' --exclude='postgres_data' \
  --exclude='.git' --exclude='logs' \
  -e "ssh -i ~/.ssh/lightsail.pem" \
  ./ ubuntu@13.231.xxx.xxx:/home/ubuntu/stock-analysis/
```

> Windows 沒 rsync 的話：
> 1. `git push` 到一個 GitHub repo（公開或私有都可），VM 上 `git clone`
> 2. 或用 [WinSCP](https://winscp.net/) 拖檔案

進 VM 後把專案搬到 `/opt`：

```bash
ssh -i ~/.ssh/lightsail.pem ubuntu@13.231.xxx.xxx
sudo mv /home/ubuntu/stock-analysis /opt/
sudo chown -R ubuntu:ubuntu /opt/stock-analysis
cd /opt/stock-analysis
```

---

## 5. 跑首次 setup

```bash
sudo bash deploy/setup.sh
```

腳本會：
1. 設時區為 `Asia/Taipei`
2. 裝 Docker + compose
3. 開 ufw 防火牆
4. 自動產生 `.env`（含隨機 Postgres 密碼）
5. 在 node 容器裡 build 前端（`npm ci && npm run build`）
6. 拉 backend image + 起 postgres / backend / caddy
7. 跑 alembic migrations
8. 註冊 16:00 / 20:00 cron jobs

整個過程約 5–10 分鐘（網速取決）。

---

## 6. 看 Caddy 拿憑證

```bash
docker compose -f docker-compose.prod.yml logs -f caddy
```

正常會看到：

```
certificate obtained successfully
```

打開 <https://quarupscan.com> 應該看到 UI（沒資料，篩出 0 檔，預期）。

---

## 7. 首次 backfill（~30 分鐘）

```bash
cd /opt/stock-analysis
docker compose -f docker-compose.prod.yml exec -T backend \
  python -m scripts.fetch_eod \
  --start-date 2025-04-01 \
  --end-date $(date -I)
```

可以另開 SSH 看進度：

```bash
docker compose -f docker-compose.prod.yml logs -f backend
```

跑完做驗收：

```bash
docker compose -f docker-compose.prod.yml exec backend python -m scripts.verify
```

預期 `PASS：spec 12.1 / 12.2 / 12.3 全部通過`。

---

## 之後更新程式

本機改完 → push 或 rsync → VM 上跑：

```bash
cd /opt/stock-analysis
bash deploy/redeploy.sh
```

它會自動 rebuild 前後端、重起服務、套 migrations。

---

## 常用指令小抄

```bash
# 看所有服務狀態
docker compose -f docker-compose.prod.yml ps

# 看 log
docker compose -f docker-compose.prod.yml logs -f backend
docker compose -f docker-compose.prod.yml logs -f caddy

# 進 backend container debug
docker compose -f docker-compose.prod.yml exec backend bash

# 進 psql
docker compose -f docker-compose.prod.yml exec postgres \
  psql -U stock -d stock_analysis

# 手動跑 EOD
docker compose -f docker-compose.prod.yml exec backend \
  python -m scripts.fetch_eod

# 看 cron 是否設好
crontab -l

# 看 EOD log
tail -f /var/log/stock-eod/eod.log
```

---

## 故障排除

### Caddy 一直拿不到憑證

1. `dig +short quarupscan.com` 看 DNS 對不對。
2. Cloudflare proxy 是否「灰色（DNS only）」？橘色 proxy 會擋 HTTP-01 challenge。
3. Lightsail firewall 80/443 開了沒？
4. `docker compose logs caddy` 看 ACME 錯誤訊息。

### 前端打不開、API 通

`/srv/frontend/index.html` 應該存在。沒有的話：

```bash
docker compose -f docker-compose.prod.yml --profile build run --rm frontend-build
```

### EOD cron 沒跑

```bash
grep CRON /var/log/syslog | tail -20
```

Docker 沒起或 .env 不對都會讓 `docker compose exec` 失敗。
