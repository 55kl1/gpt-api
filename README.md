# gpt-api — GPT-2 文本生成服务

把 GPT-2 124M 包装成生产可用的 HTTP 服务：**FastAPI + transformers + Docker**。
一条请求从进门到出结果的完整链路都在这：校验、鉴权、并发保护、健康检查、容器化部署。

## 架构

```
客户端 ── POST /generate ──▶ FastAPI (app/main.py)
                              │
                              ├─ ① Pydantic 校验（schemas.py）  ── ✗ ──▶ 422
                              ├─ ② API Key 鉴权（X-API-Key）    ── ✗ ──▶ 401
                              └─ ③ 推理锁：CPU 串行，一次一个请求
                                       │
                                       ▼
                              transformers pipeline
                                       │
                                       ▼
                              GPT-2 124M（PyTorch 权重）
```

## 生产要点（模板已内置）

- **模型只加载一次**：FastAPI `lifespan` 启动时加载，不是每请求加载
- **推理串行化**：`threading.Lock` 排队，防止并发把 CPU/内存挤爆
- **入参校验**：Pydantic 声明式规则，非法请求 422 拦截在业务代码之外
- **鉴权**：`.env` 里配置 `API_KEY` 即启用 `X-API-Key` 校验（错误 401）；留空 = 本机调试不鉴权
- **健康检查**：`/healthz` + Docker `healthcheck`（每 30s 自动探测）
- **Swagger 文档本地化**：`/docs` 的 JS/CSS 放本地，不依赖国外 CDN（国内可正常打开）
- **镜像轻量**：548MB 权重不打进镜像，compose 挂载只读（`/models:ro`）
- **自愈**：`restart: unless-stopped`，容器崩溃/机器重启自动拉起

## 项目结构

```
gpt-api/
├── app/
│   ├── main.py       # FastAPI 入口：路由、鉴权、推理锁、健康检查
│   ├── model.py      # 模型加载（transformers pipeline）
│   ├── schemas.py    # 请求/响应校验（Pydantic）
│   └── static/       # 本地化的 swagger-ui 资源
├── Dockerfile
├── docker-compose.yml
├── requirements.txt  # 锁定版本：fastapi 0.115.6 / transformers 4.44.2 / torch 2.3.1(cpu) / ...
└── .env.example
```

## 快速开始

### 本机直接跑

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
MODEL_PATH=/你的权重目录 uvicorn app.main:app --port 8000
```

权重目录需包含 GPT-2 124M 的 `config.json`、`pytorch_model.bin`、`vocab.json`、`merges.txt`。

打开 `http://127.0.0.1:8000/docs` 用自带的网页直接调接口。

### Docker

```bash
cp .env.example .env             # 要鉴权就往里填 API_KEY
docker compose up -d --build
docker compose logs -f           # 看到 "model loaded, service ready" 即成功
```

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/healthz` | 健康检查：`{"status":"ok","model_loaded":true}` |
| POST | `/generate` | 文本生成（可选 `X-API-Key` 头） |
| GET | `/docs` | Swagger 交互文档 |

### 示例

```bash
curl -X POST http://127.0.0.1:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello, I am", "max_new_tokens": 30, "temperature": 0.8}'
```

```json
{"text": "Hello, I am not sure if you're interested in learning more about this."}
```

### 请求参数

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `prompt` | str | 必填（1~2000 字） | 续写开头 |
| `max_new_tokens` | int | 64（≥1，服务端上限 256） | 最多新生成 token 数 |
| `temperature` | float | 0.8（0~2） | 随机度：0 最稳，越高越飘 |
| `top_k` | int | 50（≥1） | 每步只从概率最高前 k 个词中采样 |

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `MODEL_PATH` | `/models` | 权重目录（容器内路径） |
| `API_KEY` | 空（不鉴权） | 设置后请求须带 `X-API-Key` |
| `MAX_NEW_TOKENS_LIMIT` | `256` | 服务端生成上限 |

## 实测（CPU，无 GPU）

- 生成 30 token 约 30 秒（~1 token/s），124M 模型纯 CPU 可运行
- 换 GPU：`model.py` 里 `device=-1` 改 `device=0`

## 部署进度

- [x] 阶段一 本机验证（uvicorn + /docs + curl）
- [x] 阶段二 Docker 容器化（compose + 健康检查 + 权重挂载）
- [x] 阶段三 公网访问：cpolar 内网穿透（临时隧道）+ X-API-Key 鉴权验证通过
- [ ] 云服务器上线（Nginx 反代 + HTTPS，成本原因暂缓）
