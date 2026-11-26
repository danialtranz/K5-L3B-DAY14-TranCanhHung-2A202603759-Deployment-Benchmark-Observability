# Benchmark & Observability Report — Day 14

> Mọi con số lấy từ report JSON / CSV / screenshot thật, không ước lượng.

**Họ tên:** Tran Canh Hung  
**Ngày chạy:** 2026-11-26  
**Môi trường:** Windows 10 + Docker Desktop (WSL2 backend), Python 3.13 trên host; load/eval chạy local; observability stack trong Docker Compose

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Khớp ngưỡng mặc định của `load_test.py`; p95 phản ánh trải nghiệm đa số user hơn average |
| Error rate `/ask` | < 2 % | Còn error budget; alert fatigue nếu đặt quá chặt với mock fault injection |
| Accuracy trên golden dataset | ≥ 100 % (quality gate lab) | Exercise 7.3 yêu cầu v2 fixed đạt 23/23 không regression trước merge |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

Nguồn: `reports/load_v2_c{1,10,50,100}.json`

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.26 | 203.3 | 234.5 | 1696.3 | 0.00% | PASS (p95) |
| 10 | 38.22 | 203.0 | 463.9 | 1709.8 | 0.00% | PASS (p95) |
| 50 | 93.94 | 218.1 | 503.7 | 1694.5 | 0.00% | FAIL (p95) |
| 100 | 48.01 | 747.8 | 4334.9 | 4732.6 | 0.00% | FAIL (p95) |

**Nhận xét:** RPS tăng từ c=1→50 rồi **giảm** ở c=100 — không tuyến tính. Ở concurrency cao, queueing làm latency tăng mạnh (p95 4.3s) nên throughput thực tế giảm. p99 cao ngay cả ở c=1 vì `MOCK_SLOW_RATE` mặc định tạo tail chậm.

### 2.2 Tail latency

Nguồn: `reports/load_v2_slow_*.json` (300 req, concurrency 20)

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 218.3 | 449.3 | 486.6 |
| 0.03 (mặc định) | 252.3 | 467.8 | 1692.8 |
| 0.1 | 409.0 | 1718.7 | 1737.9 |

**Nhận xét:** **p99** (và p95 khi slow rate cao) nhạy nhất với request chậm; average chỉ tăng vừa phải nên che giấu tail. SLO nên đặt theo p95/p99 để bảo vệ trải nghiệm người dùng xấu nhất trong nhóm lớn.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

Nguồn: `reports/eval_v1.json`, `eval_v2.json`, `eval_v2_fixed.json`

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100% (23/23) |
| Avg tokens / câu | 57.1 | 108.7 | 113.7 |
| Tổng cost (USD) | 0.000405 | 0.000756 | 0.000790 |
| Cost / câu đúng (USD) | 0.00040455 | 0.00003599 | 0.00003436 |
| Quality gate | FAIL | PASS (≥80%, no regression vs v1) | PASS (100%, no regression vs v2) |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| security-02 | token, hết hạn, chữ ký | Thêm entry JWT vào `KNOWLEDGE_BASE` trong `develop/utils/mock_llm.py` |
| scaling-03 | cpu, memory, custom metrics | Thêm entry HPA/Kubernetes vào `KNOWLEDGE_BASE` (và đồng bộ sang `production/utils/mock_llm.py`) |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**  
v2 tốn nhiều token/cost hơn v1 vì retrieval, nhưng **cost / câu đúng** thấp hơn rất nhiều và accuracy cao hơn. Latency eval sample nhỏ không dùng để kết luận SLO — đã đo bằng load test.

**CI quality gate:** `run_eval.py` trả exit code ≠ 0 khi không đạt `--min-accuracy` hoặc có regression → dùng trong job PR để chặn merge (mẫu trong CODE_LAB Exercise 7.3).

---

## 4. Observability stack (production)

### 4.1 Screenshot

- [x] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals) — `screenshots/grafana-dashboard.png` (Traffic ~12.8 req/s, Error rate ~25% lúc chaos)
- [x] Một trace chậm trong Jaeger — `screenshots/jaeger-slow-trace.png`
- [x] Một trace lỗi trong Jaeger — `screenshots/jaeger-error-trace.png`
- [x] Trang Alerts Prometheus ≥ 2 alert firing — `screenshots/prometheus-alert-firing.png` (`AgentHighErrorRate` + `AgentHighLatencyP95`)

