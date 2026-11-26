# Deployment Information

## Public URL

_(Chưa deploy — đang chờ REDIS_URL trên Render từ người làm bài)_

`https://YOUR-SERVICE.onrender.com`

## Platform

Render (Blueprint từ `06-lab-complete/render.yaml`)

## Test Commands

Đặt biến rồi chạy 4 lệnh CP6:

```bash
export BASE="https://YOUR-SERVICE.onrender.com"
export AGENT_API_KEY="YOUR_KEY_FROM_RENDER_DASHBOARD"

curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"     # 200
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"      # 200
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -d '{"question":"Hello"}'   # 401
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" -d '{"question":"Hello"}'   # 200
```

### Health Check

```bash
curl https://YOUR-SERVICE.onrender.com/health
# Expected: {"status": "ok"}
```

### API Test (with authentication)

```bash
curl -X POST https://YOUR-SERVICE.onrender.com/ask \
  -H "X-API-Key: YOUR_KEY" \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test", "question": "Hello"}'
```

## Environment Variables Set

- `PORT` (Render inject)
- `REDIS_URL` (từ Redis service Blueprint / dashboard)
- `AGENT_API_KEY` (`generateValue` trên Render — không commit)
- `ENVIRONMENT=production`
- `RATE_LIMIT_PER_MINUTE`
- `DAILY_BUDGET_USD` / `MONTHLY_BUDGET_USD`
- `LOG_LEVEL` (nếu đặt thêm trên dashboard)

## Screenshots

- [Deployment dashboard](screenshots/dashboard.png) — _sau khi deploy_
- [Service running](screenshots/running.png) — _sau khi deploy_
- [Test results](screenshots/test.png) — _sau khi deploy_

## Ghi chú

`render.yaml` đã khai báo web Docker + Redis. Khi bạn có `REDIS_URL` (hoặc deploy Blueprint xong và xác nhận Redis healthy), cập nhật URL thật vào file này và chụp 3 ảnh trên.
