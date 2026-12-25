from html import escape
from base64 import b64encode
from .schema import Report
from .tools import verified_blob


def html(x):
    r = Report.model_validate(x).model_dump()

    def e(v):
        if isinstance(v, list):
            return "<br>".join(e(i) for i in v) or "无"
        if isinstance(v, dict):
            return " · ".join(e(k) + " " + e(i) for k, i in v.items())
        if isinstance(v, bool):
            return "是" if v else "否"
        return escape(str(v)) if v is not None else "未提供"

    def block(title, text):
        return "<section><h2>" + title + "</h2>" + text + "</section>"

    def media(key, mime):
        try:
            src = "data:" + mime + ";base64," + b64encode(verified_blob(key)).decode()
        except (ValueError, OSError):
            return "<p>本地原件不可用，请按摘要核对</p>"
        return (
            f'<audio controls src="{src}"></audio>'
            if mime.startswith("audio")
            else f'<img alt="检测图" src="{src}">'
        )

    def fields(x):
        return "".join(f"<div><b>{e(k)}</b>　{e(v)}</div>" for k, v in x.items())

    p = r["product_info"]
    v = a = m = "未取得，待补充"
    for d in r["visual_findings"]:
        raw = d["result"]
        cv = raw["inspection_result"]
        obs = d["vlm"]
        v = (
            fields(
                {
                    "编号": raw["sample_id"],
                    "判定": cv["status"],
                    "置信度": cv["confidence"],
                    "阈值": cv["threshold"],
                    "检测框": cv["defects"],
                    "VLM 辅助描述": " · ".join(
                        obs.get(k, "无法确认")
                        for k in ["shape", "appearance", "location", "comparison"]
                    ),
                    "图像与热图摘要": d["image"] + " / " + d["heat"],
                }
            )
            + media(d["image"], "image/jpeg")
            + media(d["heat"], "image/png")
            + "<p>左为原图，右为分类响应，不能据此确定缺陷位置。</p>"
        )
    for d in r["audio_findings"]:
        ac = d["prediction"]
        a = fields(
            {
                "音频": d["sample_id"],
                "原始判定": ac["raw_status"],
                "处置": ac["status"],
                "异常分数": ac["anomaly_score"],
                "阈值": ac["threshold"],
                "置信度": ac["confidence"],
                "原音摘要": d["wav"],
            }
        ) + media(d["wav"], "audio/wav")
    for d in r["measurement_findings"]:
        m = fields(
            {
                "来源": d["source"],
                "测量编号": d["result_id"],
                "读数 mm": d["measured_mm"],
                "闭区间 mm": str(d["tolerance_min_mm"])
                + " 至 "
                + str(d["tolerance_max_mm"]),
                "结论": (
                    "范围内"
                    if d["tolerance_min_mm"]
                    <= d["measured_mm"]
                    <= d["tolerance_max_mm"]
                    else "超差"
                ),
            }
        )
    f = r["fusion_result"]
    h = (
        """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>质检诊断报告</title><style>body{max-width:900px;margin:4% auto;padding:0 4%;font:15px/1.85 "Microsoft YaHei",sans-serif;color:#193347;overflow-wrap:anywhere}h1{border-top:6px solid #087e78;padding-top:16px}h2{color:#087e78;font-size:18px;border-bottom:1px solid #dae3ed}img{width:41%;margin:2%}section{margin:22px 0}section div{padding:5px 8px;border-bottom:1px solid #edf2f5}section div b{display:inline-block;min-width:155px;color:#48647a}article,section div{break-inside:avoid}h2{break-after:avoid}aside{padding:18px;background:#eaf6f5;border-left:4px solid teal}small{color:#61798b}article{padding:15px;background:#eef8f7}@media print{audio{display:none}body{font-size:11pt}}</style><body><small>工单 03-4　/　教学验证　·　不具备生产放行效力</small><h1>质量诊断报告　"""
        + e(r["quality_level"])
        + "</h1><aside><b>"
        + e(r["inspection_id"])
        + "　·　融合原判 "
        + e(f.get("quality_status") or "未融合")
        + "　·　复核记录 "
        + str(len(r["review_history"]))
        + " 条</b><br>"
        + e(r["inspection_summary"])
        + "<br>"
        + e(r["handling_suggestion"])
        + "</aside>"
    )
    h += block(
        "01　产品与任务",
        fields(
            {
                "任务号": r["inspection_id"],
                "运行号": r["run_id"],
                "产品编号": p["product_id"],
                "类型": p["product_type"],
                "型号": p["product_model"],
                "批次": p["batch_id"],
                "关联类型": p["pairing_type"],
                "检测时间（模拟事件使用模拟时钟）": r["inspection_time"],
                "生成时间": r["generated_at"],
            }
        ),
    )
    h += block("02　视觉检测", v) + block("03　尺寸测量", m) + block("04　音频检测", a)
    h += block(
        "05　多模态融合",
        fields(
            {
                "融合原判": f.get("quality_status"),
                "规则": f.get("rule"),
                "复核原因": f.get("review_reason"),
                "融合所用原始分数": {
                    k: d.get("score")
                    for k, d in f.get("raw", {}).items()
                    if k in ("visual", "audio")
                },
            }
        ),
    )
    h += block(
        "06　质量诊断与处置",
        fields(
            {
                "诊断摘要": r["inspection_summary"],
                "综合置信指标（非概率）": r["confidence_score"],
                "指标口径": "复算一致、尺寸与必要规则齐全时取融合输入中视觉和音频置信度的较小值，缺值或条件不足记零。低于 0.60 强制复核，自动建议关闭。",
                "门控": r["reasons"],
                "待核原因假设": [
                    c["hypothesis"] + " [" + c["citation"] + "]"
                    for c in r["possible_causes"]
                ]
                or "证据不足，不推断根因",
                "建议": r["handling_suggestion"],
                "需人工复核": r["review_required"],
            }
        ),
    )
    h += block(
        "07　知识引用与原文",
        "".join(
            "<p>"
            + e(" · ".join(d[k] for k in ("id", "title", "section", "location")))
            + "</p><article>"
            + e(d["text"])
            + "</article>"
            for d in r["evidence_sources"]
        )
        or "知识不足",
    )
    h += block(
        "08　人工复核意见",
        "".join(
            "<p>"
            + e(
                " · ".join(x[k] for k in ["stamp", "reviewer", "conclusion", "opinion"])
            )
            + "</p>"
            for x in r["review_history"]
        )
        or "待填写，尚无人工结论",
    )
    return h + block("09　报告与模型版本", fields(r["versions"])) + "</body></html>"
