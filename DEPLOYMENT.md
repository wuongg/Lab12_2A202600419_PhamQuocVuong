# Deployment Information

## Public URL

> **Note:** Deploy thực tế cần chạy lệnh Railway/Render CLI. URL sẽ có dạng:
> `https://ai-agent-production.railway.app`

## Platform

Railway (primary) / Render (alternative)

---

## Test Commands

### Health Check
```bash
curl https://your-agent.railway.app/health
# Expected: {"status":"ok","version":"1.0.0","environment":"production",...}
```

### Readiness Check
```bash
curl https://your-agent.railway.app/ready
# Expected: {"ready":true}
```

### Authentication required (no key)
```bash
curl -X POST https://your-agent.railway.app/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Hello"}'
# Expected: 401 {"detail":"Invalid or missing API key..."}
```

### API Test (with authentication)
```bash
curl -X POST https://your-agent.railway.app/ask \
  -H "X-API-Key: YOUR_KEY" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is production deployment?"}'
# Expected: 200 {"question":"...","answer":"...","model":"gpt-4o-mini","timestamp":"..."}
```

### Rate limiting test
```bash
for i in $(seq 1 15); do
  curl -s -o /dev/null -w "%{http_code}\n" \
    -X POST https://your-agent.railway.app/ask \
    -H "X-API-Key: YOUR_KEY" \
    -H "Content-Type: application/json" \
    -d '{"question": "test"}'
done
# First 10: 200, after that: 429
```

---

## Deploy Steps (Railway)

```bash
# 1. Install CLI
npm i -g @railway/cli

# 2. Login
railway login

# 3. Init project (from 06-lab-complete/)
cd 06-lab-complete
railway init

# 4. Set environment variables
railway variables set ENVIRONMENT=production
railway variables set AGENT_API_KEY=your-secret-key-here
railway variables set JWT_SECRET=your-jwt-secret-here
railway variables set RATE_LIMIT_PER_MINUTE=10
railway variables set DAILY_BUDGET_USD=5.0

# 5. Deploy
railway up

# 6. Get public URL
railway domain
```

## Deploy Steps (Render)

1. Push code lên GitHub
2. Vào [render.com](https://render.com) → New → Blueprint
3. Connect GitHub repo, chọn `06-lab-complete/`
4. Render đọc `render.yaml` tự động
5. Set secrets trong dashboard: `AGENT_API_KEY`, `JWT_SECRET`, `OPENAI_API_KEY`
6. Deploy → nhận URL

---

## Environment Variables Set

| Variable | Description | Required |
|----------|-------------|----------|
| `PORT` | Server port (injected by platform) | Auto |
| `ENVIRONMENT` | `production` | Yes |
| `AGENT_API_KEY` | API key for authentication | Yes |
| `JWT_SECRET` | JWT signing secret | Yes |
| `REDIS_URL` | Redis connection URL | Yes (for stateless) |
| `OPENAI_API_KEY` | OpenAI API key (optional, uses mock if not set) | No |
| `RATE_LIMIT_PER_MINUTE` | Rate limit per user | No (default: 20) |
| `DAILY_BUDGET_USD` | Daily cost budget | No (default: 5.0) |
| `LOG_LEVEL` | Logging level | No (default: INFO) |

---

## Screenshots

- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png)
- [Test results](screenshots/test.png)

---

## Local Test (Docker Compose)

```bash
cd 06-lab-complete
cp .env.example .env.local
# Edit .env.local: set AGENT_API_KEY=test-key

docker compose up

# Test
curl http://localhost:8000/health
curl -H "X-API-Key: test-key" \
     -X POST http://localhost:8000/ask \
     -H "Content-Type: application/json" \
     -d '{"question": "Hello"}'
```
