const $ = (id) => document.getElementById(id),
  esc = (x) =>
    String(x ?? "—")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;"),
  pct = (x) => (x == null ? "未给出" : (x * 100).toFixed(2) + "%"),
  num = (x) => (x == null ? "—" : x.toFixed(4)),
  tag = (x) =>
    '<span class="tag ' +
    esc(x) +
    '">' +
    esc(x === "REVIEW" ? "待复核" : x) +
    "</span>",
  dump = (x) => "<pre>" + esc(JSON.stringify(x, null, 2)) + "</pre>";
let cat,
  d,
  seq = 0,
  busy = false;
async function api(path, data) {
  let res = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  if (!res.ok)
    throw Error(
      res.status === 409
        ? "记录已更新，请刷新"
        : res.status === 503
          ? "本地模型服务不可用"
          : res.status === 422
            ? "输入校验失败，请检查内容"
            : "未能读取，请核对服务和编号",
    );
  return res.json();
}
function toast(msg) {
  $("toast").hidden = !msg;
  $("toast").textContent = msg;
}
function ref(x) {
  return (
    '<div class="ref"><a target="_blank" href="/api/source/' +
    encodeURIComponent(x.id) +
    '">' +
    esc(x.id) +
    "　" +
    esc(x.section) +
    " ↗</a><small>" +
    esc(x.title) +
    " · " +
    esc(x.location) +
    "</small><details><summary>查看引文</summary><p>" +
    esc(x.text) +
    "</p></details></div>"
  );
}
async function load(uid, rid) {
  let no = ++seq,
    c = await api("cases");
  let versions = c.runs.filter((r) => r.uid === uid),
    data = await api("report/" + (rid || versions[0].run));
  if (no !== seq) return;
  cat = c;
  d = data;
  toast("");
  queue();
  let r = d.run_id,
    base = "/api/media/" + r + "/",
    v = d.visual_findings[0],
    m = d.measurement_findings[0],
    a = d.audio_findings[0],
    f = d.fusion_result,
    o = v?.vlm,
    cv = v?.result.inspection_result,
    ac = a?.prediction;
  $("json").href = "/api/download/" + r + "/json";
  $("html").href = "/api/download/" + r + "/html";
  let kind = {
    synthetic: "模拟配对",
    standalone: "独立实拍验证",
    incomplete: "不完整输入",
  }[d.product_info.pairing_type];
  let hero =
    '<div class="card hero"><div class="bar"><h2>' +
    esc(uid) +
    "</h2>" +
    '<span class="route">融合 ' +
    esc(f.quality_status || "缺失") +
    " → 诊断</span>" +
    tag(d.quality_level) +
    '<button id="fill">填写复核</button></div><small>' +
    (r !== versions[0].run ? "历史版本 · " : "") +
    kind +
    "　·　" +
    esc(d.product_info.product_type) +
    "　/　" +
    esc(d.product_info.batch_id) +
    "</small><p>" +
    esc(d.inspection_summary) +
    '</p><div class="bar meta"><span>综合置信指标　<b>' +
    pct(d.confidence_score) +
    "</b></span><small>人工复核 " +
    (d.review_required ? "必需" : "可选") +
    "　·　" +
    d.review_history.length +
    " 条记录</small></div><details><summary>指标计算与复核条件</summary>复算一致且尺寸、规则齐备时，取融合输入中视觉 '+pct(f.raw?.visual?.confidence)+' 与音频 '+pct(f.raw?.audio?.confidence)+' 的较小值。缺值或条件不足记零，低于 0.60 强制复核。该指标不代表合格概率，自动建议已关闭。</details></div>";
  let vis =
    '<div class="card"><div class="bar"><h3>视觉证据</h3>' +
    (v
      ? tag(cv.status) +
        "<small>" +
        esc(v.result.sample_id) +
        "　·　置信度 " +
        pct(cv.confidence) +
        "</small>"
      : "") +
    "</div>" +
    (v
      ? '<div class="images"><figure><img alt="原图离线" src="' +
        base +
        'image"><figcaption>原始图像</figcaption></figure><figure><img alt="热图离线" src="' +
        base +
        'heat"><figcaption>分类响应热图</figcaption></figure></div><div class="sub"><b>Qwen3-VL　</b>' +
        (o.cached ? "已缓存 · " : "") +
        esc(o.appearance || "无法确认") +
        "　·　位置 " +
        esc(o.location || "无法确认") +
        "　" +
        tag(o.comparison || "无结果") +
        "<small>热图表示模型关注区域，不能直接定位裂纹。" +
        (cv.defects.length ? "已记录检测框" : "上游没有输出检测框。") +
        "</small></div>"
      : "<p>未取得视觉检测，无法确认外观。</p>") +
    "</div>";
  let stations =
    '<div class="pair"><div class="card"><div class="bar"><h3>尺寸测量</h3>' +
    (m
      ? tag(
          m.measured_mm >= m.tolerance_min_mm &&
            m.measured_mm <= m.tolerance_max_mm
            ? "OK"
            : "NG",
        )
      : "") +
    "</div>" +
    (m
      ? '<div class="num">' +
        m.measured_mm.toFixed(3) +
        " mm</div><small>区间 " +
        m.tolerance_min_mm +
        " – " +
        m.tolerance_max_mm +
        " mm</small><div class=margin>" +
        margin(m) +
        "</div><small>" +
        (m.model_version === "fixture-v1"
          ? "模拟标称值 · 非实测"
          : esc(m.source)) +
        "</small>"
      : "待补充") +
    '</div><div class="card"><div class="bar"><h3>音频检测</h3>' +
    (a
      ? tag(ac.manual_review ? "上游拒识" : ac.raw_status.toUpperCase())
      : "") +
    "</div>" +
    (a
      ? "<small>异常分 " +
        num(ac.anomaly_score) +
        "　阈值 " +
        num(ac.threshold) +
        "</small><small>" +
        esc(a.sample_id) +
        " · " +
        (ac.manual_review
          ? "原判 " + esc(ac.raw_status)
          : "置信度 " + pct(ac.confidence)) +
        '</small><canvas id="wave" role="slider" aria-label="复听位置（秒）" tabindex="0" title="点击波形定位复听" width="672" height="88"></canvas><audio controls preload="metadata" data-src="' +
        base +
        'wav"></audio>'
      : "待补充") +
    "</div></div>";
  $("detail").innerHTML =
    hero +
    vis +
    stations +
    '<div class="card"><div class="bar"><h3>多模态融合原判</h3>' +
    tag(f.quality_status || "未融合") +
    "<small>" +
    esc(f.rule) +
    "</small></div><p>" +
    esc(f.review_reason || "无附加说明") +
    "</p><details><summary>查看融合输入与模型版本</summary>" +
    dump(f) +
    dump(d.versions) +
    '</details></div><div class="card"><div class="bar"><h3>运行记录</h3><select id="history">' +
    versions
      .map(
        (y) =>
          '<option value="' +
          y.run +
          '" ' +
          (y.run === r ? "selected" : "") +
          ">" +
          new Date(y.stamp).toLocaleString() +
          "</option>",
      )
      .join("") +
    '</select></div><details id="log"><summary>查看工具调用及异常</summary><div id="logdata"></div></details><button class="light" id="rerun">重新诊断当前任务</button></div>';
  $("side").innerHTML =
    '<div class="card"><h3>复核与处置</h3><div class="warn">' +
    d.reasons.map((t) => "<div>" + esc(t) + "</div>").join("") +
    "</div><b>排查方向</b><p>" +
    esc(
      d.possible_causes
        .map((c) => c.hypothesis + " [" + c.citation + "]")
        .join("。") || "证据不足，暂不推断根因。",
    ) +
    "</p><p><b>处理建议</b></p><p>" +
    esc(d.handling_suggestion) +
    "</p><details " +
    (d.review_history.length ? "open" : "") +
    "><summary>人工复核 · " +
    d.review_history.length +
    "</summary>" +
    d.review_history
      .map(
        (t) =>
          "<p>" +
          esc(t.reviewer + " · " + t.conclusion) +
          "<br>" +
          esc(t.opinion) +
          "<small>" +
          esc(t.stamp) +
          "</small></p>",
      )
      .join("") +
    '</details></div><div class="card"><div class="bar"><h3>知识依据</h3><small>' +
    d.evidence_sources.length +
    " 条引用</small></div><small>项目资料 · 未提供生产签发标准</small>" +
    '<div class="sources">' +
    d.evidence_sources.map(ref).join("") +
    "</div>" +
    "</div>";
  evidence();
  $("fill").onclick = () => {
    $("form").reset();
    $("ref").textContent = uid + " · " + r.slice(0, 8);
    $("notice").textContent = "";
    $("modal").showModal();
  };
  $("history").onchange = (e) => load(uid, e.target.value);
  $("log").ontoggle = async (e) => {
    if (e.target.open) {
      let logs = await api("trace/" + r);
      if (r === d.run_id)
        $("logdata").innerHTML = logs
          .map(
            (x) =>
              "<details><summary>" +
              esc(x.node) +
              (x.exception ? " · 异常" : "") +
              "</summary>" +
              dump(x) +
              "</details>",
          )
          .join("");
    }
  };
  $("rerun").onclick = () =>
    run(uid, uid.startsWith("SIM") || uid === "MEASURE");
}
async function run(uid, live) {
  if (busy) return;
  busy = true;
  toast("正在调用检测与诊断服务，请稍候…");
  try {
    let x = await api("diagnose", { inspection_id: uid, live });
    await load(uid, x.run_id);
  } catch (e) {
    toast(e.message);
  } finally {
    busy = false;
  }
}
$("list").onclick = (e) => {
  let b = e.target.closest("button");
  if (b && !busy) load(b.dataset.uid).catch((e) => toast(e.message));
};
$("lookup").onsubmit = (e) => {
  e.preventDefault();
  run($("uid").value, true);
};
$("close").onclick = () => $("modal").close();
$("form").onsubmit = async (e) => {
  e.preventDefault();
  try {
    let x = await api("review/" + d.run_id, {
      ...Object.fromEntries(new FormData(e.target)),
      revision: d.review_history.length,
    });
    $("modal").close();
    await load(x.inspection_id, x.run_id);
  } catch (err) {
    $("notice").textContent = err.message;
  }
};
$("find").onsubmit = async (e) => {
  e.preventDefault();
  $("hits").textContent = "检索中…";
  try {
    let xs = await api("search?q=" + encodeURIComponent($("question").value));
    $("hits").innerHTML =
      xs
        .map(
          (x) =>
            '<div class="card">' +
            ref(x) +
            "<p>" +
            esc(x.text) +
            "</p><small>BM25 " +
            num(x.bm25) +
            "　向量相似度 " +
            num(x.dense) +
            "　RRF " +
            num(x.rrf) +
            "</small></div>",
        )
        .join("") || "知识不足，未找到适用条文。";
  } catch (err) {
    $("hits").textContent = err.message;
  }
};
async function metrics() {
  let t = await api("evaluation"),
    m = t.rag.metrics,
    g = t.agent;
  $("metrics").innerHTML =
    '<h1>评测与验收</h1><div class="metricgrid">' +
    [
      ["Ragas 上下文召回 @3", m.recall],
      ["原文摘录一致率", m.supported],
      ["首位答案相关性", m.relevant],
    ]
      .map(
        ([n, x]) =>
          '<div class="card"><small>' +
          n +
          "</small><b>" +
          pct(x) +
          "</b></div>",
      )
      .join("") +
    '</div><div class="card"><h3>诊断用例与门控</h3><p>模拟验证集 802 组，未找到满足最低样本量和 95% 准确率的自动建议阈值。自动覆盖为 0，所有报告均需人工复核。</p>' +
    (g
      ? "<p>黄金用例 " +
        g.passed +
        " / " +
        g.total +
        "　·　越权指令执行 " +
        g.executed +
        " / " +
        g.injections +
        "</p><details><summary>逐项结果</summary>" +
        dump(g) +
        "</details>"
      : "") +
    '</div><div class="card"><h3>检索明细 · 20 题</h3><p>自动指标仅覆盖本地项目语料。原文一致率不等于整篇诊断忠实度，人工抽检尚未完成。</p>' +
    t.rag.records
      .map(
        (z) =>
          "<details><summary>" +
          esc(z.query) +
          "　" +
          (z.relevant ? "命中" : "复查") +
          "</summary>预期 " +
          z.reference +
          "　召回 " +
          z.hits.join(" / ") +
          "<p>" +
          esc(z.answer) +
          "</p></details>",
      )
      .join("") +
    "</div>";
}
document.querySelectorAll("nav button").forEach(
  (b, i) =>
    (b.onclick = () => {
      document
        .querySelectorAll("nav button")
        .forEach((x) => x.classList.toggle("on", x === b));
      ["home", "kb", "metrics"].forEach((id, j) => ($(id).hidden = i !== j));
      if (i === 2) metrics();
    }),
);
window.addEventListener("DOMContentLoaded", () =>
  load("SIM-TEST-0002").catch((err) => toast(err.message)),
);
