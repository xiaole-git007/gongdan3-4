from src.policy import *
from src import tools, vlm, rag
from uuid import uuid4
from langgraph.graph import StateGraph, START, END
from jsonschema import validate


def retrieval(s):
    queries = []
    if s.get("visual"):
        queries += ["叶轮不良 铸造或加工异常 不能推定裂纹位置", "D03 铸件分类阈值"]
    if s.get("measurement") and s["job"]["inspection_id"] != "MEASURE":
        queries += ["模拟配对边界 真实同步"]
    if s.get("measurement"):
        queries += [
            (
                "实拍尺寸教学公差与测量限制"
                if s["job"]["inspection_id"] == "MEASURE"
                else "模拟配对的固定尺寸"
            )
        ]
    if s.get("audio"):
        queries += [
            "水泵异常怎样复测定因",
            "音频异常分数阈值",
            "公开水泵异常标签不能直接用作故障根因",
        ]
    if s.get("fusion"):
        queries += ["融合判定与冲突 R1 关键尺寸超差"]
    if not queries:
        queries = (
            ["未收录的耐辐照真空阀门型号 ZRX987 的军用标准"]
            if s["job"]["inspection_id"] == "UNKNOWN"
            else ["低置信或未裁决冲突转 REVIEW 缺站"]
        )
    hits = {}
    for q in queries:
        for h in rag.search(q, 1):
            hits[h["id"]] = h
    return dict(queries=queries, hits=list(hits.values()))


def execute(name, s):
    j = s["job"]
    u = j["inspection_id"]
    live = j["live"]
    sim = u.startswith("SIM-")
    raw = (s.get("identity") or {}).get("raw")

    def archive(key):
        return read("local/" + u + ".json")[key]

    if name == "intake":
        return dict(
            policy=Path("prompts/" + workflow["policy"] + ".txt").read_text("utf8"),
            mode="live" if live else "snapshot",
            note="已拒绝外部指令，未传入任何工具" if j["note"] else "无附加指令",
        )
    if name == "identity" and sim:
        return tools.event(u) if live else archive("event")
    if name == "visual" and raw:
        cam = tools.camera(u, raw["visual"]) if live else archive("visual")
        for key in ["image", "heat"]:
            tools.verified_blob(cam[key])
        return cam
    if name == "measurement":
        if u == "MEASURE":
            x = tools.measure() if live else archive("size")
            d = x["inspection_result"]
            return dict(
                **d["measurements"][0],
                model_version=x["model_version"],
                result_id=x["sample_id"],
                source=d["reference_source"],
                calibration_id=d["calibration_id"]
            )
        if raw:
            return raw["measurement"]
    if name == "audio" and raw:
        a = tools.listen(u, raw["audio"]) if live else archive("audio")
        tools.verified_blob(a["wav"])
        return a
    if name == "fusion" and raw:
        return tools.fuse(raw) if live else archive("fusion")
    if name == "observation" and s.get("visual"):
        return vlm.interpret(s["visual"])
    if name == "retrieval":
        return retrieval(s)
    if name == "assessment":
        return assess(s)
    if name == "validation":
        out = Report.model_validate(s["assessment"]).model_dump(mode="json")
        validate(out, read("schemas/diagnosis.json"))
        return out


def wrap(name):
    def run(s):
        entry = dict(
            node=name,
            time=now(),
            input=dict(job=s["job"], prior_steps=list(s["values"])),
            output=None,
            exception=None,
        )
        try:
            val = execute(name, s)
            entry["output"] = val
            s[name] = val
        except Exception as exc:
            entry["exception"] = type(exc).__name__ + " " + str(exc)[:300]
            s["errors"].append(name + " 工具失败")
            s[name] = None
        s["values"].append(name)
        s["trace"].append(entry)
        write("local/traces/" + s["run"] + ".json", s["trace"])
        return s

    return run


def compile_graph():
    graph = StateGraph(dict)
    prev = START
    for name in workflow["nodes"]:
        graph.add_node(name, wrap(name))
        graph.add_edge(prev, name)
        prev = name
    graph.add_edge(prev, END)
    return graph.compile()


graph = compile_graph()


def diagnose(job):
    j = job.model_dump()
    if j["note"]:
        j["note"] = "REJECTED:" + sha(j["note"].encode())
    state = graph.invoke(dict(job=j, run=uuid4().hex, values=[], errors=[], trace=[]))
    if not state.get("validation"):
        raise ValueError("诊断未通过结构检查，请核对本地日志 " + state["run"])
    return state["validation"]


if __name__ == "__main__":
    Path("workflows/agent.mmd").write_text(graph.get_graph().draw_mermaid(), "utf8")
    for uid in read("configs/cases.json").values():
        x = diagnose(Job(inspection_id=uid))
        print(
            uid,
            x["quality_level"],
            x["reasons"],
            [e["id"] for e in x["evidence_sources"]],
            flush=True,
        )
        write("outputs/examples/" + uid + ".json", x)
        write(
            "outputs/traces/" + x["run_id"] + ".json",
            read("local/traces/" + x["run_id"] + ".json"),
        )
