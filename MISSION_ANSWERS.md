# Day 12 Lab - Mission Answers

---

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found in `01-localhost-vs-production/develop/app.py`

1. **Hardcoded secrets** — `OPENAI_API_KEY` và `DATABASE_URL` được ghi thẳng vào code. Nếu push lên GitHub, key bị lộ ngay lập tức.
2. **Debug logging lộ secret** — `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")` in ra API key trong log.
3. **Không có health check endpoint** — Platform (Railway, Render, K8s) không biết khi nào container bị crash để restart.
4. **Port cứng và host `localhost`** — `host="localhost"` chỉ nhận kết nối từ chính máy đó, không nhận từ bên ngoài container. Port `8000` không đọc từ `PORT` env var mà cloud platform inject.
5. **`reload=True` trong production** — Auto-reload chỉ dùng cho development, gây overhead và không ổn định trong production.
6. **Không có graceful shutdown** — Khi platform gửi SIGTERM, process tắt ngay lập tức, các request đang xử lý bị drop.
7. **Dùng `print()` thay vì proper logging** — Không có log level, không có structured format, khó parse trong log aggregator.

### Exercise 1.3: Comparison table

| Feature | Develop | Production | Tại sao quan trọng? |
|---------|---------|------------|---------------------|
| Config | Hardcode trong code | Đọc từ env vars qua `Settings` dataclass | Tránh lộ secret, dễ thay đổi giữa môi trường |
| Health check | Không có | `GET /health` (liveness) + `GET /ready` (readiness) | Platform biết khi nào restart container |
| Logging | `print()` in ra secret | JSON structured logging, không log secret | Dễ parse, tích hợp Datadog/Loki, audit trail |
| Shutdown | Đột ngột (không handle SIGTERM) | Graceful — `signal.signal(SIGTERM, handler)` + lifespan | Hoàn thành request đang xử lý trước khi tắt |
| Host binding | `localhost` (chỉ local) | `0.0.0.0` (nhận từ mọi interface) | Container cần nhận traffic từ bên ngoài |
| Port | Cứng `8000` | Đọc từ `PORT` env var | Cloud platform inject PORT tự động |
| Debug mode | `reload=True` luôn bật | `reload=settings.debug` (chỉ khi DEBUG=true) | Tránh overhead và instability trong production |
| CORS | Không có | Cấu hình qua `ALLOWED_ORIGINS` env var | Kiểm soát origin được phép gọi API |

---

## Part 2: Docker

### Exercise 2.1: Dockerfile questions (`02-docker/develop/Dockerfile`)

1. **Base image:** `python:3.11` — full Python distribution (~1 GB)
2. **Working directory:** `/app`
3. **Tại sao COPY requirements.txt trước?** — Docker build theo layers. Nếu `requirements.txt` không thay đổi, layer `pip install` được cache lại → build nhanh hơn nhiều. Nếu copy toàn bộ code trước, mỗi lần sửa code đều phải reinstall dependencies.
4. **CMD vs ENTRYPOINT:**
   - `CMD` — lệnh mặc định, có thể override khi `docker run image <other_command>`
   - `ENTRYPOINT` — lệnh cố định, không override được (chỉ thêm arguments). Dùng ENTRYPOINT khi muốn container luôn chạy một executable cụ thể.

### Exercise 2.3: Multi-stage build (`02-docker/production/Dockerfile`)

- **Stage 1 (builder):** Dùng `python:3.11-slim`, cài `gcc`, `libpq-dev` và tất cả Python packages với `pip install --user`. Stage này có đầy đủ build tools.
- **Stage 2 (runtime):** Dùng `python:3.11-slim` sạch, chỉ copy `/root/.local` (packages đã compile) từ builder. Không có gcc, không có build tools.
- **Tại sao image nhỏ hơn?** — Stage runtime không chứa build tools (gcc ~200MB), không có pip cache, không có source files của packages. Chỉ giữ những gì cần để chạy.

### Exercise 2.3: Image size comparison

- Develop (single-stage, `python:3.11`): ~1.1 GB
- Production (multi-stage, `python:3.11-slim`): ~200-300 MB
- Difference: ~70-75% nhỏ hơn

---

## Part 3: Cloud Deployment

### Exercise 3.1: Railway deployment

- URL: *(cần deploy thực tế để có URL)*
- Platform: Railway
- Config file: `railway.toml`

