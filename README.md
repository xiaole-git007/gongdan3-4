# 工单 03-4 · 智能质量诊断与报告生成

本机入口为「启动诊断工作台.cmd」或 http://127.0.0.1:8344/ 。服务只监听本机。点击左侧任务，右侧可展开引用、打开原文和回填复核。主栏底部可查版本与工具轨迹。顶部可导出包含原图、热图与 WAV 的单文件 HTML 及 JSON。工单 03-3 的事件号可以在左下方单独输入。若其他服务关闭，已有示例仍可浏览，重新调用失败会保留错误并转人工。

## 复核工作台 1.1
按最新运行筛选，分类允许重叠。已回填仅表示有意见，重新运行需单独核对。全版本台账包含历史运行。点击视觉图片打开双图对照，滑块可同步放大。波形按原音归一化峰值绘制，仅用于复听定位。点击波形或用左右键每次移动一秒。点击综合指标下方可查看口径。视觉解释无法确认方向一致时，暂停 OK 建议。原有报告按当时版本保留。

## 建议演示

1. SIM-TEST-0002 的 D03_00409 判 NG，原始音频正常，03-3 拦截。Qwen3-VL 没有确认缺陷，诊断暂停，展开 B-04 查阅分类局限。模型关注区不代表裂纹位置。
2. SIM-TEST-0001 的上游音频拒识，综合指标为 0，低置信强制人工复核。这里的 0 为门控保守值。
3. MISSING 缺少检测输入。UNKNOWN 查询未收录规范，返回知识不足。两者不填造型号、时间、读数或原因。
4. MEASURE 走独立 03-1 实拍尺寸链路，卡片测得 83.67724609375 mm，示例上下限 85.5 与 85.7 mm。超差保留 NG，不能据此给出整机结论。SIM-TEST-0105 触发新版音频复核。SIM-TEST-0005 的 OK 仅为模拟建议。

## 部署和复现
原目录保留 .venv、local 证据缓存及数据库。压缩包只含 Git 跟踪的代码、索引、样例结果、工具轨迹和测试材料，未包含个人复核库、原始音视频和模型权重。迁移后将该项目放在工单合集的独立工单子目录，保持与工单 01、03-1、03-2、03-3 的相对层级。上游根路径解析见 settings.py。本机 Python 3.12.7，Ollama 提供 qwen3-vl:2b 和 qwen3-embedding:0.6b。服务地址见 configs/model.json。首次部署按以下步骤执行，重新构建会更新本地快照和示例。

~~~powershell
python -m venv .venv
$py='.venv/Scripts/python.exe'
& $py -m pip install -r requirements.txt
ollama pull qwen3-vl:2b
ollama pull qwen3-embedding:0.6b
$env:PYTHONUTF8='1'
& $py ingest.py
& $py -m src.rag
& $py calibrate.py
& $py collect.py
& $py -m src.vlm
& $py -m src.schema
& $py -m src.agent
& $py evaluate_rag.py
& $py evaluate.py
& $py audit.py
& $py -m pytest -v
& $py launch.py
~~~

采集需要 03-1、03-2、03-3 分别在 8311、8326、8333 在线。校准需要 03-3 的 local/visual.json、local/audio.json 和受控配对清单。测试用例依赖本机上游及模型。另开终端用本机带 Playwright 的 Python 运行 tests/ui.py，使用 Edge。仅浏览随包归档的报告和元数据可跳过重建，离开原机后需重新采集媒体。未启用生产认证、工位控制或自动放行。

## 资料导航
- configs、prompts、workflows/agent.mmd 分别管理服务配置、模型提示和 LangGraph 工作流。src/policy.py 的规则负责生成可验证的诊断句，语言模型只能提供视觉辅助描述。
- knowledge_base/documents 保存原始项目资料，chunks/records.json 是定位片段，metadata/sources.json 记录来源路径、版本与摘要，index.json 关联向量文件。
- schemas、docs/API.md 描述接口。outputs/examples 与 outputs/traces 按运行号对应，local/traces 保存后续运行。local/reviews.sqlite 仅在本机追加审核历史。
- docs/验收报告.md、docs/工程与AI.md、docs/review-*.md 记录测试边界、工作流和三轮自审。tests/golden、tests/injection 和 outputs 下的明细可复核。
