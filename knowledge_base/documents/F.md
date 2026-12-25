# 03-4 对接手册 · Schema 1.0
本机服务 http://127.0.0.1:8333，交互文档 /docs，OpenAPI /openapi.json。接口供本机调试，未配置生产认证。输入定义 schemas/input-1.0.json，完整请求与响应见 schemas/example.json 和 schemas/response.json。

```powershell
$base = 'http://127.0.0.1:8333/api/v1'
Invoke-RestMethod "$base/fuse" -Method Post -ContentType 'application/json' -InFile schemas/example.json
Invoke-RestMethod "$base/events?conflict=true"
Invoke-RestMethod "$base/events/SIM-TEST-0002"
Invoke-RestMethod "$base/infer/SIM-TEST-0002"
```

POST /api/v1/fuse 需要 inspection_id、product_id、batch_id、timestamp、pairing_type、pair_version 和 schema_version。每项结果独立携带同组身份、带时区时间、result_id、source 和 model_version，三个来源 ID 须不同。标识区分大小写。时间跨度最大 2 秒，包含事件时间。真实输入还需 evidence_id、双路信号及与可信本地清单逐字段一致的规范化事件。由人工审查采集证据后离线登记，接口无权自行登记。拒绝输入不进入正常事件库。重复 ID 相同输入幂等，其他返回 409。返回 fusion_result 含原始 raw、规则、置信加权、状态、冲突和送审原因。规则路径不要求外部提供特征。

src/adapter.py 的 convert 接收单条上游响应、独立身份字典和来源。D03 vision_v0.5 的异常分 q 为分类头 sigmoid。NG 时 confidence=q，OK 时为 1−q，缺原分时按此反算。音频异常分为 0.75×plain + 0.25×standard，置信度为对应验证分箱 (正确数+1)/(支持数+2)，拒识为 null。上游阈值约为 0.154026 和 0.397166，分数大于等于阈值为异常。MEASURE 接受一个关键尺寸，按闭区间比较毫米值。tests/golden/upstream.json 保存三份独立原响应，只作适配测试。

R1 关键尺寸超差拦截。R2/R3 视觉可信 NG 拦截。R4 模态缺失、置信为空或低于 0.60、上游拒识或单独音频异常时暂停。R5 三项满足才 OK。冲突和低置信独立置 manual_review，即使质量状态 NG 也需人工处理。加权分 (wᵥqᵥ+wₐqₐ)/(wᵥ+wₐ)，w 为配置先验乘置信，空置信取零，缺一路或分母为零不输出加权。仅为实验参考。

GET /api/v1/events 支持 pending、conflict 布尔筛选，/{uid} 后缀读详情。POST /api/v1/events/{uid}/review 提交 reviewer、cause、note、conclusion (OK/NG/REVIEW)、revision（首次为 0，以后为当前历史条数），服务端写 UTC 时间。返回按修订号排序的历史数组。原判定不覆盖。SQLite 文件在 local/events.db，导出 /api/v1/export/reviews。外部提交的来源只作引用，不读取请求提供的本机路径。

GET /api/v1/report 查指标。/api/v1/infer/{uid} 按留出特征首次加载模型批量复算并缓存。/api/v1/media/{uid}/visual 或 audio 读本地留出原件。/api/v1/export/ 加 pairs、real、golden、tests、errors、scores 下载。422 为字段、时间、类型或阈值矛盾。409 detail 包括 MISMATCH_product_id、MISMATCH_batch_id、MISMATCH_inspection_id、DUPLICATE_RESULT_ID、TIME_SKEW、UNVERIFIED_REAL、ID_COLLISION、STALE_REVISION。404 包括 UNKNOWN_EVENT、FEATURES_UNAVAILABLE、NO_LOCAL_SOURCE 和 SOURCE_OFFLINE。
