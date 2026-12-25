let filter = "all",
  visible = [];
function queue() {
  if (!cat) return;
  const labels = Object.fromEntries(
    Object.entries(cat.cases).map(([n, k]) => [k, n]),
  );
  const byID = new Map(
    cat.runs
      .slice()
      .reverse()
      .map((r) => [r.uid, r]),
  );
  const rows = [...new Set([...Object.values(cat.cases), ...byID.keys()])]
    .map((id) => byID.get(id))
    .filter(Boolean);
  const modes = {
    all: ["全部任务", () => true],
    pending: ["未填写", (r) => !r.revisions],
    done: ["已回填", (r) => r.revisions],
    conflict: ["模态冲突", (r) => r.conflict],
    low: ["指标低于 0.60", (r) => r.score < 0.6],
    ng: ["诊断 NG", (r) => r.level === "NG"],
  };
  $("filters").innerHTML = Object.entries(modes)
    .map(
      ([k, [title, test]]) =>
        `<button data-filter="${k}" aria-pressed="${filter === k}">${title} <b>${rows.filter(test).length}</b></button>`,
    )
    .join("");
  const q = $("search").value.trim().toUpperCase();
  visible = rows.filter(
    (r) =>
      modes[filter][1](r) &&
      (r.uid + " " + (labels[r.uid] || "自选事件")).toUpperCase().includes(q),
  );
  $("outside").hidden = visible.some((r) => r.uid === d.inspection_id);
  $("outside").textContent =
    "当前详情 " +
    d.inspection_id +
    " 不在筛选结果内。" +
    (visible.length ? "请从列表选择任务。" : "请修改筛选条件。");
  $("total").textContent = visible.length + " / " + rows.length;
  $("list").innerHTML =
    visible
      .map(
        (r) =>
          `<button class="case ${r.uid === d.inspection_id ? "on" : ""}" data-uid="${esc(r.uid)}"><span class="bar"><b>${esc(labels[r.uid] || "自选事件")}</b>${tag(r.level)}</span><small>${esc(r.uid)}${r.revisions ? " · 已填" : ""}</small></button>`,
      )
      .join("") || "<p>暂无匹配任务</p>";
  $("next").disabled = !visible.some(
    (r) => !r.revisions && r.uid !== d.inspection_id,
  );
}
$("filters").onclick = (e) => {
  let b = e.target.closest("button");
  if (b) {
    filter = b.dataset.filter;
    queue();
    if (!busy && visible.length && !$("outside").hidden)
      load(visible[0].uid).catch((err) => toast(err.message));
  }
};
$("search").oninput = queue;
$("next").onclick = () => {
  if (busy) return;
  let i = visible.findIndex((r) => r.uid === d.inspection_id);
  let r = visible
    .slice(i + 1)
    .concat(visible.slice(0, i))
    .find((r) => !r.revisions);
  if (r) load(r.uid).catch((e) => toast(e.message));
};
$("dismiss").onclick = () => $("compare").close();
$("zoom").oninput = (e) => ($("large").style.width = e.target.value + "%");
let audioURL;
function evidence() {
  if (audioURL) URL.revokeObjectURL(audioURL);
  const figures = document.querySelectorAll(".images figure");
  figures.forEach((el) => {
    el.tabIndex = 0;
    el.role = "button";
    el.title = "放大对照原图与热图";
    el.onclick = () => {
      $("large").replaceChildren(
        ...Array.from(figures, (f) => f.cloneNode(true)),
      );
      $("large")
        .querySelectorAll("figure")
        .forEach((f) => {
          f.removeAttribute("role");
          f.removeAttribute("tabindex");
        });
      $("zoom").value = 100;
      $("large").style.width = "100%";
      $("compare").showModal();
    };
    el.onkeydown = (e) => {
      if (["Enter", " "].includes(e.key)) {
        e.preventDefault();
        el.click();
      }
    };
  });
  const player = document.querySelector("audio");
  if (player)
    wave(player).catch(() => {
      if (player.isConnected) $("wave").replaceWith("波形不可用，请核对音源");
    });
}
async function wave(player) {
  const canvas = $("wave"),
    ctx = canvas.getContext("2d");
  const response = await fetch(player.dataset.src);
  if (!response.ok) throw Error();
  const blob = await response.blob();
  if (!player.isConnected) return;
  player.src = audioURL = URL.createObjectURL(blob);
  const buffer = await new OfflineAudioContext(1, 1, 16000).decodeAudioData(
    await blob.arrayBuffer(),
  );
  const data = buffer.getChannelData(0);
  const bars = Array.from({ length: 112 }, (_, i) => {
    let peak = 0;
    for (
      let j = Math.floor((i * data.length) / 112);
      j < ((i + 1) * data.length) / 112;
      j++
    )
      peak = Math.max(peak, Math.abs(data[j]));
    return peak;
  });
  const max = Math.max(0.00001, ...bars);
  function paint() {
    ctx.clearRect(0, 0, 672, 88);
    bars.forEach((p, i) => {
      const h = 2 + (p / max) * 80;
      ctx.fillStyle =
        i / 112 < player.currentTime / buffer.duration ? "#07445e" : "#18a995";
      ctx.fillRect(i * 6, 44 - h / 2, 4, h);
    });
    canvas.setAttribute("aria-valuenow", Math.floor(player.currentTime));
  }
  canvas.setAttribute("aria-valuemax", Math.ceil(buffer.duration));
  canvas.onclick = (e) =>
    (player.currentTime = (buffer.duration * e.offsetX) / canvas.clientWidth);
  canvas.onkeydown = (e) => {
    if (["ArrowRight", "ArrowLeft"].includes(e.key)) {
      e.preventDefault();
      player.currentTime = Math.max(
        0,
        Math.min(
          buffer.duration,
          player.currentTime + (e.key === "ArrowRight" ? 1 : -1),
        ),
      );
    }
  };
  player.ontimeupdate = paint;
  paint();
  canvas.dataset.ready = "true";
}
function margin(m) {
  const distance = Math.min(
    m.measured_mm - m.tolerance_min_mm,
    m.tolerance_max_mm - m.measured_mm,
  );
  return (
    (distance < 0 ? "超出公差 " : "距最近公差边界 ") +
    Math.abs(distance).toFixed(3) +
    " mm"
  );
}
