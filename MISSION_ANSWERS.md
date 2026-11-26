# Day 14 Lab - Mission Answers

**Họ tên:** Tran Canh Hung  
**MSSV:** 2A202603759  
**Lớp:** K5-L3B

---

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found

Trong `01-localhost-vs-production/develop/app.py`:

1. **API key / DB URL hardcode** — `OPENAI_API_KEY = "sk-hardcoded-..."`, `DATABASE_URL = "postgresql://admin:password123@..."` → lộ secret nếu push GitHub.
2. **Config cố định** — `DEBUG = True`, `MAX_TOKENS = 500` không đọc từ env.
3. **Logging bằng `print` và log ra secret** — `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")`.
4. **Không có health / readiness** — platform cloud không biết khi nào restart.
5. **Port/host cứng + reload** — `host="localhost"`, `port=8000`, `reload=True` → không chạy trong container / production.
6. **Không xử lý SIGTERM / graceful shutdown**.

`production/app.py` sửa bằng: config từ env (`config.py`), JSON logging, `/health` + `/ready`, lifespan shutdown, bind `0.0.0.0` và `PORT` từ env.

### Exercise 1.2: Chạy develop

```text
curl -X POST "http://localhost:8000/ask?question=Hello"
→ HTTP 200
{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

Chạy được trên laptop, nhưng vẫn chưa production-ready vì các anti-pattern trên.

### Exercise 1.3: Comparison table

| Feature | Develop | Production | Why Important? |
|---------|---------|------------|----------------|
| Config | Hardcode trong code | Đọc từ biến môi trường | Đổi môi trường không sửa code / rebuild |
| Secrets | Key nằm trong source | Env / secret store | Tránh lộ key trên GitHub |
| Port / host | `localhost:8000` cố định | `PORT` + `0.0.0.0` | Cloud inject PORT; container cần bind all interfaces |
| Health check | Không có | `GET /health`, `GET /ready` | Platform restart / LB route đúng |
| Logging | `print()` | Structured JSON | Parse được trên Datadog/Loki |
| Shutdown | Tắt đột ngột | Graceful (lifespan / SIGTERM) | Không cắt ngang request đang chạy |

---

## Part 2: Docker

### Exercise 2.1: Dockerfile questions

1. **Base image:** `python:3.11` (full, ~1 GB+).
2. **Working directory:** `/app` (`WORKDIR /app`).
3. **Vì sao COPY `requirements.txt` trước?** Để Docker cache layer dependencies — đổi code không bắt cài lại pip nếu requirements không đổi.
4. **CMD vs ENTRYPOINT:** `ENTRYPOINT` là lệnh cố định của image; `CMD` là tham số mặc định / lệnh mặc định có thể override khi `docker run`. Ở đây dùng `CMD ["python", "app.py"]`.

### Exercise 2.2–2.3: Image size (đo thật)

```text
REPOSITORY:TAG      SIZE
my-agent:develop    1.67GB
my-agent:advanced   240MB
```

- Develop: **1670 MB** (xấp xỉ 1.67 GB)
- Production (multi-stage slim + non-root): **240 MB**
- Chênh lệch: production nhỏ hơn khoảng **(1670 − 240) / 1670 ≈ 85.6%**

Multi-stage bỏ build tools/gcc khỏi runtime; base `python:3.11-slim` thay vì full image.

### Exercise 2.4: Compose stack

Services: **agent** (build multi-stage) + **redis** + **qdrant** + **nginx** (LB, cổng 80).

```text
Client → Nginx:80 → agent:8000
              ↳ redis / qdrant (internal network)