**Exercise 7.4 (quan sát Grafana lúc có tải):**  
p95 cao hơn average rõ vì tail slow/error; panel Requests/s theo instance chia traffic giữa các agent; input tokens/s > output vì prompt dài hơn câu trả lời; `curl localhost:8080/metrics` bị Nginx chặn (chỉ scrape nội bộ) — đúng thiết kế.

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.25` (+ Locust 3 phút) | `AgentHighErrorRate` | ~1–2 phút (`for: 1m`) — firing lúc `2026-11-26T13:28:42Z` | Error rate (Grafana) + Prometheus Alerts |
| B | `MOCK_SLOW_RATE=0.4` (cùng lúc với A) | `AgentHighLatencyP95` | ~2 phút (`for: 2m`) — firing lúc `2026-11-26T13:28:37Z` | Latency p95 + Jaeger longest traces |
| C | `LLM_MODEL=mock-llm-large` | Không chạy riêng trong lab này | — | LLM latency / cost burn |
| D | `docker pause` 1 instance | Không chạy riêng (đã có 2 alert) | — | Instances up / AgentInstanceDown |
| E | `AGENT_VERSION=v1` | Không alert (đúng kỳ vọng) | — | Panel phiên bản + eval accuracy |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

Eval / quality gate trên golden dataset + so sánh accuracy/cost theo `agent_version` trên dashboard (metric label), vì đây là regression chất lượng chứ không phải error rate/latency.

### 4.3 Debug bằng trace

Chọn 1 trace chậm:

- `trace_id`: `0186d8ffa96b7934825eea4f8631538d`
- Tổng thời gian: **1716.7 ms** (Jaeger hiển thị ~1.7s)
- Span chiếm nhiều thời gian nhất: **`chat mock-llm-small` / LLM call** (~**1655.2 ms**, ≈ 96% tổng thời gian)
- Dòng log tương ứng:

```json
{"ts": "2026-11-26T13:33:02.486718+00:00", "level": "INFO", "service": "observable-agent", "instance": "cc1e31effe28", "event": "llm_call", "trace_id": "0186d8ffa96b7934825eea4f8631538d", "span_id": "bfe689f975149cdd", "request_id": "4430447e4918", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 74, "output_tokens": 37, "cost_usd": 3.3e-05, "llm_ms": 1655.2}
{"ts": "2026-11-26T13:33:02.487104+00:00", "level": "INFO", "service": "observable-agent", "instance": "cc1e31effe28", "event": "http_request", "trace_id": "0186d8ffa96b7934825eea4f8631538d", "span_id": "bfe689f975149cdd", "request_id": "4430447e4918", "method": "POST", "route": "/ask", "status": 200, "ms": 1716.7}
```

Trace lỗi (503 mock LLM): `trace_id=ae0de28b8f2f1d1e56437f713fd0df46` — log `event=llm_error`, screenshot `jaeger-error-trace.png`.

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

Nguồn: `benchmark-results/scale_1_stats.csv`, `scale_3_stats.csv` (hàng POST `/ask`)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | 60.13 | 190 | 230 | 1700 | 0 |
| 3 | 59.41 | 190 | 230 | 1700 | 0 |

**Giải thích kết quả:** Với mock LLM + `MOCK_SLOW_RATE` mặc định, RPS/p95 gần như không cải thiện khi scale 1→3 vì nút thắt nằm ở **latency LLM giả lập (tail slow ~1.7s)** chứ không phải CPU của một instance. Scale giúp khi CPU/queue bão hòa; ở đây tail do slow injection chi phối p99.

---

## 6. Kết luận

- 3 điều bạn học được về benchmark & observability:
  1. p95/p99 bắt tail latency mà average bỏ sót — đặc biệt khi có slow rate.
  2. Eval + baseline chặn regression chất lượng; cost/câu đúng tốt hơn cost/câu để so version.
  3. Metrics báo có vấn đề; traces chỉ ra span chậm; logs gắn `trace_id` để đào sâu.
- Nếu đưa agent này lên production thật, bạn sẽ thêm metric / alert nào nữa?

  Alert budget LLM theo ngày, saturation queue depth, và canary accuracy theo version label.
