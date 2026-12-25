from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from .agent import diagnose, rag, Job
from . import archive
from .report import html
from .schema import Review, Report
from .tools import verified_blob
from settings import *
from html import escape
from contextlib import asynccontextmanager

cases = read("configs/cases.json")


@asynccontextmanager
async def startup(app):
    runs = {x["run"] for x in archive.runs()}
    for uid in cases.values():
        d = read("outputs/examples/" + uid + ".json")
        if d["run_id"] not in runs:
            archive.store(d)
    yield


app = FastAPI(title="质检实验室 · 诊断与报告", version="1.1", lifespan=startup)


@app.exception_handler(KeyError)
async def missing(request, err):
    return PlainTextResponse("记录不存在", 404)


@app.get("/api/cases")
def catalog():
    return dict(cases=cases, runs=archive.runs())


@app.post("/api/diagnose", response_model=Report)
def run(job: Job):
    if not job.live and job.inspection_id not in cases.values():
        raise HTTPException(404, "请使用实时模式")
    try:
        x = diagnose(job)
    except ValueError as err:
        raise HTTPException(422, str(err))
    archive.store(x)
    return x


@app.get("/api/report/{rid}", response_model=Report)
def report(rid: str):
    return archive.get(rid)


@app.get("/api/download/{rid}/{kind}")
def download(rid: str, kind: str):
    x = archive.get(rid)
    if kind not in ["html", "json"]:
        raise HTTPException(404)
    data = html(x) if kind == "html" else json.dumps(x, ensure_ascii=False, indent=2)
    return Response(
        data,
        media_type="text/html" if kind == "html" else "application/json",
        headers={
            "Content-Disposition": 'attachment; filename="'
            + x["inspection_id"]
            + "-"
            + rid[:8]
            + "."
            + kind
            + '"'
        },
    )


@app.post("/api/review/{rid}", response_model=Report)
def review(rid: str, form: Review):
    try:
        return archive.add(rid, form)
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.get("/api/media/{rid}/{kind}")
def media(rid: str, kind: str):
    x = archive.get(rid)
    try:
        if kind == "wav":
            key = x["audio_findings"][0][kind]
        elif kind in ("heat", "image"):
            key = x["visual_findings"][0][kind]
        else:
            raise KeyError()
        return Response(
            verified_blob(key),
            media_type={"image": "image/jpeg", "heat": "image/png", "wav": "audio/wav"}[
                kind
            ],
        )
    except (IndexError, OSError, ValueError):
        raise HTTPException(404, "原件不在本地")


@app.get("/api/trace/{rid}")
def trace(rid: str):
    x = archive.get(rid)
    for folder in ["local", "outputs"]:
        p = Path(folder + "/traces") / (x["run_id"] + ".json")
        if p.exists():
            return read(p)
    return []


@app.get("/api/search")
def search(q: str = Query(min_length=1, max_length=160)):
    try:
        return rag.search(q)
    except Exception:
        raise HTTPException(503, "本地向量服务不可用或索引失效")


@app.get("/api/source/{key}", response_class=HTMLResponse)
def source(key: str):
    x = next((d for d in rag.docs if d["id"] == key), None)
    if not x:
        raise KeyError(key)
    d = rag.sources[x["doc"]]
    p = Path("knowledge_base/documents") / (x["doc"] + Path(d["path"]).suffix)
    if sha(p.read_bytes()) != d["sha256"]:
        raise HTTPException(409, "原文版本异常")
    if p.suffix == ".json":
        data = read(p)
        for k in x["location"].strip("/").split("/"):
            data = data[int(k) if k.isdigit() else k]
        text = json.dumps(data, ensure_ascii=False, indent=2)
    else:
        start, end = [int(z[1:]) for z in x["location"].split("-")]
        text = "\n".join(
            f"{i}　{l}"
            for i, l in enumerate(p.read_text("utf8").splitlines(), 1)
            if start <= i <= end
        )
    return (
        "<meta charset=utf-8><style>body{max-width:850px;margin:6% auto;padding:15px;font:16px/1.9 sans-serif;color:#193445;overflow-wrap:anywhere}pre{background:#eaf6f4;padding:20px;white-space:pre-wrap}</style><h2>"
        + escape(x["title"] + " · " + x["section"])
        + "</h2>"
        + escape(d["path"] + "　" + x["location"])
        + "<pre>"
        + escape(text)
        + "</pre>教学资料 · "
        + d["git"]
        + "<br>SHA-256　"
        + d["sha256"]
    )


@app.get("/api/evaluation")
def evaluation():
    return {
        k: read("outputs/" + k + ".json")
        for k in ["calibration", "rag", "agent"]
        if Path("outputs/" + k + ".json").exists()
    }


@app.get("/api/ledger.csv")
def ledger():
    """导出所有运行及历次复核，未填写时保留空列。"""
    import csv, io

    stream = io.StringIO(newline="")
    out = csv.writer(stream)
    out.writerow(
        [
            "任务",
            "运行编号",
            "生成时间",
            "诊断",
            "综合指标",
            "冲突",
            "修订号",
            "复核时间",
            "复核人",
            "意见",
            "依据",
        ]
    )

    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    with archive.connection() as c:
        for row in c.execute(
            """SELECT uid,p.run,json_extract(body,'$.generated_at'),json_extract(body,'$.quality_level'),
            json_extract(body,'$.confidence_score'),coalesce(json_extract(body,'$.fusion_result.conflict_detected'),0),
            revision,stamp,reviewer,conclusion,opinion FROM reports p LEFT JOIN reviews r ON p.run=r.run
            ORDER BY p.rowid DESC,revision"""
        ):
            out.writerow(map(safe, row))
    return Response(
        stream.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=reviews.csv",
            "Cache-Control": "no-store",
        },
    )


app.mount("/", StaticFiles(directory="web", html=True))
