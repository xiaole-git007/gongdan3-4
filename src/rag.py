from settings import *
import re, numpy as np
from functools import lru_cache

kb = Path("knowledge_base")
docs = read(kb / "chunks/records.json")
sources = read(kb / "metadata/sources.json")


def corpus_hash():
    data = [kb / "chunks/records.json", kb / "metadata/sources.json"]
    for code, d in sources.items():
        p = kb / "documents" / (code + Path(d["path"]).suffix)
        if sha(p.read_bytes()) != d["sha256"]:
            raise ValueError("来源摘要不一致")
        data.append(p)
    return sha(b"".join(x.read_bytes() for x in data))


def embed(texts):
    a = ask(
        cfg["ollama"] + "embed",
        dict(model=cfg["embed"], input=texts, keep_alive="10m"),
        180,
    )
    x = np.array(a["embeddings"], dtype="float32")
    return x / np.maximum(1e-12, np.linalg.norm(x, axis=1, keepdims=True))


def tokens(s):
    return [
        m.group(1) or m.group(0)
        for m in re.finditer(r"[a-z0-9]+|(?=([一-鿿]{2}))", s.lower())
    ]


def content(d):
    return d["section"] + " " + d["defect"] + " " + d["text"]


def build():
    x = embed([content(d) for d in docs])
    path = kb / "vectors.npy"
    np.save(path, x)
    tag = next(
        m for m in ask(cfg["ollama"] + "tags")["models"] if m["name"] == cfg["embed"]
    )
    write(
        kb / "index.json",
        dict(
            model=cfg["embed"],
            digest=tag["digest"],
            version=cfg["kb"],
            shape=x.shape,
            source_hash=corpus_hash(),
            vectors_hash=sha(path.read_bytes()),
        ),
    )


@lru_cache
def index():
    from rank_bm25 import BM25Okapi

    info = read(kb / "index.json")
    path = kb / "vectors.npy"
    if (
        info["source_hash"] != corpus_hash()
        or info["vectors_hash"] != sha(path.read_bytes())
        or info["model"] != cfg["embed"]
        or info["version"] != cfg["kb"]
    ):
        raise ValueError("请重建索引")
    return np.load(path), BM25Okapi([tokens(content(d)) for d in docs])


@lru_cache(maxsize=128)
def search(query, k=3):
    vectors, bm = index()
    words = tokens(query)
    if not words:
        return []
    codes = re.findall(r"(?i)[a-z]+[-_]?\d{2,}", query)
    if any(not any(c.lower() in content(x).lower() for x in docs) for c in codes):
        return []
    if any(
        w in query
        for w in (
            "国标",
            "军标",
            "国家标准",
            "正式标准",
            "强制性标准",
            "军用标准",
            "ISO ",
            "GB/",
        )
    ):
        return []
    lex = bm.get_scores(words)
    dense = vectors @ embed([query])[0]

    def ranks(x):
        return np.argsort(np.argsort(-x, kind="stable")) + 1

    score = 1 / (10 + ranks(lex)) + 1 / (10 + ranks(dense))
    # Prefer evidence with long exact phrases or explicit physical units.
    def specificity(row):
        text=content(row)
        phrase=any(query[j:j+5] in text for j in range(len(query)-4))
        numeric=bool(re.search("尺寸|公差|孔径|长度",query) and re.search(r"\d\s*mm",text,re.I))
        return 0.018*phrase + 0.022*numeric
    priority=score+np.array([specificity(row) for row in docs])
    return [
        dict(**docs[i], rrf=float(score[i]), dense=float(dense[i]), bm25=float(lex[i]))
        for i in np.argsort(-priority,kind="stable")
        if lex[i] > 0
        and dense[i] > 0.28
        and all(c.lower() in content(docs[i]).lower() for c in codes)
    ][:k]


if __name__ == "__main__":
    build()
