## 部署指南（Docker / Docker Compose）

### 1. 环境准备
- 服务器安装 Docker（建议 24.x+）
- 可选：安装 Docker Compose 插件（`docker compose`）

### 2. 构建镜像（任选其一）
方式 A：使用 Compose（推荐）
```bash
cd /path/to/SignalService
docker compose build
```

方式 B：直接使用 Docker
```bash
cd /path/to/SignalService
docker build -t signalservice:latest .
```

### 3. 启动服务（任选其一）
方式 A：使用 Compose（推荐）
```bash
docker compose up -d
```

方式 B：使用 Docker
```bash
docker run -d \
  --name signalservice \
  -p 8000:8000 \
  -e TZ=Asia/Shanghai \
  signalservice:latest
```

启动成功后，访问：
- Swagger 文档：`http://<服务器IP>:8000/docs`

### 4. 健康/测试
示例：调用以损定仓
```bash
curl -s -X POST http://<服务器IP>:8000/api/risk-position \
  -H "Content-Type: application/json" \
  -d '{
    "equity": 10000.0,
    "risk_percent": 0.02,
    "entry_price": 1985.0,
    "stop_loss_price": 1980.0,
    "instrument": "XAUUSD"
  }'
```

### 5. 常用运维命令
```bash
# 查看日志
docker logs -f signalservice

# 重启/停止/删除
docker compose restart
docker compose stop
docker compose down

# 更新代码后重新部署
git pull
docker compose build --no-cache
docker compose up -d
```

### 6. 目录说明
- `Dockerfile`：基础镜像、运行命令
- `requirements.txt`：Python 依赖
- `.dockerignore`：构建时忽略文件
- `docker-compose.yml`：一键编排

### 7. 端口与安全
- 默认暴露 `8000`，如需变更，修改 compose 端口映射或镜像启动参数
- 建议在防火墙或 Nginx 反向代理后面暴露服务

