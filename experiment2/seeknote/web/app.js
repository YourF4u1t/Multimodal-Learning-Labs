"use strict";
const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)];
const main = $("#main"),
  pop = $("#pop"),
  read = $("#read");
const esc = (t) =>
  String(t ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const paths = {
  home: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  paper:
    "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8ZM14 2v6h6M8 12h8M8 16h6",
  image:
    "M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2ZM3 17l5-5 4 4 4-5 5 6M15 8a1.3 1.3 0 1 1-2.6 0 1.3 1.3 0 1 1 2.6 0",
  ask: "M10 3Q9 12 2 12q7 0 8 9 1-9 8-9-7 0-8-9ZM19 2v6m-3-3h6m-3 11v6m-3-3h6",
  graph:
    "M15 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M8 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0M22 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0M8 18h8M6 15l5-7m2 0 5 7",
  star: "M12 2 15 8.5 22 9.5 17 14.5 18.2 21.5 12 18.1 5.8 21.5 7 14.5 2 9.5 9 8.5Z",
  archive: "M3 4h18v4H3zM5 8v12h14V8m-9 4h4",
  history: "M3 12a9 9 0 1 0 2-6L3 9M3 4v5h5m4-2v5l3 2",
  settings:
    "M4 6h6m4 0h6M4 12h10m4 0h2M4 18h2m4 0h10M14 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M10 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  moon: "M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
  plus: "M12 4v16M4 12h16",
  next: "m9 5 7 7-7 7",
  back: "m15 5-7 7 7 7",
  close: "m6 6 12 12M6 18 18 6",
  up: "M12 20V4m-7 7 7-7 7 7",
  arrow: "M4 12h16m-7-7 7 7-7 7",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  open: "M13 4h7v7m0-7L9 15M9 5H4v15h15v-5",
  copy: "M9 9h12v12H9zM4 15H3V3h12v2",
  tag: "M3 3h9l10 10-9 9L3 12zM8 8h.1",
  menu: "M3 6h18M3 12h18M3 18h18",
  minus: "M5 12h14",
  reset: "M4 10a8 8 0 1 1 1 6M4 4v6h6",
  folder: "M3 5h7l2 2h9v13H3z",
  check: "M4 12l5 5L20 6",
  upload: "M4 15v5h16v-5M12 16V3M6 9l6-6 6 6",
};
const icon = (k) =>
  `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
const btn = (a, k, t = "", cls = "", title = "") =>
  `<button type="button" class="${cls || (!t ? "icon" : "")}" data-a="${esc(a)}" ${title ? `title="${esc(title)}" aria-label="${esc(title)}"` : ""}>${k ? icon(k) : ""}${t}</button>`;
const names = {
  home: "工作台",
  ask: "智能问答",
  graph: "知识图谱",
  paper: "论文库",
  image: "图片库",
  star: "我的收藏",
  archive: "智能整理",
  history: "历史记录",
  settings: "系统设置",
};
const colors = [
  "#25735f",
  "#81b4a0",
  "#e8b96a",
  "#89a5cd",
  "#b092c2",
  "#d98572",
  "#a6ae6a",
];
const cn = {
  CV: "计算机视觉",
  NLP: "自然语言处理",
  RL: "强化学习",
  Multimodal: "多模态学习",
  "Generative AI": "生成模型",
  Robotics: "具身智能",
};
const count = (n) => n.toLocaleString("en-US");
const opt = (v, t, active) =>
  `<option value="${esc(v)}" ${String(v) === String(active) ? "selected" : ""}>${esc(t)}</option>`;
let items = [],
  prefs = {},
  page = "home",
  papers = [],
  images = [],
  chosen = new Set(),
  filters = {},
  timer,
  rev = 0,
  active = 0;
let graphData,
  graphId = 0,
  graphType = "all",
  graphTopic = "",
  zoom = 1,
  pan = [0, 0],
  graphText = "",
  positions = {},
  asking = false,
  controller,
  loading = false;
let results = [],
  turn = -1,
  mode = "paper",
  historyMode = "search",
  readerState = {},
  topics = [],
  lastPlan;
const file = (id) => items.find((r) => r.id === +id);
const color = (t) => colors[Math.max(0, topics.indexOf(t)) % colors.length];
const dot = (t) => `<i class="key" style="background:${color(t)}"></i>`;
const star = (r) =>
  btn(
    "star:" + r.id,
    "star",
    "",
    "icon star " + (r.favorite ? "is" : ""),
    r.favorite ? "取消收藏" : "收藏",
  );
const empty = (t, d = "") =>
  `<div class="empty"><h2>${esc(t)}</h2>${esc(d)}</div>`;
const examples = {
  paper: [
    "Transformer 的核心架构是什么？",
    "深层网络中的残差连接",
    "强化学习玩游戏",
  ],
  image: ["草地上的斑马", "雪地里滑雪的人", "一辆红色巴士"],
  ask: [
    "CLIP 和 BLIP 的训练目标有什么区别？",
    "Transformer 的核心架构是什么？",
    "ViT 如何将图片切分为补丁？",
  ],
};
function notify(t) {
  clearTimeout(timer);
  const n = $("#toast");
  n.hidden = false;
  n.textContent = t;
  timer = setTimeout(() => (n.hidden = true), 4200);
}
async function api(url, body) {
  const r = await fetch(
    url,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "X-SeekNote": "1",
            "Content-Type":
              body instanceof File
                ? "application/octet-stream"
                : "application/json",
          },
          body: body instanceof File ? body : JSON.stringify(body),
        },
  );
  const d = await r.json();
  if (!r.ok) throw Error(d.error || "操作未完成");
  return d;
}
function save(d) {
  Object.assign(prefs, d);
  return api("/preferences", d);
}
function modal(title, body, d = pop) {
  d.innerHTML = `<div class="between modal-head"><h2 class="ellipsis">${esc(title)}</h2>${btn("close", "close", "", "", "关闭")}</div>${body}`;
  if (!d.open) d.showModal();
}
async function reload() {
  items = await api("/catalog");
  papers = items.filter((r) => r.kind === "paper");
  images = items.filter((r) => r.kind === "image");
  topics = [...new Set(papers.map((r) => r.topic || "未分类"))].sort(
    (a, b) =>
      papers.filter((r) => (r.topic || "未分类") === b).length -
      papers.filter((r) => (r.topic || "未分类") === a).length,
  );
  graphData = null;
  chromeUI();
}
function chromeUI() {
  document.documentElement.classList.toggle("dark", prefs.theme === "dark");
  document.title = names[page] + " · 知寻 SeekNote";
  const n = {
    paper: papers.length,
    image: images.length,
    star: items.filter((r) => r.favorite).length,
  };
  $("#nav").innerHTML =
    `<button class="brand" data-a="go:home"><img src="/favicon.svg" alt="">知寻 <em>SeekNote</em></button><nav>${Object.keys(
      names,
    )
      .slice(0, -1)
      .map(
        (k) =>
          (k === "paper"
            ? "<label>我的资料</label>"
            : k === "archive"
              ? "<label>管理</label>"
              : "") +
          btn(
            "go:" + k,
            k,
            names[k] + (k in n ? " <small>" + n[k] + "</small>" : ""),
            page === k ? "on" : "",
          ),
      )
      .join(
        "",
      )}</nav><div class="navfoot">${btn("go:settings", "settings", "系统设置", page === "settings" ? "on" : "")}<section><div class="row"><i class="dot"></i>${prefs.offline ? "本地离线模式" : "本地资料库"}</div><small>${prefs.local ? "Qwen3 4B 已就绪" : "本地检索已就绪"}</small></section></div>`;
  $("#head").innerHTML =
    `<div class="row">${btn("menu", "menu", "", "mobile icon", "打开菜单")}<h2>${names[page]}</h2></div><div class="row">${btn("theme", prefs.theme === "dark" ? "sun" : "moon", "", "icon", "切换明暗外观")}${btn("import", "plus", "导入资料", "primary")}</div>`;
}
function landscape() {
  let art = '<circle cx="831" cy="63" r="37" fill="#e6b772" opacity=".79"/>';
  for (let i = 0; i < 4; i++) {
    let top = [];
    for (let x = 240; x <= 1004; x += 4) {
      const y =
        218 +
        Math.max(0, 390 - x) * 0.32 -
        (x - 240) * 0.18 +
        28 * i -
        62 * Math.exp(-(((x - 669 - i * 110) / 103) ** 2)) +
        14 * Math.sin(x * 0.016 + i * 1.8) +
        5 * Math.cos(x * 0.047 + i * 2) +
        2 * Math.cos(x * 0.118 + i * 3);
      top.push([x, y]);
    }
    const path = top.map(([x, y]) => x + "," + y.toFixed(2)).join(" ");
    art += `<polygon points="240,250 ${path} 1004,250" fill="${["#bfd9cb", "#9fc7b5", "#79ad99", "#498c79"][i]}"/>`;
    for (let j = 1; j < 26; j++) {
      art += `<polyline fill="none" stroke="#f7fff7" stroke-width=".64" opacity=".46" points="${top.map(([x, y]) => x + "," + (y + j * 5 + Math.sin(j * 0.19 + x * 0.023) * j * 0.94).toFixed(1)).join(" ")}"/>`;
    }
  }
  return `<svg class="land" viewBox="0 0 1000 238" preserveAspectRatio="none" aria-hidden="true">${art}<path d="M701 51q7-1 10 4 3-7 11-8m-59 19q5-1 9 3 2-5 8-6m62-33q4 0 7 3 2-4 7-5" fill="none" stroke="#548875" stroke-width="1.5"/></svg>`;
}
function searchBox(k, q = "", home = false) {
  return `<form class="searchbox" id="search">${home ? `<select id="kind" aria-label="检索范围">${["paper", "image", "ask"].map((i) => opt(i, names[i], k)).join("")}</select>` : icon("search")}<input id="q" value="${esc(q)}" autocomplete="off" maxlength="500" placeholder="${k === "image" ? "描述想找的图片…" : k === "ask" ? "向论文提问…" : "搜索论文标题、关键词或自然语言问题…"}" aria-label="查询内容"><button class="primary">${icon(home ? "arrow" : "search")}<span class="desktop">${k === "ask" ? "提问" : "搜索"}</span></button></form>`;
}
function home() {
  let start = 0,
    legend = "",
    rings = [];
  for (const topic of topics) {
    const n = papers.filter((r) => (r.topic || "未分类") === topic).length;
    let end = start + (n / papers.length) * 100;
    rings.push(
      `${color(topic)} ${start}% ${end - 0.22}%,var(--paper) ${end - 0.22}% ${end}%`,
    );
    legend += btn(
      "topic:" + topics.indexOf(topic),
      "",
      dot(topic) + esc(cn[topic] || topic) + "<b>" + n + "</b>",
    );
    start = end;
  }
  main.innerHTML = `<div class="stack"><section class="hero">${landscape()}<h1>今天，想探索什么？</h1><p>从 ${papers.length} 篇论文和 ${images.length} 张图片中寻找答案</p>${searchBox(mode, "", true)}<div class="group" id="quick">${examples[mode].map((q, i) => btn("quick:" + i, "", esc(q))).join("")}</div></section>
<div class="summary">${[
    ["paper", "论文总数", papers.length, ""],
    ["image", "图片总数", images.length, "blue"],
    ["graph", "研究方向", topics.length, "plum"],
    ["star", "我的收藏", items.filter((r) => r.favorite).length, "gold"],
  ]
    .map(([k, t, n, c]) =>
      btn(
        "go:" + k,
        "",
        `<div class="badge ${c}">${icon(k)}</div><div><small>${t}</small><strong>${count(n)}</strong></div>`,
      ),
    )
    .join("")}</div>
<div class="dash"><section class="panel"><div class="between"><h2>最近添加的论文</h2>${btn("go:paper", "", "全部论文" + icon("next"), "action")}</div>
${
  papers
    .slice(-5)
    .reverse()
    .map(
      (r) =>
        `<div class="recent"><div class="badge">${icon("paper")}</div><div class="grow"><button class="titlelink" data-a="open:${r.id}">${esc(r.title)}</button><small>${esc(cn[r.topic] || r.topic || "未分类")}　·　${r.pages} 页</small></div>${star(r)}</div>`,
    )
    .join("") || empty("还没有论文", "拖入 PDF 以建立索引")
}</section>
<section class="panel"><div class="between"><h2>研究方向分布</h2>${btn("go:graph", "graph", "知识图谱", "action")}</div>${topics.length ? `<div class="donut" style="background:conic-gradient(${rings.join(",")})"><div><b>${papers.length}</b><small>篇论文</small></div></div><div class="legend">${legend}</div>` : empty("暂无主题")}</section></div>
<section class="panel"><div class="between"><h2>最近添加的图片</h2>${btn("go:image", "", "全部图片" + icon("next"), "action")}</div><div class="strip">${images
    .slice(-6)
    .reverse()
    .map((r) =>
      btn(
        "open:" + r.id,
        "",
        `<img src="/preview/${r.id}" alt="${esc(r.title)}">`,
      ),
    )
    .join("")}</div></section></div>`;
}
function mark(text, query) {
  let tokens = query.match(/[a-zA-Z0-9-]{2,}|[\u4e00-\u9fa5]{2,}/g) || [];
  let pattern = tokens.length
    ? new RegExp("(" + tokens.slice(0, 10).join("|") + ")", "gi")
    : null;
  return pattern
    ? text
        .split(pattern)
        .map((v, i) => (i % 2 ? "<mark>" + esc(v) + "</mark>" : esc(v)))
        .join("")
    : esc(text);
}
function renderReader(r, n = 1, modal = false) {
  if (!r) return "";
  n = Math.min(r.pages, Math.max(1, n || 1));
  const key = modal ? "big" : "side";
  const m = readerState[key] || {};
  const term =
    m.id === r.id
      ? m.term
      : (filters.q || "").match(/[a-zA-Z0-9-]{2,}/)?.[0] || "";
  readerState[key] = { id: r.id, page: n, term, zoom: m.zoom || 100 };
  return `<section data-reader="${key}" class="panel reader"><div class="between"><div class="row">${btn("prev", "back", "", "", "上一页")}<input aria-label="页码" type="number" min="1" max="${r.pages}" value="${n}" data-page> <small>/ ${r.pages}</small>${btn("next", "next", "", "", "下一页")}</div><div class="group">${btn("minus", "minus", "", "", "缩小")}${btn("plus", "plus", "", "", "放大")}${!modal ? btn("open:" + r.id + ":" + n, "open", "", "", "大图阅读") : ""}</div></div>
<div class="preview"><img alt="第 ${n} 页" style="width:${readerState[key].zoom}%" src="/preview/${r.id}?page=${n}&mark=${encodeURIComponent(term)}"></div>
<div class="between wrap"><input class="grow" placeholder="页内高亮…" aria-label="页内高亮" data-mark maxlength="80" value="${esc(term)}">${btn("copy:" + r.id, "copy", "", "", "复制路径")}<a href="/file/${r.id}#page=${n}" target="_blank" rel="noopener">原文 ${icon("open")}</a>${btn("askfile:" + r.id, "ask", "提问", "action")}</div></section>`;
}
function openFile(id, n) {
  const r = file(id);
  if (!r) return notify("文件已失效，请刷新资料库");
  modal(
    r.title,
    r.kind === "paper"
      ? renderReader(r, n, true)
      : `<img class="photo" src="/file/${id}" alt="${esc(r.title)}"><div class="between">${btn("copy:" + id, "copy", "复制路径")}<a href="/file/${id}" target="_blank" rel="noopener">打开原图 ${icon("open")}</a></div>`,
    read,
  );
}
function check(r) {
  return `<input type="checkbox" aria-label="选择 ${esc(r.title)}" data-id="${r.id}" ${chosen.has(r.id) ? "checked" : ""}>`;
}
function card(r) {
  const n = r.page || 1;
  return `<article class="card panel ${active === r.id ? "chosen" : ""}"><div class="row">${check(r)}<div class="grow"><button data-a="pick:${r.id}" class="titlelink">${mark(r.title, filters.q)}</button><div class="wrap"><span class="chip">${dot(r.topic || "未分类")}${esc(r.topic || "未分类")}</span><small>${r.page ? "第 " + n + " 页 · " : ""}共 ${r.pages} 页</small>${r.tags.map((t) => `<small>#${esc(t)}</small>`).join("")}</div></div>${star(r)}</div>
${r.snippet ? `<p class="excerpt">${mark(r.snippet.slice(0, 240), filters.q)}…</p>` : ""}
<div class="between"><small class="ellipsis">${esc(r.path.split("/").pop())}</small><div class="group">${btn("tags:" + r.id, "tag", "", "", "编辑标签")}${btn("pick:" + r.id, "paper", "阅读", "action")}${btn("askfile:" + r.id, "ask", "提问", "action")}</div></div></article>`;
}
function tile(r) {
  return `<article class="tile ${chosen.has(r.id) ? "chosen" : ""}"><button data-a="open:${r.id}" class="tilepic"><img loading="lazy" src="/preview/${r.id}" alt="${esc(r.title)}"></button><div class="group">${check(r)}<div class="grow"><b class="ellipsis">${esc(r.title)}</b>${r.score != null ? "<small>相似度 " + r.score.toFixed(3) + "</small>" : ""}${r.tags.length ? '<small class="ellipsis">' + esc(r.tags.join(" · ")) + "</small>" : ""}</div>${btn("tags:" + r.id, "tag", "", "", "编辑标签")}${star(r)}</div></article>`;
}
function toolbar() {
  let tags = [...new Set(items.flatMap((i) => i.tags))];
  let k = page === "star" ? filters.kind : page;
  return `<div class="toolbar"><label class="row"><input id="all" type="checkbox" ${results.length && results.every((r) => chosen.has(r.id)) ? "checked" : ""}>全选</label><small>${chosen.size ? "已选 " + chosen.size : "共 " + results.length} 项</small><div class="grow"></div>
${
  chosen.size
    ? `${k === "paper" ? btn("compare", "ask", "一起问") + btn("plan", "folder", "智能整理") : ""}${btn("tags", "tag", "加标签")}${btn("batchstar", "star", page === "star" ? "取消收藏" : "收藏")}${btn("reindex", "reset", "重建索引")}${btn("clear", "close", "", "", "取消选择")}`
    : `
${page === "star" ? `<select id="filterKind">${["paper", "image"].map((i) => opt(i, names[i], k)).join("")}</select>` : ""}
${k === "paper" ? `<select id="filterTopic" aria-label="方向">${opt("", "所有方向", filters.topic) + topics.map((t) => opt(t, cn[t] || t, filters.topic)).join("")}</select>` : ""}
${tags.length ? `<select id="filterTag" aria-label="标签">${opt("", "全部标签", filters.tag) + tags.map((t) => opt(t, t, filters.tag)).join("")}</select>` : ""}
${filters.q ? `<select id="limit" aria-label="返回数量">${[3, 8, 16, 32, 100].map((n) => opt(n, "前 " + n + " 项", filters.limit)).join("")}</select>${btn("clearq", "close", "清空")}` : btn("order", filters.reverse ? "up" : "history", filters.reverse ? "最早添加" : "最近添加")}`
}</div>`;
}
function drawList() {
  const k = page === "star" ? filters.kind : page;
  if (!results.some((r) => r.id === active)) active = results[0]?.id;
  let r = results.find((r) => r.id === active);
  main.innerHTML = `<div class="stack">${searchBox(k, filters.q)}<div class="wrap">${examples[k].map((v, i) => btn("quick:" + i, "", v, "chip")).join("")}</div>${toolbar()}
${!results.length ? empty(page === "star" ? "暂无收藏" : "没有符合条件的资料", "可更换筛选条件或导入新资料") : k === "paper" ? `<div class="papers"><section>${results.map(card).join("")}</section>${renderReader(r, r.page)}</div>` : `<div class="tiles">${results.map(tile).join("")}</div>`}</div>`;
}
async function list() {
  const n = ++rev,
    k = page === "star" ? filters.kind : page,
    q = filters.q;
  let data = items.filter(
    (r) =>
      r.kind === k &&
      (page !== "star" || r.favorite) &&
      (!filters.topic || (r.topic || "未分类") === filters.topic) &&
      (!filters.tag || r.tags.includes(filters.tag)),
  );
  if (q) {
    main.innerHTML = empty("正在检索…");
    const hits = await api(
      `/search?kind=${k}&q=${encodeURIComponent(q)}&k=200`,
    );
    if (n !== rev) return;
    const byID = new Map(data.map((r) => [r.id, r]));
    data = hits
      .filter((r) => byID.has(r.id))
      .map((r) => ({ ...byID.get(r.id), ...r }))
      .slice(0, filters.limit);
  } else if (!filters.reverse) data.reverse();
  results = data;
  drawList();
}

function graphView() {
  main.innerHTML = `<div class="stack"><div class="toolbar"><input type="search" id="graphText" class="grow" placeholder="查找论文、作者或关键词" value="${esc(graphText)}"><select id="graphTopic" aria-label="图谱研究方向">${opt("", "所有方向", graphTopic) + topics.map((t) => opt(t, cn[t] || t, graphTopic)).join("")}</select>${[
    ["all", "全部关系"],
    ["cite", "引用"],
    ["similar", "相似"],
  ]
    .map(([v, n]) => btn("edges:" + v, "", n, graphType === v ? "on" : "line"))
    .join("")}</div>
<div class="explore"><section class="stack"><div class="map panel"><svg class="network" viewBox="0 0 800 620" aria-label="论文关系网络"></svg><div class="maptools">${btn("zoom:in", "plus", "", "icon line", "放大")}${btn("zoom:out", "minus", "", "icon line", "缩小")}${btn("zoom:fit", "reset", "", "icon line", "复位")}</div></div><div id="mapKey" class="wrap"></div></section><section id="mapInfo" class="panel stack"></section></div></div>`;
  drawGraph();
  const svg = $(".network");
  let drag;
  function point(e) {
    let q = new DOMPoint(e.clientX, e.clientY).matrixTransform(
      svg.getScreenCTM().inverse(),
    );
    return [q.x, q.y];
  }
  svg.onpointerdown = (e) => {
    let [x, y] = point(e),
      id = e.target.closest(".node")?.dataset.node;
    drag = { x, y, id, moved: false };
    svg.setPointerCapture(e.pointerId);
  };
  svg.onpointermove = (e) => {
    if (!drag) return;
    let [x, y] = point(e),
      dx = x - drag.x,
      dy = y - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 3) return;
    if (drag.id) {
      positions[drag.id][0] += dx / zoom;
      positions[drag.id][1] += dy / zoom;
    } else {
      pan[0] += dx;
      pan[1] += dy;
    }
    Object.assign(drag, { x, y, moved: true });
    drawGraph();
  };
  svg.onpointerup = () => {
    if (drag?.id && !drag.moved) {
      graphId = Number(drag.id);
      drawGraph();
    }
    drag = null;
  };
  svg.onpointercancel = () => (drag = null);
  svg.onkeydown = (e) => {
    if (["Enter", " "].includes(e.key) && e.target.dataset.node) {
      graphId = +e.target.dataset.node;
      drawGraph();
    }
  };
  svg.onwheel = (e) => {
    e.preventDefault();
    zoomAt(e.deltaY < 0 ? 1.13 : 1 / 1.13, ...point(e));
  };
}
function zoomAt(f, x = 400, y = 310) {
  let z = Math.min(5, Math.max(0.45, zoom * f));
  pan = [x - ((x - pan[0]) * z) / zoom, y - ((y - pan[1]) * z) / zoom];
  zoom = z;
  drawGraph();
}
function drawGraph() {
  const svg = $(".network"),
    ns = graphData.nodes.filter((r) => !graphTopic || graphTopic === r.topic);
  let pool = new Map(ns.map((r) => [r.id, r])),
    es = graphData.edges.filter(
      (e) =>
        pool.has(e.source) &&
        pool.has(e.target) &&
        (graphType === "all" || e.kind === graphType),
    );
  let matches = ns.filter((n) =>
    [n.label, n.title, ...n.authors, ...n.keywords]
      .join(" ")
      .toLowerCase()
      .includes(graphText.trim().toLowerCase()),
  );
  let selected =
    matches.find((r) => r.id === graphId) ||
    matches
      .slice()
      .sort(
        (a, b) =>
          es.filter((e) => e.target === b.id).length -
          es.filter((e) => e.target === a.id).length,
      )[0];
  graphId = selected?.id || 0;
  let linked = es.filter((e) => e.source === graphId || e.target === graphId);
  let neighbor = new Set(linked.flatMap((e) => [e.source, e.target]));
  const groups = [...new Set(ns.map((n) => n.topic))].sort(
    (a, b) => topics.indexOf(a) - topics.indexOf(b),
  );
  const cols = Math.min(
      groups.length,
      Math.ceil(Math.sqrt(groups.length * 1.28)),
    ),
    rows = Math.ceil(groups.length / cols);
  const cw = 800 / cols,
    ch = 566 / rows;
  groups.forEach((t, i) => {
    const group = ns.filter((n) => n.topic === t);
    const x =
        ((i % cols) + 0.5) * cw +
        (Math.floor(i / cols) === rows - 1
          ? ((cols * rows - groups.length) * cw) / 2
          : 0),
      y = (Math.floor(i / cols) + 0.5) * ch + 6;
    group.forEach((n, j) => {
      let a = (j * 2 * Math.PI) / group.length - 1.4 + i * 0.43;
      const wide = group.length > 8;
      let r =
        group.length === 1 ? 0 : wide ? Math.sqrt((j + 1) / group.length) : 1;
      if (wide) a = j * 2.4;
      positions[n.id] ??= [
        x + Math.cos(a) * cw * 0.326 * r,
        y + Math.sin(a) * ch * 0.327 * r,
      ];
    });
  });
  const line = (e) => {
    const [x, y] = positions[e.source],
      [x2, y2] = positions[e.target],
      d = Math.hypot(x2 - x, y2 - y) || 1;
    let hot = linked.includes(e),
      cite = e.kind === "cite",
      c = hot ? "var(--green)" : "var(--dim)";
    return `<line x1="${x}" y1="${y}" x2="${x2 + ((x - x2) * 17) / d}" y2="${y2 + ((y - y2) * 17) / d}" stroke="${c}" opacity="${hot ? 0.87 : cite ? 0.33 : 0.29}" stroke-width="${hot ? 2 : 1.35}" ${cite ? 'marker-end="url(#arrow)"' : 'stroke-dasharray="5 4"'} />`;
  };
  const node = (n) => {
    let [x, y] = positions[n.id],
      hot = n.id === graphId,
      rad = hot
        ? 16
        : 10 + Math.min(4, es.filter((e) => e.target === n.id).length * 0.55),
      c = color(n.topic);
    return `<g class="node" data-node="${n.id}" transform="translate(${x},${y})" tabindex="0" role="button" aria-label="${esc(n.label)}" opacity="${graphText && !matches.includes(n) ? 0.27 : 1}"><title>${esc(n.title)}</title>${hot ? `<circle r="24" fill="${c}" opacity=".22"/><circle r="21" stroke="${c}" fill="none"/>` : ""}<circle r="${rad}" fill="${c}" stroke="var(--paper)" stroke-width="2"/><text y="${rad + 17}" text-anchor="middle" style="font-weight:${hot || neighbor.has(n.id) ? 650 : 450}">${esc(n.label.length > 15 ? n.label.slice(0, 14) + "…" : n.label)}</text></g>`;
  };
  svg.innerHTML = `<defs><marker id="arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M0 0 6 3 0 6Z" fill="var(--green)"/></marker></defs><g transform="translate(${pan.join(" ")}) scale(${zoom})">${es
    .slice()
    .sort((a, b) => +linked.includes(a) - Number(linked.includes(b)))
    .map(line)
    .join("")}${ns.map(node).join("")}</g>`;
  $("#mapKey").innerHTML =
    groups
      .map((t) =>
        btn("gt:" + topics.indexOf(t), "", dot(t) + esc(cn[t] || t), "chip"),
      )
      .join("") +
    `<small>${ns.length} 篇论文　→ 引用 ${es.filter((e) => e.kind === "cite").length}　┄ 相似 ${es.filter((e) => e.kind === "similar").length}</small>`;
  const info = $("#mapInfo");
  if (!selected) {
    info.innerHTML = empty("未找到匹配的论文", "换个关键词或切换研究方向");
    return;
  }
  const n = selected;
  info.innerHTML = `<div class="between"><span class="chip">${dot(n.topic)}${esc(cn[n.topic] || n.topic)}</span>${star(file(n.id))}</div><h2>${esc(n.title)}</h2>
${
  n.authors.length
    ? `<small>${n.authors
        .slice(0, 4)
        .map((v, i) => btn("author:" + i, "", esc(v), "action"))
        .join(" ")}${n.authors.length > 4 ? " 等" : ""}</small>`
    : ""
}
<div class="wrap">${n.keywords.map((t) => btn("word:" + t, "", esc(t), "chip")).join("")}</div>
<div class="wrap">${btn("open:" + n.id, "paper", "阅读", "line")}${btn("askfile:" + n.id, "ask", "提问", "primary")}</div>
<div class="stack">${[
    ["out", "引用了"],
    ["in", "被引用"],
    ["similar", "语义相似"],
  ]
    .map(([k, t]) => {
      let ls = linked.filter((e) =>
        k === "similar"
          ? e.kind === "similar"
          : e.kind === "cite" && (k === "out" ? e.source : e.target) === n.id,
      );
      return ls.length
        ? `<div><h3>${t} <small>${ls.length}</small></h3>${ls
            .map((e) => {
              let o = pool.get(e.source === n.id ? e.target : e.source);
              return `<div class="between border-top">${btn("node:" + o.id, "", dot(o.topic) + esc(o.label), "action")}${e.kind === "cite" ? btn("open:" + e.source + ":" + e.page, "", "第 " + e.page + " 页", "action") : `<small>${e.score.toFixed(3)}</small>`}</div>`;
            })
            .join("")}</div>`
        : "";
    })
    .join(
      "",
    )}</div><small>实线箭头指向参考文献中匹配到的论文，页码属于引用方。虚线表示语义近邻。可拖动节点或缩放画布。</small>`;
}
function scopeName() {
  return prefs.scope.length ? "已选 " + prefs.scope.length + " 篇" : "全部论文";
}
function engineName(e) {
  return {
    auto: prefs.local ? "本地 Qwen3 4B" : "原文摘录",
    local: "本地 Qwen3 4B",
    extract: "原文摘录",
    none: "证据不足",
    siliconflow: "硅基流动 · Qwen3.5 4B",
  }[e];
}
function citations(t) {
  return esc(t.answer).replace(/\[(\d+)\]/g, (full, n) => {
    const r = t.sources[n - 1];
    return r
      ? btn(
          "open:" + r.id + ":" + r.page,
          "",
          full,
          "citation",
          r.label + " · 第 " + r.page + " 页",
        )
      : full;
  });
}
function refExcerpt(text) {
  const sentences = text.match(/[^.!?。！？]+[.!?。！？]/g) || [];
  const clean = sentences
    .map((s) => s.trim())
    .filter(
      (s) => s.length >= 55 && s.length < 500 && !/\d+.*\d+.*\d+/.test(s),
    );
  return (
    clean.find((s) =>
      /objective|optimiz|loss|similarity|contrastive|attention|architecture/i.test(
        s,
      ),
    ) ||
    clean[0] ||
    text
  ).slice(0, 148);
}
function drawRefs(t) {
  const box = $("#refs");
  if (!box) return;
  box.innerHTML = `<div class="between"><h2>原文依据</h2><small>${t?.sources?.length || 0} 个片段</small></div>${t?.sources?.length ? t.sources.map((s) => btn("open:" + s.id + ":" + s.page, "", `<div class="between"><b>[${s.number}] ${esc(s.label)}</b><span class="chip">第 ${s.page} 页</span></div><p>${esc(refExcerpt(s.snippet))}…</p>`, "ref", s.title)).join("") : '<p class="note">回答中的编号可定位到 PDF 原页。请对照原文核实结论。</p>'}`;
}
function chat() {
  main.innerHTML = `<div class="chat"><div class="chatbody"><div class="between"><div class="wrap">${btn("scope", "folder", scopeName(), "line")}<small>${engineName(prefs.engine)}</small></div>${btn("new", "plus", "新对话", "action")}</div>
${prefs.scope.length ? `<div class="wrap">${prefs.scope.map((i) => (file(i) ? btn("open:" + i, "paper", esc(file(i).title.slice(0, 30)), "chip") : "")).join("")}</div>` : ""}
<section id="thread">${prefs.chat.length ? prefs.chat.map((t, i) => `<div class="bubble">${esc(t.question)}</div><div class="between"><b class="row">${icon("ask")}知寻 <small>${engineName(t.engine)}</small></b>${btn("refs:" + i, "", t.sources.length + " 个片段", "action")}</div>${t.warning ? `<small class="warn">${esc(t.warning)}</small>` : ""}<div class="answer">${citations(t)}</div>`).join("") : `<div class="empty"><h2>想从论文中了解什么？</h2>检索原文，比较不同方法，沿着引用回到论文。<div class="suggest">${examples.ask.map((q, i) => btn("quick:" + i, "", q + icon("arrow"), "line")).join("")}</div></div>`}</section>
<form class="chat-input" id="askForm"><textarea id="question" aria-label="问题" placeholder="输入问题，按 Enter 发送…" maxlength="500" rows="2"></textarea><div class="between"><small>${prefs.engine === "siliconflow" ? "问题、近期对话与片段将发往硅基流动" : "对话保存在当前本地资料库"}</small><button class="primary">${icon("up")}发送</button></div></form></div><aside class="panel refs stack" id="refs"></aside></div>`;
  drawRefs(prefs.chat[turn] || prefs.chat.at(-1));
  $("#question").onkeydown = (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      $("#askForm").requestSubmit();
    }
  };
}
async function ask(q) {
  if (asking || !q.trim()) return;
  if (!papers.length) return notify("请先导入 PDF");
  asking = true;
  controller = new AbortController();
  const thread = $("#thread");
  if (!prefs.chat.length) thread.innerHTML = "";
  thread.insertAdjacentHTML(
    "beforeend",
    `<div class="bubble">${esc(q)}</div><b class="row">${icon("ask")}知寻</b><div class="answer" id="live">正在检索有页码的原文…</div>`,
  );
  $("#askForm").innerHTML =
    `<div class="between"><small>检索与生成中，正在核对证据编号…</small>${btn("stop", "close", "停止生成", "line")}</div>`;
  const live = $("#live");
  let text = "",
    result;
  live.scrollIntoView({ block: "center" });
  try {
    const r = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-SeekNote": "1" },
      body: JSON.stringify({
        question: q,
        ids: prefs.scope,
        history: prefs.chat
          .slice(-2)
          .map(({ question, answer }) => ({ question, answer })),
        engine: prefs.engine,
      }),
      signal: controller.signal,
    });
    const input = r.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    while (true) {
      let { value, done } = await input.read();
      buffer += value || "";
      let lines = buffer.split("\n");
      buffer = lines.pop();
      if (done && buffer) lines.push(buffer);
      for (const line of lines) {
        if (!line.trim()) continue;
        const data = JSON.parse(line);
        if (data.error) throw Error(data.error);
        if (data.sources) {
          drawRefs(data);
          live.textContent =
            "已找到 " + data.sources.length + " 个片段，正在生成回答…";
        }
        if (data.delta) {
          text += data.delta;
          live.textContent = text;
        }
        if (data.result) result = data.result;
      }
      if (done) break;
    }
    if (!result) throw Error("回答未完成");
    turn = -1;
    await save({
      chat: [...prefs.chat, { question: q, ...result }].slice(-16),
    });
  } catch (e) {
    notify(e.name === "AbortError" ? "已停止生成" : e.message);
  } finally {
    asking = false;
    if (page === "ask") {
      chat();
      if (!result) $("#question").value = q;
      $("#question").scrollIntoView({ block: "nearest" });
    }
  }
}

function picker(type, ids) {
  const all = papers.slice().reverse();
  return `<div class="stack"><input id="pickfilter" placeholder="筛选标题或主题" type="search"><div class="scroll" id="picklist">${all.map((r) => `<label class="pick"><input type="checkbox" value="${r.id}" ${ids.includes(r.id) ? "checked" : ""}><span class="grow">${esc(r.title)} <small>${esc(r.topic)}</small></span></label>`).join("") || empty("请先导入论文")}</div><div class="between">${btn("pickall", type === "archive" ? "check" : "close", type === "archive" ? "全选 / 全不选" : "清空选择", "line")}<small id="amount">${ids.length} 篇已选</small>${btn(type === "archive" ? "preview" : "setscope", "check", type === "archive" ? "预览方案" : "应用范围", "primary")}</div></div>`;
}
function archive(ids = []) {
  main.innerHTML = `<section class="panel stack"><div class="between"><h2>按研究方向归档</h2>${btn("moves", "history", "归档记录", "action")}</div><p>使用本地 E5 比较标题与摘要。确认方案后，所选 PDF 会移动到对应的主题目录。</p>
<label class="stack">候选主题<input id="topics" value="CV, NLP, RL, Multimodal, Generative AI, Robotics"></label>${picker("archive", ids)}</section>`;
}
function picked() {
  return $$("#picklist input:checked").map((i) => Number(i.value));
}
function tags(id) {
  const r = file(id);
  modal(
    r ? "编辑标签" : "批量添加标签",
    `<div class="stack"><p>${r ? esc(r.title) : "为选中的 " + chosen.size + " 项添加标签，保留原有标签。"}</p><input id="tags" placeholder="用逗号分隔，例如 精读，课程" value="${esc(r?.tags.join("，") || "")}"><div class="between"><small>${r ? "清空后保存即可移除标签" : "每项最多 24 个标签"}</small>${btn("savetags:" + (r?.id || ""), "check", "保存", "primary")}</div></div>`,
  );
}
async function preview() {
  const ids = picked();
  if (!ids.length) return notify("请至少选择一篇论文");
  modal("正在生成归档方案", "<p>分类计算在本机完成，尚未移动文件。</p>");
  try {
    lastPlan = await api("/plan", { ids, topics: $("#topics").value });
    if (!pop.open) return;
    const moved = lastPlan.items.filter((r) => r.src !== r.dest).length;
    modal(
      "检查归档方案",
      `<div class="stack"><p>${ids.length} 篇论文中将移动 ${moved} 篇，其他论文保留原位并同步分类。</p><section class="scroll">${lastPlan.items.map((r) => `<div class="entry"><div class="row"><span class="chip">${esc(r.topic)}</span><b>${esc(r.title)}</b></div><div class="muted">${esc(r.src)}<br>→ ${esc(r.dest)}</div></div>`).join("")}</section><p class="warn">确认后将修改文件位置。方案有效期 10 分钟。</p><div class="between">${btn("close", "", "返回修改", "line")}${btn("apply", "check", "确认归档", "primary")}</div></div>`,
    );
  } catch (e) {
    pop.close();
    throw e;
  }
}
function shortPath(path, depth = 2) {
  const parts = path.split(/[\\/]/).filter(Boolean);
  return (parts.length > depth ? "…/" : "") + parts.slice(-depth).join("/");
}
async function history() {
  const current = ++rev;
  const moves = historyMode === "move" ? await api("/history") : [];
  if (current !== rev) return;
  main.innerHTML = `<section class="panel stack"><div class="between"><div class="row">${btn("searches", "search", "搜索历史", historyMode === "search" ? "on" : "")}${btn("moves", "archive", "归档记录", historyMode === "move" ? "on" : "")}</div>${historyMode === "search" ? btn("erase", "close", "清空", "action") : ""}</div><div>${historyMode === "move" ? moves.map((r) => `<article class="entry"><div class="between"><b>${esc(r.title || r.new.split("/").pop())}</b><span class="chip">${esc(r.topic)}</span></div><div class="muted">${esc(shortPath(r.old))}　→　${esc(shortPath(r.new, 3))}</div><small>${esc(r.engine)}　·　${esc(r.moved_at)}</small></article>`).join("") || empty("暂无归档记录") : prefs.queries.map((r, i) => `<article class="entry between"><button class="titlelink" data-a="query:${i}">${esc(r.q)}</button><small>${names[r.k]}　${esc(r.date)}</small></article>`).join("") || empty("暂无搜索记录")}</div></section>`;
}
function settings() {
  main.innerHTML = `<div class="stack settings"><section class="panel"><h2>问答与模型</h2><div class="between"><div><b>回答方式</b><p>自动模式优先使用本地 Qwen3，缺少模型时显示原文摘录。</p></div><select id="engine" aria-label="问答模型">${opt("auto", "自动 · 仅本地", prefs.engine) + opt("extract", "原文摘录", prefs.engine) + (prefs.local ? opt("local", "Qwen3 4B", prefs.engine) : "") + (!prefs.offline ? opt("siliconflow", "硅基流动", prefs.engine) : "")}</select></div>
<div class="between"><div><b>本地模型</b><p>论文检索使用 E5，图片检索使用 SigLIP 2。</p></div><span class="chip">Qwen3 4B ${prefs.local ? "已安装" : "未安装"}</span></div>
<div class="between"><div><b>硅基流动 API</b><p>${prefs.offline ? "当前处于离线模式。若需云端问答，请在终端设置 SILICONFLOW_API_KEY 后，以非离线模式启动服务。" : "仅选用云端问答时发送问题、两轮历史与相关片段。密钥从服务端环境变量 SILICONFLOW_API_KEY 读取。"}</p></div><small>${prefs.offline ? "离线" : "可选"}</small></div></section>
<section class="panel"><h2>本机偏好</h2><div class="between"><b>外观</b>${btn("theme", prefs.theme === "dark" ? "sun" : "moon", prefs.theme === "dark" ? "切换为浅色" : "切换为深色", "line")}</div><div class="between"><div><b>当前对话</b><p>保留最近 16 轮，追问使用最近 2 轮作为上下文。</p></div>${btn("new", "close", "清除对话", "line")}</div><div class="between"><b>搜索历史</b>${btn("erase", "close", "清空记录", "line")}</div></section></div>`;
}
async function importFiles(fs, rebuild = false) {
  if (!fs.length || loading) return;
  loading = true;
  modal(
    rebuild ? "重建索引" : "导入资料",
    `<div class="stack"><p id="uploadStatus"></p><progress value="0" max="${fs.length}"></progress><div id="errors" class="scroll warn"></div></div>`,
  );
  let failures = [];
  try {
    for (let i = 0; i < fs.length; i++) {
      const f = fs[i],
        name = rebuild ? file(f).title : f.name;
      if ($("#uploadStatus"))
        $("#uploadStatus").textContent =
          `正在处理 ${i + 1} / ${fs.length}　${name}`;
      try {
        if (rebuild) await api("/reindex", { ids: [f] });
        else await api("/upload?name=" + encodeURIComponent(name), f);
      } catch (e) {
        failures.push(name + "　" + e.message);
      }
      if ($("progress")) $("progress").value = i + 1;
    }
    await reload();
    if ($("#uploadStatus")) {
      $("#uploadStatus").textContent =
        `已完成 ${fs.length - failures.length} 项，失败 ${failures.length} 项`;
      $("#errors").textContent = failures.join(" · ");
      $("#errors").insertAdjacentHTML(
        "afterend",
        btn("close", "check", "完成", "primary"),
      );
    }
    if (!asking) await go(page);
  } finally {
    loading = false;
  }
}
async function go(k, options = {}) {
  if (asking) return notify("请等待回答完成，或先停止生成");
  if (!names[k]) return;
  rev++;
  page = k;
  chosen.clear();
  active = 0;
  filters = { q: "", topic: "", tag: "", kind: "paper", limit: 8, ...options };
  chromeUI();
  $("#nav").classList.remove("open");
  window.scrollTo(0, 0);
  if (k === "home") home();
  else if (["paper", "image", "star"].includes(k)) await list();
  else if (k === "ask") chat();
  else if (k === "settings") settings();
  else if (k === "history") await history();
  else if (k === "archive") archive(options.ids);
  else if (k === "graph") {
    let n = rev;
    main.innerHTML = empty("正在匹配参考文献与语义近邻…");
    graphData ??= await api("/graph");
    if (n === rev) graphView();
  }
}
async function runQuery(k, q) {
  q = q.trim();
  if (k === "ask") {
    await go("ask");
    if (q) await ask(q);
    return;
  }
  if (q)
    save({
      queries: [
        { k, q, date: new Date().toLocaleDateString("zh-CN") },
        ...prefs.queries.filter((i) => i.k !== k || i.q !== q),
      ].slice(0, 50),
    }).catch(fail);
  if (page === "star" || page === k) {
    chosen.clear();
    filters.q = q;
    active = 0;
    await list();
  } else await go(k, { q });
}
async function annotate(ids, props) {
  await api("/annotate", { ids, ...props });
  await reload();
  chosen.clear();
  if (["paper", "star", "image"].includes(page)) await list();
  else if (page === "graph") {
    graphData = await api("/graph");
    drawGraph();
  } else if (page === "home") home();
}
function updateReader(el, action) {
  const parent = el.closest("[data-reader]"),
    key = parent.dataset.reader,
    state = readerState[key],
    r = file(state.id);
  if (action === "next") state.page++;
  if (action === "prev") state.page--;
  if (action === "page") state.page = Number(el.value);
  if (action === "mark") state.term = el.value;
  if (action === "plus" || action === "minus")
    state.zoom = Math.max(
      60,
      Math.min(240, state.zoom + (action === "plus" ? 20 : -20)),
    );
  parent.outerHTML = renderReader(r, state.page, key === "big");
}
async function action(el) {
  let [a, id, n] = el.dataset.a.split(":"),
    ids = [...chosen],
    r = file(id);
  if (a === "close") return el.closest("dialog").close();
  if (a === "stop") return controller.abort();
  if (a === "menu") return $("#nav").classList.toggle("open");
  if (a === "open") return openFile(+id, +n);
  if (a === "copy") {
    await navigator.clipboard.writeText(r.path);
    return notify("已复制文件路径");
  }
  if (["next", "prev", "minus", "plus"].includes(a)) return updateReader(el, a);
  if (a === "theme") {
    await save({ theme: prefs.theme === "light" ? "dark" : "light" });
    chromeUI();
    if (page === "settings") settings();
    return;
  }
  if (asking) return notify("正在生成回答，请稍候");
  switch (a) {
    case "go":
      return go(id);
    case "import":
      return modal(
        "导入资料",
        `<div class="stack"><button class="dropzone" data-a="browse">${icon("upload")}选择文件或拖入此处</button><p>支持 PDF、JPG、PNG、WebP、BMP 和 TIFF。每个文件不超过 64 MB。系统将副本保存在资料库中，原文件保持不变。</p></div>`,
      );
    case "browse":
      return $("#upload").click();
    case "quick": {
      const k = page === "home" ? mode : page === "star" ? filters.kind : page;
      return runQuery(k, examples[k][+id]);
    }
    case "topic":
      return go("paper", { topic: topics[+id] });
    case "pick": {
      active = r.id;
      const item = results.find((i) => i.id === active);
      if (window.innerWidth <= 760) return openFile(r.id, item.page);
      return drawList();
    }
    case "star":
      return annotate([r.id], { favorite: !r.favorite });
    case "batchstar":
      return annotate(ids, { favorite: page !== "star" });
    case "tags":
      return tags(id);
    case "savetags": {
      let list = $("#tags")
        .value.split(/[，,]/)
        .map((t) => t.trim())
        .filter(Boolean);
      pop.close();
      return annotate(id ? [r.id] : ids, { append: !id, tags: list });
    }
    case "clear":
      chosen.clear();
      return drawList();
    case "clearq":
      return runQuery(page === "star" ? filters.kind : page, "");
    case "order":
      filters.reverse = !filters.reverse;
      return list();
    case "reindex":
      return importFiles(ids, true);
    case "plan":
      return go("archive", { ids });
    case "moves":
      historyMode = "move";
      return go("history");
    case "searches":
      historyMode = "search";
      return history();
    case "erase":
      if (confirm("清空本机搜索历史？")) {
        await save({ queries: [] });
        if (page === "history") await history();
        else notify("已清空");
      }
      return;
    case "query": {
      const q = prefs.queries[+id];
      return runQuery(q.k, q.q);
    }
    case "preview":
      return preview();
    case "apply": {
      el.disabled = true;
      const d = await api("/apply", { token: lastPlan.token });
      await reload();
      await go("archive");
      return modal(
        "归档完成",
        `<p>已处理 ${d.count} 篇，失败 ${d.errors.length} 篇。</p><div class="warn">${d.errors.map(esc).join("<br>")}</div>`,
      );
    }
    case "pickall": {
      let nodes = $$("#picklist .pick:not([hidden]) input");
      let value = page === "archive" && !nodes.every((i) => i.checked);
      nodes.forEach((i) => (i.checked = value));
      $("#amount").textContent = picked().length + " 篇已选";
      return;
    }
    case "scope":
      return modal(
        "选择论文 · 留空使用全部，最多 6 篇",
        picker("ask", prefs.scope),
      );
    case "setscope":
    case "compare":
    case "askfile": {
      let s = a === "setscope" ? picked() : a === "compare" ? ids : [r.id];
      if (s.length > 6) {
        if (pop.open) $("#amount").textContent = "最多选择 6 篇";
        else notify("最多选择 6 篇");
        return;
      }
      if (prefs.chat.length && !confirm("更换范围会清空当前对话，是否继续？"))
        return;
      pop.close();
      read.close();
      await save({ scope: s, chat: [] });
      turn = -1;
      return go("ask");
    }
    case "refs":
      turn = Number(id);
      drawRefs(prefs.chat[turn]);
      return $("#refs").scrollIntoView({ block: "nearest" });
    case "new":
      if (!prefs.chat.length || confirm("清除当前对话并重置论文范围？")) {
        await save({ chat: [], scope: [] });
        turn = -1;
        if (page === "ask") chat();
        else notify("对话已清除");
      }
      return;
    case "edges":
      graphType = id;
      return graphView();
    case "node":
      graphId = +id;
      graphText = "";
      $("#graphText").value = "";
      return drawGraph();
    case "author":
      graphText = graphData.nodes.find((n) => n.id === graphId).authors[+id];
      $("#graphText").value = graphText;
      return drawGraph();
    case "word":
      graphText = id;
      $("#graphText").value = id;
      return drawGraph();
    case "gt":
      graphTopic = graphTopic === topics[+id] ? "" : topics[+id];
      positions = {};
      zoom = 1;
      pan = [0, 0];
      return graphView();
    case "zoom":
      if (id === "fit") {
        positions = {};
        zoom = 1;
        pan = [0, 0];
        return drawGraph();
      }
      return zoomAt(id === "in" ? 1.25 : 0.8);
  }
}
function fail(e) {
  if (pop.open) modal("操作未完成", `<p>${esc(e.message)}</p>`);
  else notify(e.message);
}
document.addEventListener("click", (e) => {
  if ($("#nav").classList.contains("open") && !e.target.closest("aside#nav")) {
    $("#nav").classList.remove("open");
    return;
  }
  const el = e.target.closest("[data-a]");
  if (el) action(el).catch(fail);
});
document.addEventListener("submit", (e) => {
  e.preventDefault();
  if (e.target.id === "search")
    runQuery(
      page === "home" ? mode : page === "star" ? filters.kind : page,
      $("#q").value,
    ).catch(fail);
  if (e.target.id === "askForm") ask($("#question").value).catch(fail);
});
document.addEventListener("input", (e) => {
  const el = e.target;
  if (el.id === "graphText") {
    graphText = el.value;
    drawGraph();
  }
  if (el.id === "pickfilter")
    $$(".pick").forEach(
      (p) =>
        (p.hidden = !p.textContent
          .toLowerCase()
          .includes(el.value.toLowerCase())),
    );
});
async function change(el) {
  if (el.id === "upload") {
    const fs = Array.from(el.files);
    el.value = "";
    return importFiles(fs);
  }
  if (el.id === "kind") {
    const old = $("#q").value;
    mode = el.value;
    home();
    $("#q").value = old;
    return;
  }
  if (el.hasAttribute("data-page")) return updateReader(el, "page");
  if (el.hasAttribute("data-mark")) return updateReader(el, "mark");
  if (el.id === "engine") {
    if (
      el.value === "siliconflow" &&
      !confirm("云端模式会发送问题、近期对话与论文片段给硅基流动，是否启用？")
    )
      return settings();
    await save({ engine: el.value });
    return notify("已保存回答方式");
  }
  if (el.id === "graphTopic") {
    graphTopic = el.value;
    positions = {};
    zoom = 1;
    pan = [0, 0];
    return drawGraph();
  }
  if (el.closest("#picklist")) {
    $("#amount").textContent = picked().length + " 篇已选";
    return;
  }
  if (el.id === "all" || el.dataset.id) {
    (el.id === "all" ? results.map((r) => r.id) : [+el.dataset.id]).forEach(
      (i) => (el.checked ? chosen.add(i) : chosen.delete(i)),
    );
    return drawList();
  }
  const key = {
    filterKind: "kind",
    filterTopic: "topic",
    filterTag: "tag",
    limit: "limit",
  }[el.id];
  if (key) {
    chosen.clear();
    filters[key] = el.value;
    if (key === "kind") {
      filters.topic = "";
      filters.q = "";
    }
    return list();
  }
}
document.addEventListener("change", (e) => change(e.target).catch(fail));
document.ondragover = (e) => {
  e.preventDefault();
  if (e.dataTransfer.types.includes("Files") && !pop.open && !read.open)
    $("#drop").hidden = false;
};
document.ondragleave = (e) => {
  if (!e.relatedTarget) $("#drop").hidden = true;
};
document.ondrop = (e) => {
  e.preventDefault();
  $("#drop").hidden = true;
  if (!read.open && !asking) importFiles([...e.dataTransfer.files]).catch(fail);
};
async function init() {
  prefs = await api("/preferences");
  if (
    (prefs.offline && prefs.engine === "siliconflow") ||
    (!prefs.local && prefs.engine === "local")
  )
    prefs.engine = "auto";
  await reload();
  if (prefs.scope.some((i) => !file(i))) prefs.scope = [];
  await go("home");
}
init().catch((e) => (main.innerHTML = empty("无法打开资料库", e.message)));
