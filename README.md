# 孔版印刷双色套准校正

相汀版画合印社三人孔版印刷组的纯后端工作流。双色第二次进纸前，印务员记录纸张含水、横向弯翘和拉纸速度。手动沿用上次窄幅纸的补偿会让套色错位，横纵向分次调导致重复试纸，超出进纸范围又很难提前识别。交接第二色的横纵偏移估计、反向位移补偿及需要打套准靶的装台任务。

## 本机启动

```bash
cp .env.example .env
python3 -c 'import pathlib,secrets; p=pathlib.Path(".env"); s=p.read_text(); p.write_text(s.replace("replace-with-a-random-string-of-32-or-more-characters",secrets.token_hex(32))); p.chmod(0o600)'
docker compose up -d --build --wait
curl --fail http://127.0.0.1:18325/healthz
curl --fail http://127.0.0.1:18325/api/workflow
```

直接访问 API 使用端口 19325，通过网关使用 18325，PostgreSQL 映射至 17825。所有对外端口绑定到回环地址。`/openapi.json` 提供请求与响应结构。Redis、PostgreSQL、API、后台作业和 Nginx 网关各自带健康检查。

首次启动会按 `SEED_DEMO=true` 准备 `xiangting-two-color-targets-R19.csv` 的合成观测及三种角色。可在容器里执行 `docker compose exec -T backend python -m scripts.seed_demo` 重跑装载。密码 `Local-riso-2026!` 仅供本地演示。非演示部署应设置独立的 `JWT_SECRET` 和 `POSTGRES_PASSWORD`，禁用 `SEED_DEMO`，并按部署环境配置 TLS。手工清理使用 `docker compose down`。只有明确要清除本地数据时才加 `-v`。

| 用户 | 角色权限 |
|---|---|
| analyst | 导入观测、提交计算、浏览并下载已发布产物 |
| reviewer | 审核门槛、记录最终结论、读取审计、下载已发布产物 |
| reader | 查看观测、运行摘要和已发布产物 |

## 按班次交接

1. 分析员在 08:30 从 `POST /api/auth/login` 获得令牌。
2. 值班员通过 `GET /api/two-color-registration-runs` 定位 `xiangting-two-color-targets-R19.csv`。自有批次通过 `POST /api/two-color-registration-runs` 以名称和 JSON 行导入。
3. 通过 `POST /api/runs` 提交 `dataset_id` 及可选 `parameters`。重复请求复用 `Idempotency-Key`。
4. 运行从 `queued` 进入 `running`，最终保存 `succeeded` 或 `failed`。使用 `GET /api/runs/{id}` 获取结果。该结果的 `handoff.review_ids` 列出待复核项。
5. 审核员检查 双输出岭回归 指标 `holdout_registration_radial_mae_mm`。门槛为 ≤ 0.24，低质量输出只能拒绝。
6. 审核员向 `PUT /api/runs/{id}/review` 写入 `approve` 或 `reject` 及说明。
7. 下游从 `GET /api/runs/{id}/release` 取带输入 SHA-256 的发布清单，并从同前缀的 `release.csv` 获取观测级或特征级交付。

登录请求样例

```bash
curl --fail http://127.0.0.1:18325/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"analyst","password":"Local-riso-2026!"}'
```

后续请求需提供 `Authorization: Bearer <access_token>`。读接口使用 `limit`、`offset` 分页。数据名称在同一工程内唯一，重复上传相同内容返回同一批次 ID。

## 容量约束交接

审批通过后，`GET /api/runs/{id}/release/second-color-setups?capacity=5` 生成本班次计划。
容量接受 0–500 的整数。容量为 0 时交接项为空，同时保留本批的需求摘要。下游可用返回的输入 SHA-256 定位源批次。

### 第二色套准交接

`xiangting-two-color-targets-R19.csv` 汇总过去试纸和待印任务。一行代表一次第二色进纸，历史横纵偏移以毫米记，待印任务两个实绩列均填零。至少需要 32 张已测的套准靶。

岭回归在训练集标准化纸宽、含水率、翘曲、进纸速度和室温，共用输入设计矩阵估算横纵两列偏移。冻结四分之一试纸，按二维误差向量长度的均值验收，另列横纵各自 MAE 和固定均值基线。输出为预测偏移的反向补偿，按 0.05 mm 刻度舍入。预测超过任一轴 2 mm、进纸测量超出历史范围，或机器与纸类组合未见过时，列入打靶队列等待操作员量取。

审批后 `capacity` 以第二色可装台的批次数计。调机员依交货倒计时从可按刻度调整的批次领取任务，回传每台机器工作量、补偿值、递延和打靶复核名单。容量 0 保留后两份清单。

## 观测与算法

每行均需提供批次内唯一的 `id`。范围、参数默认值和错误由 `/api/workflow` 与 API 共同约束。

| 字段 | 输入范围 |
|---|---|
| `press` | 类别字符串 |
| `paper` | 类别字符串 |
| `stock_width_mm` | 100–450 |
| `moisture_pct` | 1–20 |
| `curl_mm` | -12–12 |
| `feed_speed_ppm` | 20–175 |
| `temperature_c` | 10–42 |
| `print_deadline_hours` | 0–96 |
| `shift_x_mm` | -10–10 |
| `shift_y_mm` | -10–10 |
| `observed` | 0–1 |

调优字段为 `ridge_alpha`。可查阅 `backend/src/domain/algorithm.py` 中的拟合、指标和导出字段。`fixture.py` 固定模拟数据随机种子，作业保存输入哈希及算法参数。演示数据用于验证代码和交接流程，门槛为该模拟团队的验收设置。

## 源码

- `backend/src/domain/` 定义观测、算法、复核门槛和样本。
- `backend/src/routes/`、`schemas/`、`services/`、`models/` 分别处理 HTTP、数据结构、业务和查询。
- `backend/src/worker.py` 执行后台任务。PostgreSQL 保存队列和领取租约，Redis 加速唤醒并执行请求配额。
- `backend/migrations/` 保存数据库约束。角色、作业状态及审核枚举同时见 `backend/src/enums.py`。

本地开发使用 Python 3.11.2，容器构建时验证补丁版本。安装 `backend/requirements.txt` 并设置 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET` 后，在 `backend/` 执行 `uvicorn src.app:app` 及 `python -m src.worker`。也可以直接通过 Compose 验证完整工作流。

License: MIT
