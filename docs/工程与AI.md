# 工程记录与 AI 使用

五个本地开发分支分别维护检索、视觉、决策、报告和回归。git log --all --oneline 可查。三轮代码自审和问题修复见 review-1 至 review-3。当前交付没有发起远程 PR、独立人员审批或生产签字。

## 本地 PR 说明
- 检索与视觉变更引入来源快照、版本核验、不可确认状态和受限 JSON。验收看 G01、G06、G07。
- 诊断与报告变更引入 LangGraph 和校验门控、不可覆盖的人工历史。验收看 G02–G05、G08–G12。
- 回归修复涉及 A-31 行号、空覆盖准确率、无异常时位置显示与受控输入。回滚时保留本地 SQLite 数据和报告原件，代码与知识库同版本恢复。

## 工具使用表

|实际工具|工作与验证|
|---|---|
|Codex|读取工单正文和图表，设计受控提示、LangGraph 节点和 Pydantic 契约，编写前后端、失败样例、自动化断言与三轮代码自审|
|Ollama Qwen3-VL 2B|原图与热图辅助描述，枚举校验，CV 方向对照，原件不足时保留未知|
|Qwen3 Embedding 0.6B|本机编码，索引摘要对应 knowledge_base/index.json|
|Ragas 0.2.15|本地非生成式上下文召回，详见 evaluate_rag.py|
|pytest 与 Playwright|HTTP 联调、回填隔离、Edge 桌面和手机布局回归，见 outputs/pytest.txt 和 ui.txt|

使用 Codex 完成开发与提示设计，未虚报 Cursor、DeepSeek 或人工审核。诊断文本由已约束的证据规则生成，视觉模型不能改变门控状态。
