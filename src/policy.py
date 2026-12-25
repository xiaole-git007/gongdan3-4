from src.schema import *
from src.tools import now

cal = read("outputs/calibration.json")
workflow = read("workflows/graph.json")


def benchmark(r, cam, aud, f):
    d = workflow["score_drift_limit"]
    v, a = r["visual"], r["audio"]
    cv = cam["result"]
    ac = aud["prediction"]
    return (
        f["raw"] == r
        and v["result_id"] == cv["sample_id"]
        and cv["model_version"] == v["model_version"]
        and cv["inspection_result"]["status"] == v["status"]
        and abs(cv["inspection_result"]["confidence"] - v["confidence"]) <= d
        and a["result_id"] == aud["sample_id"]
        and a["model_version"] == aud["model_version"]
        and abs(ac["anomaly_score"] - a["score"]) <= d
        and ac["raw_status"].upper() == a["status"]
        and ac["manual_review"] == a["manual_review"]
        and ac["confidence"] == a["confidence"]
    )


def assess(s):
    e = s.get("identity") or {}
    r = e.get("raw", {})
    v = s.get("visual")
    a = s.get("audio")
    m = s.get("measurement")
    f = s.get("fusion") or {}
    obs = s.get("observation") or {}
    refs = (s.get("retrieval") or {}).get("hits", [])
    ids = {x["id"] for x in refs}
    why = list(s["errors"])
    uid = s["job"]["inspection_id"]
    demo = uid == "MEASURE"
    verified = False
    if r and v and a and f:
        verified = (
            benchmark(r, v, a, f)
            and e["quality_status"] == f["quality_status"]
            and e["inspection_id"] == uid
        )
        if not verified:
            why.append("复算与登记结果不一致")
    if not all([v, a, m, f]):
        why.append("缺少必要检测数据")
    if r and not {"B-04", "A-31", "F-36", "C-38"} <= ids:
        why.append("缺少适用工位规则")
    if not refs:
        why.append("知识不足，未找到适用依据")
    if demo and "M-30" not in ids:
        why.append("缺少示例公差来源")
    if v and obs.get("comparison") != "方向一致":
        why.append("视觉辅助解释须核对")
    if f.get("manual_review") or f.get("conflict_detected"):
        why.append(f.get("review_reason") or "模态冲突")
    if r:
        why.append("仅模拟配对，禁止生产放行")
    if demo:
        why.append("仅公开实拍测量演示，未提供计量证书")
    hard = False
    if m:
        value = m["measured_mm"]
        lo = m["tolerance_min_mm"]
        hi = m["tolerance_max_mm"]
        if lo > hi:
            raise ValueError("公差错序")
        hard = not lo <= value <= hi
        if hard:
            why.append("关键尺寸超出示例公差")
    score = (
        min(r["visual"]["confidence"] or 0, r["audio"]["confidence"] or 0)
        if verified and m and {"B-04", "A-31", "F-36", "C-38"} <= ids
        else 0.0
    )
    if score < cal["forced"]:
        why.append("低于 0.60，强制人工复核")
    elif score < cal["auto"]:
        why.append("校准未达到自动建议条件")
    level = "REVIEW"
    if hard:
        level = "NG"
    elif (
        verified
        and f["quality_status"] == "NG"
        and score >= 0.6
        and refs
        and not f["conflict_detected"]
    ):
        level = "NG"
    elif (
        verified
        and f["quality_status"] == "OK"
        and not f["manual_review"]
        and not f["conflict_detected"]
        and score >= 0.8
        and refs
        and obs.get("comparison") == "方向一致"
        and not s["errors"]
    ):
        level = "OK"
    causes = []
    lines = []
    if v:
        ng = v["result"]["inspection_result"]["status"] == "NG"
        lines.append("铸件外观分类异常，具体缺陷位置无法确认" if ng else "外观分类正常")
        if ng and "B-04" in ids:
            causes.append(
                dict(
                    hypothesis="铸造或加工异常仅为排查方向，需核对样板",
                    citation="B-04",
                    observed=v["result"]["sample_id"],
                )
            )
    if m:
        lines.append("尺寸超差" if hard else "模拟尺寸在公差内")
    if a:
        lines.append(
            "原始音频判异常，故障原因无法确认"
            if a["prediction"]["raw_status"] == "abnormal"
            else "音频原始判定正常"
        )
    if a and a["prediction"]["manual_review"]:
        lines.append("音频上游拒识")
    if f.get("conflict_detected"):
        lines.append(
            "视觉与音频冲突，保持原拦截并复核"
            if f["quality_status"] == "NG"
            else "视觉与音频冲突，暂停判定"
        )
    if not refs:
        lines.append("知识不足")
    if not v or not a or not m:
        lines.append("证据不足，无法给出整机结论")
    if level == "OK":
        lines.append("模拟 OK 建议，待人工确认")
    advice = ["人工核验原始证据和适用的已批准规范"]
    if hard:
        advice.append("隔离本次超差结果，使用可溯源量具复测")
    if "B-04" in ids:
        advice.append("比对叶轮样板并核对原图")
    if "B-13" in ids:
        advice.append("核对转速和负载，同工况复听复测")
    if not all([v, a, m]):
        advice.append("补齐缺失工位记录")
    return dict(
        inspection_id=uid,
        run_id=s["run"],
        inspection_time=r.get("timestamp"),
        generated_at=now(),
        product_info=dict(
            product_id=r.get("product_id"),
            product_model=None,
            batch_id=r.get("batch_id"),
            product_type=(
                "铸件图像 × 水泵音频" if r else "公开卡片长边" if demo else "未登记"
            ),
            pairing_type="synthetic" if r else "standalone" if demo else "incomplete",
        ),
        inspection_summary="。".join(lines) + "。",
        quality_level=level,
        visual_findings=[dict(**v, vlm=obs)] if v else [],
        measurement_findings=[m] if m else [],
        audio_findings=[a] if a else [],
        fusion_result=f,
        possible_causes=causes,
        evidence_sources=[{k: x[k] for k in Evidence.model_fields} for x in refs],
        confidence_score=score,
        handling_suggestion="。".join(advice) + "。",
        review_required=bool(why) or level == "REVIEW",
        reasons=why,
        versions=dict(
            report=cfg["report"],
            workflow=cfg["workflow"],
            knowledge=cfg["kb"],
            vlm=obs.get("model"),
            visual=v["result"]["model_version"] if v else None,
            audio=a["model_version"] if a else None,
            measurement=m.get("model_version") if m else None,
            fusion=f.get("rule_version"),
            prompt=cfg["prompt"],
        ),
        review_history=[],
    )
