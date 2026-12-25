# 诊断 API · 1.1

本机地址 http://127.0.0.1:8344 ，OpenAPI 位于 /openapi.json，交互文档位于 /docs。仅供单机教学。复核人由操作者自行填入，不具备身份认证或电子签名效力。

~~~powershell
$api='http://127.0.0.1:8344/api'
$r=Invoke-RestMethod "$api/diagnose" -Method Post -ContentType 'application/json' -Body '{"inspection_id":"SIM-TEST-0002","live":true}'
Invoke-RestMethod "$api/trace/$($r.run_id)"
Invoke-WebRequest "$api/download/$($r.run_id)/html" -OutFile report.html
~~~

|方法和路径|用途|
|---|---|
|GET /api/cases|按入库倒序返回各运行的 uid、run、stamp、level、score、conflict 和 revisions。工作台每个 uid 仅计首条。指标低于 0.60 包含证据不足置零。|
|GET /api/ledger.csv|带 UTF-8 BOM 的全版本台账。每个修订一行，无复核的运行保留空列。导出含填写人和意见，仅供授权人员核对。|
|POST /api/diagnose|inspection_id 为已登记 SIM-TEST-四位数字或 MEASURE、MISSING、UNKNOWN。live 默认 false，用本地示例。true 调用上游，视觉描述可复用相同图像和提示的已校验结果。note 不进入模型或业务逻辑|
|GET /api/report/{rid}|已验证诊断及复核历史，结构见 schemas/diagnosis.json|
|GET /api/download/{rid}/{kind}|html 或 json|
|GET /api/media/{rid}/{kind}|image、heat、wav 按摘要读取本机原件|
|GET /api/trace/{rid}|顺序节点的输入、此前节点引用、输出、时间、异常|
|GET /api/search?q=…|从项目资料混合检索前三个片段|
|GET /api/source/{key}|如 B-04，按文件摘要核对后显示对应段落|
|GET /api/evaluation|Ragas 与门控及黄金用例结果|
|POST /api/review/{rid}|reviewer、opinion、conclusion、revision。可选复测、维持拦截、申请进一步核验或模拟判定一致。首次 revision 为 0，后续取 review_history 长度。只追加，原判和复核要求不清除|

404 记录或媒体缺失，409 修订冲突或来源改变，422 契约或最终校验失败，503 检索服务不可用。单一检测或检索节点失败时可返回带原因的 REVIEW 结构。有效关键尺寸超差仍保留 NG。复核提交不会修改上游工单。

复算视觉置信度、原始音频异常分与 03-3 冻结值按绝对差 0.001 做工程核对，检查编号、版本、拒识与方向。视觉和音频卡显示复算值，融合原判保留原始输入。不同批量、解码和推理路径可能带来小差异。固定模拟尺寸来自 03-3 fixture-v1。独立实拍调用 03-1 标定测量，无同步音频。