```

Test qua Nginx:

```text
GET http://localhost/health → 200 {"status":"ok",...}
POST http://localhost/ask (JSON) → 200 {"answer":"..."}
```

(Đã tạo `02-docker/production/.env.local` bằng file trống theo lưu ý K5.)

---

## Part 3: Cloud Deployment

### Nền tảng chính: Render

Deploy agent trong `06-lab-complete/` bằng Blueprint [`06-lab-complete/render.yaml`](06-lab-complete/render.yaml) (web Docker + Redis).  
**URL public:** https://day14-agent-ev4i.onrender.com  
**Screenshot:** `screenshots/dashboard.png`, `running.png`, `test.png` _(chụp dashboard Render + kết quả curl CP6 — che API key)_  
**Tự kiểm CP6:** `/health` 200, `/ready` 200, `/ask` không key 401, `/ask` có key 200.

### So sánh `railway.toml` vs `render.yaml`

| | `railway.toml` | `render.yaml` |
|--|----------------|---------------|
| Hình thức | TOML, config service đơn | YAML Blueprint, khai báo nhiều service |
| Build | `builder = "DOCKERFILE"` | `runtime: docker` + `dockerfilePath` |
| Health | `healthcheckPath = "/health"` | `healthCheckPath: /health` |
| Redis | Thường tạo Redis riêng trên dashboard, set `REDIS_URL` | Khai báo luôn `type: redis` + `fromService` → `REDIS_URL` |
| Secret | `railway variables set ...` trên CLI/dashboard | `generateValue: true` / `sync: false` — không ghi giá trị trong file |

Railway tiện CLI (`railway up`); Render tiện IaC multi-service (web + Redis) trong một Blueprint.

### Exercise 3.3 — Cloud Run pipeline

Đọc `03-cloud-deployment/production-cloud-run/cloudbuild.yaml` + `service.yaml`:

1. **test** — image `python:3.11-slim` chạy `pytest`
2. **build** — Cloud Build Docker build image gắn tag `$COMMIT_SHA` + `latest`
3. **push** — đẩy image lên Container Registry (`gcr.io/...`)
4. **deploy** — cập nhật Cloud Run service (`service.yaml`: min/max scale, concurrency, probes `/health` `/ready`, env/secret)

Không cần tài khoản GCP cho bước này.

---

## Part 4: API Security

### Exercise 4.1 — Develop API key (`AGENT_API_KEY=secret-key-123`)

**Không có key → 401:**

```http
HTTP/1.1 401 Unauthorized
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
```

**Có key → 200:**

```http
HTTP/1.1 200 OK
{"question":"Hello","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

### Exercise 4.2–4.3 — Production JWT + rate limit

Lấy token: `POST /auth/token` với `student` / `demo123` (theo lưu ý K5).

**Có token → 200** (che token):

```http
HTTP/1.1 200 OK
Authorization: Bearer <REDACTED>
{"question":"Hello","answer":"...","usage":{"requests_remaining":9,...}}
```

**Vòng lặp 15 request (limit 10/phút):**

```text
req 1..9 → 200
req 10 → 429
req 11..15 → 429
```

Algorithm: **sliding window** (deque timestamps / 60s). User tier 10 req/phút; admin cao hơn.

### Exercise 4.4: Cost guard

Theo dõi chi phí (token × đơn giá) theo user/ngày trong store (Redis ở Part 6). Trước khi gọi LLM: nếu `used + estimated > budget` → **402 Payment Required**. Sau khi gọi: cộng chi phí. Rate limit bảo vệ QPS; cost guard bảo vệ tiền — cần cả hai.

---

## Part 5: Scaling & Reliability

### Exercise 5.1–5.3

- `/health` = liveness (process còn sống).
- `/ready` = readiness (dependency OK, vd Redis) — LB chỉ route khi ready.
- Graceful shutdown: nhận SIGTERM → xử lý xong in-flight → exit 0.
- State trong RAM hỏng khi scale nhiều instance / restart → đưa session vào Redis.

### Exercise 5.4–5.5 (cổng 8080, `POST /chat`)

```bash
docker compose -p k5-day14-scaling up -d --build --scale agent=3
python test_stateless.py
```

Kết quả thật:

```text
Session ID: 55acf740-ccab-4499-b858-653f3510f559
Instances used: {'instance-a7b44b', 'instance-38ca60', 'instance-045f22'}
✅ All requests served despite different instances!
Total messages: 10
✅ Session history preserved across all instances via Redis!
```

Ba instance khác nhau vẫn đọc chung history nhờ Redis → stateless đúng nghĩa.

```bash
docker compose -p k5-day14-scaling down
```

---

## Part 6: Final Project — Checklist Deliverable

Chạy trong môi trường Linux (Docker `--network host`) với Redis local:

```text
================================================================
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 43/43 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
================================================================
```

Image đo được khoảng **69 MB** (&lt; 500 MB). Code nằm trong `06-lab-complete/`.

---

## AI log

| Lần | Hỏi / nhờ AI | Nhận được | Tự sửa / tự kiểm |
|-----|----------------|-----------|------------------|
| 1 | Plan hoàn thành Day 14 theo README/CHECKPOINTS | Lộ trình CP0–CP8, Render, dừng chờ REDIS_URL | Xác nhận phạm vi full + Render |
| 2 | Implement TODO Part 6 theo hợp đồng README | Code `app/*`, Dockerfile multi-stage, compose, render.yaml | Chạy `check_production_ready.py` → PASS 12/12 (Linux container + Redis) |
| 3 | Chạy Part 1/2/4/5 lấy output thật | Hướng dẫn lệnh + lưu ý K5 (query param, `-p`, JWT student/demo123) | Tự chạy curl/docker/compose; dán số đo image và output 401/200/429 |
| 4 | Part 7 load/eval/observability | Lệnh CP7/CP8 trong CHECKPOINTS | Chạy load_test/eval/Locust; điền BENCHMARK_REPORT từ JSON/CSV thật |
| 5 | Deploy Render + REDIS_URL / Blueprint | Hướng dẫn Internal Redis, rootDir, Associate services | Deploy `day14-agent-ev4i.onrender.com`; CP6 curl 200/200/401/200 |
| 6 | Chạy lại CP7 + CP8 full | Load/eval UTF-8 fix, Locust scale_1/3, chaos alerts | Quality gate PASS; cập nhật screenshots + BENCHMARK_REPORT |

Không bịa số đo. Secret/token đã che trong bài.
