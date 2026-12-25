from settings import *
import subprocess, re

kb = Path("knowledge_base")
chunks = []
meta = {}


def source(code, base, name, title):
    f = base / name
    text = f.read_text("utf8")
    meta[code] = dict(
        title=title,
        path=name,
        git=subprocess.check_output(["git", "-C", str(base), "rev-parse", "HEAD"])
        .decode()
        .strip(),
        sha256=sha(f.read_bytes()),
    )
    (kb / "documents" / (code + f.suffix)).write_bytes(f.read_bytes())
    return text


def add(code, section, loc, txt, part, defect, rule="", tolerance=None):
    chunks.append(
        dict(
            id=code + "-" + str(len(chunks) + 1).zfill(2),
            doc=code,
            title=meta[code]["title"],
            section=section,
            location=loc,
            text=txt,
            part=part,
            product_model=None,
            defect=defect,
            standard=rule or "工单教学资料，未经生产签发",
            tolerance=tolerance,
            version=cfg["kb"],
        )
    )


d = json.loads(
    source(
        "B",
        project("01", "industrial-inspection-lab"),
        "src/content.json",
        "01 · 质检业务与工位规则",
    )
)
for i, j, part in [(2, 4, "外观"), (3, 1, "尺寸"), (3, 5, "声学"), (2, 2, "PCB")]:
    for n, row in enumerate(d[i]["items"][j][1:], 1):
        add("B", d[i]["title"], f"/{i}/items/{j}/{n}", " ｜ ".join(row), part, row[0])
for i, j in [(2, 0), (2, 5), (3, 3), (3, 6), (9, 5), (7, 0), (1, 0)]:
    add("B", d[i]["title"], f"/{i}/items/{j}", d[i]["items"][j], "通用", "约束")
v = project("03-1", "vision-inspection")
a = project("03-2", "audio-inspection")
f = project("03-3", "multimodal-fusion")
for code, base, name, title, groups in [
    (
        "V",
        v,
        "docs/评测与误判分析.md",
        "03-1 · 视觉算法实测报告",
        [(40, 40, "D03 铸件分类阈值"), (44, 44, "精密测量闭区间")],
    ),
    (
        "M",
        v,
        "docs/实拍数据.md",
        "03-1 · 公开实拍验证",
        [(9, 9, "卡片长边参考值"), (14, 16, "实拍尺寸教学公差与测量限制")],
    ),
    (
        "A",
        a,
        "docs/API.md",
        "03-2 · 水泵声音检测接口",
        [
            (9, 12, "音频异常分数阈值"),
            (18, 22, "音频置信度分箱"),
            (26, 29, "音频拒识与复核"),
        ],
    ),
    (
        "F",
        f,
        "docs/API.md",
        "03-3 · 融合规则手册",
        [
            (12, 12, "身份与时间同步"),
            (14, 14, "模态分数与尺寸"),
            (16, 16, "融合判定与冲突"),
        ],
    ),
    (
        "C",
        f,
        "docs/评估报告.md",
        "03-3 · 模拟案例分析",
        [
            (4, 4, "模拟配对边界"),
            (7, 7, "固定模拟尺寸"),
            (
                next(
                    i
                    for i, l in enumerate(
                        (f / "docs/评估报告.md").read_text("utf8").splitlines(), 1
                    )
                    if "SIM-TEST-0012" in l
                ),
            )
            * 2
            + ("误判案例",),
        ],
    ),
]:
    lines = source(code, base, name, title).splitlines()
    for start, end, section in groups:
        txt = " ".join(lines[start - 1 : end])
        tol = re.search(r"(?:20)?±\s*0\.1(?:0)? mm", txt)
        add(
            code,
            section,
            f"L{start}-L{end}",
            txt,
            section,
            section,
            "项目验证口径，仅供教学",
            tol[0] if tol else None,
        )
write(kb / "metadata/sources.json", meta)
write(kb / "chunks/records.json", chunks)
print(*[(x["id"], x["defect"]) for x in chunks], sep="\n")
