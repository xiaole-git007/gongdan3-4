"""Verify factual statements against archived tool results, independently of the generator."""

from settings import *


def check(report):
    uid = report["inspection_id"]
    snapshot = Path("local/" + uid + ".json")
    raw = read(snapshot) if snapshot.exists() else {}
    f = raw.get("fusion", {})
    cv = raw.get("visual", {}).get("result", {}).get("inspection_result", {})
    a = raw.get("audio", {}).get("prediction", {})
    m = f.get("raw", {}).get("measurement")
    if "size" in raw:
        m = raw["size"]["inspection_result"]["measurements"][0]
    complete = bool(cv and a and m and f)
    over = m and (
        m["measured_mm"] < m["tolerance_min_mm"]
        or m["measured_mm"] > m["tolerance_max_mm"]
    )
    refs = {h["id"]: h["text"] for h in report["evidence_sources"]}
    db = {x["id"]: x["text"] for x in read("knowledge_base/chunks/records.json")}
    rules = {
        "铸件外观分类异常": cv.get("status") == "NG"
        and "不能推定裂纹位置" in refs.get("B-04", ""),
        "外观分类正常": cv.get("status") == "OK",
        "模拟尺寸在公差内": bool(
            m
            and not over
            and m.get("model_version") == "fixture-v1"
            and "20±0.1 mm" in refs.get("C-38", "")
        ),
        "尺寸超差": bool(over and "M-30" in refs),
        "原始音频判异常": a.get("raw_status") == "abnormal"
        and "不能直接用作故障根因" in refs.get("B-23", ""),
        "音频原始判定正常": a.get("raw_status") == "normal",
        "音频上游拒识": a.get("manual_review", False),
        "视觉与音频冲突": f.get("conflict_detected", False) and "F-36" in refs,
        "模拟 OK 建议": complete
        and f["quality_status"] == "OK"
        and report["review_required"],
        "证据不足": not complete,
        "知识不足": not refs,
    }
    for claim in report["inspection_summary"].strip("。").split("。"):
        yield dict(
            uid=uid, claim=claim, supported=rules.get(claim.split("，")[0], False)
        )
    for cause in report["possible_causes"]:
        cite = cause["citation"]
        yield dict(
            uid=uid,
            claim=cause["hypothesis"],
            supported=refs.get(cite) == db[cite]
            and cause["hypothesis"].split("仅")[0] in db[cite]
            and cause["observed"] == raw["visual"]["result"]["sample_id"],
        )


if __name__ == "__main__":
    data = [r for p in Path("outputs/examples").glob("*.json") for r in check(read(p))]
    out = dict(count=len(data), correct=sum(x["supported"] for x in data), records=data)
    write("outputs/claims.json", out)
    print(out["correct"], out["count"])
    assert out["correct"] == out["count"]
