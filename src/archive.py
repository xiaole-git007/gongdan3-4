from src.schema import *
from src.tools import now
import sqlite3
from contextlib import contextmanager

db = Path("local/reviews.sqlite")


@contextmanager
def connection():
    c = sqlite3.connect(db, timeout=8)
    c.row_factory = sqlite3.Row
    try:
        with c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS reports(run TEXT PRIMARY KEY,uid TEXT,body TEXT)"
            )
            c.execute(
                "CREATE TABLE IF NOT EXISTS reviews(run TEXT,revision INTEGER,stamp TEXT,reviewer TEXT,opinion TEXT,conclusion TEXT,PRIMARY KEY(run,revision))"
            )
            yield c
    finally:
        c.close()


def store(x):
    data = Report.model_validate(x)
    with connection() as c:
        c.execute(
            "INSERT INTO reports VALUES(?,?,?)",
            (data.run_id, data.inspection_id, data.model_dump_json()),
        )


def get(run):
    with connection() as c:
        row = c.execute("SELECT body FROM reports WHERE run=?", (run,)).fetchone()
        if not row:
            raise KeyError(run)
        r = json.loads(row["body"])
        r["review_history"] = [
            dict(x)
            for x in c.execute(
                "SELECT * FROM reviews WHERE run=? ORDER BY revision", (run,)
            )
        ]
        return r


def runs():
    with connection() as c:
        return [
            dict(x)
            for x in c.execute(
                """SELECT run,uid,json_extract(body,'$.generated_at') AS stamp,
 json_extract(body,'$.quality_level') AS level,
 json_extract(body,'$.confidence_score') AS score,
 coalesce(json_extract(body,'$.fusion_result.conflict_detected'),0) AS conflict,
 (SELECT count(*) FROM reviews WHERE reviews.run=reports.run) AS revisions
 FROM reports ORDER BY rowid DESC"""
            )
        ]


def add(run, r):
    with connection() as c:
        c.execute("BEGIN IMMEDIATE")
        if not c.execute("SELECT 1 FROM reports WHERE run=?", (run,)).fetchone():
            raise KeyError(run)
        if (
            c.execute("SELECT count(*) FROM reviews WHERE run=?", (run,)).fetchone()[0]
            != r.revision
        ):
            raise ValueError("修订号已过期，请刷新")
        c.execute(
            "INSERT INTO reviews VALUES(?,?,?,?,?,?)",
            (run, r.revision + 1, now(), r.reviewer, r.opinion, r.conclusion),
        )
    return get(run)
