from pathlib import Path
import os, json, hashlib, urllib.request as http

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)


def read(p):
    return json.loads(Path(p).read_text("utf8"))


def write(p, x):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False), "utf8")


def sha(x):
    return hashlib.sha256(x).hexdigest()


def project(prefix, folder):
    env = prefix.replace("-", "_")
    if env in os.environ:
        return Path(os.environ[env])
    return next(ROOT.parents[1].glob("工单" + prefix + "-*")) / folder


def req(url, payload=None, timeout=60):
    if isinstance(payload, dict):
        payload = json.dumps(payload).encode()
    with http.urlopen(
        http.Request(
            url,
            data=payload,
            headers={
                "Content-Type": (
                    "application/json"
                    if not isinstance(payload, bytes) or payload.startswith(b"{")
                    else "application/x-www-form-urlencoded"
                )
            },
        ),
        timeout=timeout,
    ) as r:
        return r.read()


def ask(url, payload=None, timeout=60):
    return json.loads(req(url, payload, timeout))


cfg = read("configs/model.json")
for name in [
    "local",
    "outputs",
    "docs",
    "schemas",
    "web",
    "tests",
    "knowledge_base/documents",
    "knowledge_base/chunks",
    "knowledge_base/metadata",
]:
    Path(name).mkdir(parents=True, exist_ok=True)
