# Deployment Information

## Public URL

`https://day14-agent-ev4i.onrender.com`

## Platform

Render (Blueprint từ `06-lab-complete/render.yaml`)

## Test Commands

Đặt biến rồi chạy 4 lệnh CP6:

```bash
export BASE="https://day14-agent-ev4i.onrender.com"
export AGENT_API_KEY="YOUR_KEY_FROM_RENDER_DASHBOARD"  # lấy từ Render Environment — không commit

curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"     # 200
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"      # 200
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -d '{"question":"Hello"}'   # 401
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" -d '{"question":"Hello"}'   # 200
```

### Health Check

```bash
curl https://day14-agent-ev4i.onrender.com/health
# Expected: {"status": "ok"}
```

### API Test (with authentication)

```bash
curl -X POST https://day14-agent-ev4i.onrender.com/ask \
  -H "X-API-Key: YOUR_KEY" \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test", "question": "Hello"}'
```

### CP6 verification (2026-11-26)

| Check | HTTP |
|-------|------|
| `GET /health` | 200 |
| `GET /ready` | 200 |
| `POST /ask` (no key) | 401 |
| `POST /ask` (with key) | 200 |

## Environment Variables Set

- `PORT` (Render inject)
- `REDIS_URL` (từ Redis service Blueprint / dashboard)
- `AGENT_API_KEY` (`generateValue` trên Render — không commit)
- `ENVIRONMENT=production`
- `RATE_LIMIT_PER_MINUTE`
- `DAILY_BUDGET_USD` / `MONTHLY_BUDGET_USD`
- `LOG_LEVEL` (nếu đặt thêm trên dashboard)

## Screenshots

- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png) — `GET /health` → `{"status":"ok"}`
- [Test results](screenshots/test.png) — CP6: 200 / 200 / 401 / 200

## Ghi chú

Deploy Blueprint thành công: web `day14-agent` + Redis `day14-redis` (internal). CP6 curl đã pass. Còn việc: chụp 3 ảnh vào `screenshots/` (dashboard, running, test — che API key).
