from settings import *
from collections import Counter

f = project("03-3", "multimodal-fusion")
rows = read(f / "datasets/synthetic_pairs/manifest.json")
vs = read(f / "local/visual.json")
aa = read(f / "local/audio.json")
assert len(rows) == len(vs) == len(aa)


def evaluate(split):
    out = []
    for r, v, a in zip(rows, vs, aa):
        if r["split"] != split:
            continue
        nv = v["status"] == "NG"
        na = a["status"] == "ABNORMAL"
        s = min(v["confidence"] or 0, a["confidence"] or 0)
        out.append(
            dict(
                uid=r["inspection_id"],
                score=s,
                eligible=nv == na and not a["manual_review"],
                correct=int(nv) == r["target"],
            )
        )
    return out


valid = evaluate("valid")


def stats(rs, t):
    subset = [x for x in rs if x["eligible"] and x["score"] >= t]
    return dict(
        t=t,
        n=len(subset),
        coverage=len(subset) / len(rs),
        correct=sum(x["correct"] for x in subset),
        accuracy=sum(x["correct"] for x in subset) / len(subset) if subset else None,
    )


grid = [stats(valid, i / 100) for i in range(80, 101)]
candidates = [x for x in grid if x["n"] >= 30 and x["accuracy"] >= 0.95]
best = min(candidates, key=lambda x: (-x["n"], x["t"])) if candidates else None
t = best["t"] if best else 1.01
test = evaluate("test")
write(
    "outputs/calibration.json",
    dict(
        auto=t,
        forced=cfg["floor"],
        grid=grid,
        valid=len(valid),
        test=len(test),
        selected=best,
        heldout=stats(test, t),
        pairing_type="synthetic",
        source=sha((f / "datasets/synthetic_pairs/manifest.json").read_bytes()),
    ),
)
write("outputs/gate_rows.json", valid + test)
print(best, stats(test, t))