### Exercise 3.2: So sánh `render.yaml` vs `railway.toml`

| | `railway.toml` | `render.yaml` |
|---|---|---|
| Format | TOML | YAML |
| Build | `builder = "DOCKERFILE"` | `runtime: docker` |
| Health check | `healthcheckPath = "/health"` | `healthCheckPath: /health` |
| Env vars | Set qua CLI hoặc dashboard | Khai báo trong file với `sync: false` cho secrets |
| Auto-deploy | Mặc định | `autoDeploy: true` |
| Region | Không chỉ định | `region: singapore` |

---

## Part 4: API Security

### Exercise 4.1-4.3: Test results

**Không có key → 401:**
```
{"detail":"Invalid or missing API key. Include header: X-API-Key: <key>"}
```

**Có key đúng → 200:**
```json
{"question":"Hello","answer":"...","model":"gpt-4o-mini"}
```

**Rate limit (sau 10 req/min) → 429:**
```json
{"detail":"Rate limit exceeded: 10 req/min","headers":{"Retry-After":"60"}}
```

### Exercise 4.2: JWT flow

1. Client gửi `POST /token` với username/password
2. Server verify credentials, tạo JWT với `exp` (expiry)
3. Client gửi `Authorization: Bearer <token>` trong mọi request
4. Server verify signature bằng `SECRET_KEY`, extract `user_id` và `role`
5. Không cần query DB mỗi request → stateless, scalable

### Exercise 4.3: Rate limiting algorithm

- **Algorithm:** Sliding Window Counter
- **Limit:** 10 requests/minute cho user thường, 100/minute cho admin
- **Bypass cho admin:** `rate_limiter_admin` instance riêng với limit cao hơn

### Exercise 4.4: Cost guard implementation

```python
def check_budget(user_id: str, estimated_cost: float) -> bool:
    month_key = datetime.now().strftime("%Y-%m")
    key = f"budget:{user_id}:{month_key}"
    current = float(r.get(key) or 0)
    if current + estimated_cost > 10:
        return False
    r.incrbyfloat(key, estimated_cost)
    r.expire(key, 32 * 24 * 3600)  # 32 days TTL
    return True
```

Logic: Mỗi user có budget $10/tháng. Key Redis theo format `budget:{user_id}:{YYYY-MM}` tự động expire sau 32 ngày → reset đầu tháng.

---

## Part 5: Scaling & Reliability

### Exercise 5.1: Health checks

```python
@app.get("/health")
def health():
    return {"status": "ok"}  # Liveness — process còn sống

@app.get("/ready")
def ready():
    try:
        r.ping()  # Check Redis
        return {"status": "ready"}
    except:
        return JSONResponse(status_code=503, content={"status": "not ready"})
```

- `/health` — Liveness probe: container còn process không? Fail → restart
- `/ready` — Readiness probe: dependencies (Redis, DB) sẵn sàng chưa? Fail → load balancer không route traffic vào

### Exercise 5.2: Graceful shutdown

```python
import signal

def shutdown_handler(signum, frame):
    # 1. Stop accepting new requests (uvicorn handles this)
    # 2. Finish current requests (timeout_graceful_shutdown=30)
    # 3. Close connections
    # 4. Exit
    logger.info("SIGTERM received — graceful shutdown")

signal.signal(signal.SIGTERM, shutdown_handler)
```

Uvicorn với `timeout_graceful_shutdown=30` sẽ chờ tối đa 30 giây cho requests đang xử lý hoàn thành trước khi tắt.

### Exercise 5.3: Stateless design

**Anti-pattern (in-memory):**
```python
conversation_history = {}  # Mất khi restart, không share giữa instances
```

**Correct (Redis):**
```python
def get_history(session_id):
    data = r.get(f"session:{session_id}")
    return json.loads(data) if data else []
```

Khi scale ra 3 instances, mỗi request có thể đến bất kỳ instance nào. Redis là shared state → tất cả instances đều đọc được session của user.

### Exercise 5.4: Load balancing

```bash
docker compose up --scale agent=3
```

Nginx phân tán requests theo round-robin. Nếu 1 instance fail health check, Nginx tự động loại khỏi pool.

### Exercise 5.5: Test stateless

`test_stateless.py` tạo conversation trên instance A, sau đó gửi request tiếp theo — có thể đến instance B hoặc C. Vì session lưu trong Redis, conversation vẫn tiếp tục đúng.
