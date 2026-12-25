from settings import *
from urllib.parse import urlencode
import httpx, re
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat()


def event(uid):
    if not re.fullmatch("SIM-TEST-[0-9]{4}", uid):
        raise ValueError("限制为已登记测试事件")
    x = ask(cfg["fusion"] + "/events/" + uid, timeout=8)
    if x["inspection_id"] != uid or x["pairing_type"] != "synthetic":
        raise ValueError("关联失败")
    return {
        k: x[k]
        for k in (
            "raw",
            "inspection_id",
            "pairing_type",
            "pair_version",
            "rule_version",
            "quality_status",
            "review_reason",
            "conflict_detected",
            "manual_review",
            "rule",
            "measurement_status",
        )
    }


def camera(uid, v):
    image = req(cfg["fusion"] + "/media/" + uid + "/visual")
    r = httpx.post(
        cfg["visual"] + "/api/inspect",
        data={"dataset_id": "D03", "sample_id": v["result_id"]},
        files={"file": ("casting.jpg", image, "image/jpeg")},
        timeout=40,
    )
    r.raise_for_status()
    x = r.json()
    h = x["inspection_result"]["heatmap"]
    if not re.fullmatch("/results/[a-f0-9]+-heat.png", h):
        raise ValueError("热图地址错误")
    heat = req(cfg["visual"] + h)
    for b in [image, heat]:
        Path("local/" + sha(b)).write_bytes(b)
    return dict(result=x, image=sha(image), heat=sha(heat))


def measure():
    return ask(
        cfg["visual"] + "/api/inspect",
        urlencode(
            dict(
                dataset_id="MEASURE",
                sample_id="object_01_a.jpg",
                low=85.5,
                high=85.7,
                roi="740,535,275,375",
            )
        ).encode(),
    )


def listen(uid, a):
    id = a["result_id"]
    if not re.fullmatch("D04_[0-9]{5}", id):
        raise ValueError("音频编号错误")
    x = ask(cfg["audio"] + "/api/detect/" + id)
    wav = req(cfg["fusion"] + "/media/" + uid + "/audio")
    Path("local/" + sha(wav)).write_bytes(wav)
    return {
        k: x[k]
        for k in (
            "sample_id",
            "prediction",
            "model_version",
            "service_version",
            "segments",
        )
    } | dict(wav=sha(wav))


def fuse(raw):
    return ask(cfg["fusion"] + "/fuse", raw)["fusion_result"]


def verified_blob(key):
    if not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("摘要不合法")
    b = Path("local/" + key).read_bytes()
    if sha(b) != key:
        raise ValueError("证据摘要不符")
    return b
