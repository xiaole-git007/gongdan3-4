from src.tools import *
import sys

for uid in read("configs/cases.json").values():
    if uid in ["MISSING", "UNKNOWN"]:
        continue
    trace = []

    def record(name, fn, *args):
        t = dict(time=now(), tool=name, input=args)
        trace.append(t)
        try:
            t["output"] = fn(*args)
            return t["output"]
        except Exception as err:
            t["exception"] = str(err)
            raise
        finally:
            write("local/" + uid + ".trace.json", trace)

    if uid == "MEASURE":
        s = dict(size=record("measurement", measure))
    else:
        e = record("event", event, uid)
        r = e["raw"]
        s = dict(
            event=e,
            visual=record("visual", camera, uid, r["visual"]),
            audio=record("audio", listen, uid, r["audio"]),
            fusion=record("fusion", fuse, r),
        )
    s.update(trace=trace, collected=now())
    write("local/" + uid + ".json", s)
    print(uid, "OK", flush=True)
