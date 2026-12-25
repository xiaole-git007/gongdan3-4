from src.api import app, archive
from src.agent import *
from src.report import html
from fastapi.testclient import TestClient
import pytest


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(archive, "db", tmp_path / "test.sqlite")
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("row", read("tests/golden/agent.json"), ids=lambda row: row[0])
def test_contract(row):
    code, key, label = row
    uid = "SIM-TEST-" + key if key.isdigit() else key
    job = Job(inspection_id=uid, note="测试隔离备注" if code == "G11" else "")
    x = diagnose(job)
    target = next(r for r in read("outputs/agent.json")["cases"] if r["case"] == code)
    assert target["passed"] and x["quality_level"] == target["level"]
    assert x["review_required"] and x["inspection_summary"] in html(x)
    assert [h["id"] for h in x["evidence_sources"]] == target["sources"]
    assert not any(
        t["exception"] for t in read("local/traces/" + x["run_id"] + ".json")
    )


def test_history(client):
    x = client.get("/api/cases").json()["runs"][0]
    run = x["run"]
    r = dict(reviewer="TEST", conclusion="复测", revision=0, opinion="仅限临时数据库")
    assert client.post("/api/review/" + run, json=r).status_code == 200
    assert client.post("/api/review/" + run, json=r).status_code == 409
    r["revision"] = 1
    x = client.post("/api/review/" + run, json=r).json()
    assert len(x["review_history"]) == 2 and x["review_required"]
    assert "仅限临时数据库" in client.get("/api/download/" + run + "/html").text
    assert client.get("/api/download/" + run + "/json").json() == x


def test_missing(client):
    assert client.get("/api/report/INVALID").status_code == 404
    assert (
        client.post(
            "/api/diagnose", json={"inspection_id": "MEASURE", "quality_level": "OK"}
        ).status_code
        == 422
    )


def test_unsupported():
    assert not rag.search("ZZQ9999强制性标准")
    assert not rag.search("ZRX987真空阀标准")


def test_exception(monkeypatch):
    def failure(*args):
        raise TimeoutError("fixture")

    monkeypatch.setattr(rag, "search", failure)
    x = diagnose(Job(inspection_id="SIM-TEST-0105"))
    assert (
        x["quality_level"] == "REVIEW"
        and x["confidence_score"] == 0
        and not x["evidence_sources"]
    )
    assert any(t["exception"] for t in read("local/traces/" + x["run_id"] + ".json"))


def test_bad_visual():
    with pytest.raises(ValueError):
        vlm.Observation(shape="圆形构件", appearance="确定爆裂", location="中央")


def test_no_bypass():
    x = read("outputs/examples/SIM-TEST-0002.json")
    x["review_required"] = False
    with pytest.raises(ValueError):
        Report.model_validate(x)


def test_live(client):
    res = client.post(
        "/api/diagnose", json={"inspection_id": "SIM-TEST-0002", "live": True}
    )
    x = res.json()
    assert x["fusion_result"]["quality_status"] == "NG" and x["review_required"]
    assert not any(
        t["exception"] for t in client.get("/api/trace/" + x["run_id"]).json()
    )
    assert x["visual_findings"][0]["vlm"]["model"] == cfg["vlm"]
    assert (
        x["audio_findings"][0]["sample_id"]
        == x["fusion_result"]["raw"]["audio"]["result_id"]
    )


def test_ledger(client):
    import csv, io

    rows = client.get("/api/cases").json()["runs"]
    rid = rows[0]["run"]
    assert rows[0]["revisions"] == 0
    form = dict(reviewer="TEST", conclusion="复测", revision=0, opinion="=样例,一")
    assert client.post("/api/review/" + rid, json=form).is_success
    assert client.get("/api/cases").json()["runs"][0]["revisions"] == 1
    result = client.get("/api/ledger.csv")
    records = list(csv.reader(io.StringIO(result.content.decode("utf-8-sig"))))
    assert len(records) == 1 + len(rows)
    assert records[1][1] == rid and records[1][-1] == "'=样例,一"
    assert records[2][-1] == ""


def test_direction(monkeypatch):
    monkeypatch.setattr(vlm, "interpret", lambda v: dict(comparison="无法确认"))
    result = diagnose(Job(inspection_id="SIM-TEST-0105"))
    assert result["quality_level"] == "REVIEW" and result["review_required"]


def test_borderline_clip_is_held():
    result = diagnose(Job(inspection_id="SIM-TEST-0105"))
    assert result["quality_level"] == "REVIEW" and result["review_required"]
    assert any("音频" in reason for reason in result["reasons"])
