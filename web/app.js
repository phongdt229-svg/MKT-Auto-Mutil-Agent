"use strict";

const $ = (s) => document.querySelector(s);
const DEPTS = [
  ["research", "Phòng Nghiên cứu"], ["content", "Phòng Nội dung"], ["video", "Phòng Video"],
  ["check", "Phòng Kiểm tra"], ["publish", "Phòng Đăng bài"],
];
const STATUS = {
  queued: "đang chờ", running: "đang làm", done: "đã xong", failed: "lỗi", waiting: "đang chờ",
  ready: "chờ đăng", partial: "xong một phần", draft: "bản nháp", cancelled: "đã hủy",
  published: "đã đăng", skipped: "chưa đăng", unknown: "không chắc", manual: "tự đăng tay",
  removed: "đã gỡ", sending: "đang gửi",
};
const CHANNEL = { wordpress: "WordPress", facebook: "Facebook", youtube: "YouTube", tiktok: "TikTok" };
let state = null;
let timer = null;

// Mọi nội dung được gắn bằng textContent, không ghép chuỗi HTML
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

async function api(path, body) {
  const res = await fetch(path, body === undefined ? undefined : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-App": "vpa" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (res.status === 401 && path !== "/api/login") showLogin(false);
  if (!res.ok) throw new Error(data.error || "Có lỗi");
  return data;
}

function toast(text) {
  const box = $("#toast");
  box.textContent = text;
  box.hidden = false;
  clearTimeout(box.timer);
  box.timer = setTimeout(() => (box.hidden = true), 5000);
}

async function run(button, work) {
  if (button) button.disabled = true;
  try { await work(); } catch (e) { toast(e.message); }
  if (button) button.disabled = false;
}

const act = (label, work, props = {}) =>
  el("button", { type: "button", ...props, onclick: (e) => run(e.target, work) }, label);

// ---------- Văn phòng ----------

const ICONS = {
  director: "M12 3l2.2 5.3L20 9l-4.4 3.8L17 19l-5-3.2L7 19l1.4-6.2L4 9l5.8-.7z",
  research: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4",
  content: "M4 20h4L19 9l-4-4L4 16zM13 7l4 4",
  video: "M3 6h12v12H3zM15 10l6-3v10l-6-3z",
  check: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5",
  publish: "M21 3L3 11l7 3 3 7zM10 14l5-5",
};

// ---------- Cảnh văn phòng isometric ----------

const NS = "http://www.w3.org/2000/svg";
function svg(tag, attrs = {}, ...children) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...children.flat().filter(Boolean));
  return node;
}

// Phép chiếu trục đo: x sang phải-xuống, y sang trái-xuống, z đi lên
const iso = (x, y, z = 0) => [((x - y) * 0.866).toFixed(1), ((x + y) * 0.5 - z).toFixed(1)];
const face = (points, fill) => svg("polygon", { points: points.map((p) => iso(...p).join(",")).join(" "), fill });
const shade = (hex, f) => "#" + [1, 3, 5].map((i) =>
  Math.round(parseInt(hex.slice(i, i + 2), 16) * f).toString(16).padStart(2, "0")).join("");

function box(x, y, z, w, d, h, color) {
  return svg("g", {},
    face([[x, y + d, z], [x + w, y + d, z], [x + w, y + d, z + h], [x, y + d, z + h]], shade(color, 0.86)),
    face([[x + w, y, z], [x + w, y + d, z], [x + w, y + d, z + h], [x + w, y, z + h]], shade(color, 0.72)),
    face([[x, y, z + h], [x + w, y, z + h], [x + w, y + d, z + h], [x, y + d, z + h]], color));
}

function dot(x, y, z, r, fill) {
  const [cx, cy] = iso(x, y, z);
  return svg("circle", { cx, cy, r, fill });
}

function person(x, y, shirt, hair, skin) {
  const [hx, hy] = iso(x, y, 66);
  return svg("g", { class: "person" },
    box(x - 13, y - 9, 20, 26, 18, 30, shirt),
    svg("circle", { cx: hx, cy: hy, r: 14, fill: skin }),
    svg("path", { d: `M${+hx - 15} ${hy}a15 15 0 0 1 30 0q-8 -8 -16 -5t-14 5z`, fill: hair }),
    svg("circle", { cx: +hx - 5, cy: +hy + 3, r: 1.7, fill: "#2b2d42" }),
    svg("circle", { cx: +hx + 5, cy: +hy + 3, r: 1.7, fill: "#2b2d42" }));
}

const desk = () => svg("g", {},
  box(-46, 2, 0, 6, 26, 26, "#b9855a"), box(40, 2, 0, 6, 26, 26, "#b9855a"),
  box(-52, -2, 26, 104, 34, 6, "#e7b98a"),
  box(14, 8, 32, 10, 8, 3, "#3d4263"), box(2, 6, 35, 34, 5, 22, "#3d4263"),
  face([[5, 11.2, 38], [33, 11.2, 38], [33, 11.2, 54], [5, 11.2, 54]], "#7dd3fc"),
  box(-36, 12, 32, 22, 14, 2, "#f8fafc"));

const PROPS = {
  director: () => [box(-64, -66, 0, 56, 6, 74, "#e8ecf8"), box(-58, -60, 46, 24, 1, 16, "#6366f1"),
    box(-30, -60, 30, 16, 1, 32, "#f59e0b"), box(-56, -60, 16, 36, 1, 6, "#10b981")],
  research: () => [box(-64, -62, 0, 30, 30, 10, "#f97316"), box(-61, -59, 10, 26, 26, 9, "#3b82f6"),
    box(-58, -56, 19, 22, 22, 8, "#10b981"), dot(-47, -45, 46, 15, "#38bdf8"), dot(-51, -45, 50, 6, "#4ade80")],
  content: () => [box(-64, -62, 0, 32, 32, 30, "#cbd5f5"), box(-60, -58, 30, 22, 26, 3, "#ffffff"),
    box(-58, -56, 33, 22, 26, 3, "#fef3c7"), box(44, -60, 0, 14, 14, 26, "#f59e0b"), box(48, -56, 26, 6, 6, 14, "#ef4444")],
  video: () => [box(-52, -52, 0, 5, 5, 46, "#475569"), box(-66, -62, 46, 34, 24, 22, "#334155"),
    box(-32, -56, 50, 10, 12, 12, "#0ea5e9"), dot(-58, -40, 76, 8, "#1e293b"), dot(-40, -40, 76, 8, "#1e293b")],
  check: () => [box(-64, -66, 0, 48, 6, 66, "#f1f5f9"), box(-57, -60, 46, 8, 1, 8, "#22c55e"),
    box(-44, -60, 48, 22, 1, 4, "#94a3b8"), box(-57, -60, 30, 8, 1, 8, "#22c55e"), box(-44, -60, 32, 22, 1, 4, "#94a3b8"),
    box(-57, -60, 14, 8, 1, 8, "#f59e0b"), box(-44, -60, 16, 22, 1, 4, "#94a3b8")],
  publish: () => [box(-66, -62, 0, 34, 34, 26, "#d9a066"), box(-52, -62, 26, 6, 34, 1, "#b45309"),
    box(-60, -56, 26, 24, 24, 18, "#e8b97e"), box(42, -62, 0, 22, 22, 18, "#d9a066")],
};

const LOOK = {  // áo, tóc, da, màu sàn
  director: ["#6366f1", "#2b2d42", "#f2c29b", "#c7cdfb"],
  research: ["#0ea5e9", "#7c3f1d", "#eab08a", "#bfe6fa"],
  content: ["#f59e0b", "#1f2937", "#f6cfa8", "#fde5b4"],
  video: ["#ec4899", "#4c1d95", "#d99a6c", "#fbcfe8"],
  check: ["#10b981", "#111827", "#f2c29b", "#bbf0d9"],
  publish: ["#ef4444", "#92400e", "#eab08a", "#fecaca"],
};

const SPOTS = { director: [500, 165], research: [172, 418], content: [500, 418], video: [828, 418],
  check: [336, 672], publish: [664, 672] };
const HAIRS = ["#2b2d42", "#7c3f1d", "#111827", "#b45309"];
const SKINS = ["#f2c29b", "#d99a6c", "#f6cfa8", "#eab08a"];

// Một chỗ ngồi: ghế, người, bàn; thu nhỏ rồi đặt vào vị trí trên sàn
function seat(x, y, scale, shirt, hair, skin, delay) {
  const nhanVien = person(0, -24, shirt, hair, skin);
  nhanVien.style.animationDelay = `${delay}s`;
  return svg("g", { transform: `translate(${iso(x, y).join(" ")}) scale(${scale})` },
    box(-14, -42, 0, 28, 24, 20, "#64748b"), box(-14, -46, 20, 28, 5, 30, "#475569"), nhanVien, desk());
}

// Phòng ban có ba nhân viên (góc sau để đồ nghề), AI chính ngồi một mình
function staff(key) {
  const [shirt, hair, skin] = LOOK[key];
  if (key === "director") return seat(10, 10, 1, shirt, hair, skin, 0);
  return [[-42, 40], [42, -40], [42, 42]].map(([x, y], i) => seat(x, y, 0.66,
    [shirt, shade(shirt, 0.78), shirt][i], HAIRS[(HAIRS.indexOf(hair) + i + 4) % 4],
    SKINS[(SKINS.indexOf(skin) + i) % 4], i * 0.23));
}
const PATHS = [["director", "research"], ["research", "content"], ["content", "video"],
  ["video", "check"], ["check", "publish"]];
const stations = {};

function station(key, title, onclick) {
  const floor = LOOK[key][3];
  const [cx, cy] = SPOTS[key];
  const name = svg("text", { x: 0, y: 113, class: "name" });
  name.textContent = title;
  const line = svg("text", { x: 0, y: 131, class: "line" });
  const tip = svg("title");
  const badge = svg("g", { class: "badge", transform: "translate(92 -82)" },
    svg("circle", { r: 20 }), svg("path", { d: ICONS[key], transform: "translate(-12 -12)" }));
  const bubble = svg("g", { class: "bubble", transform: "translate(-80 -80)" },
    svg("rect", { x: -26, y: -14, width: 52, height: 26, rx: 13 }),
    [-11, 0, 11].map((x) => svg("circle", { cx: x, cy: -1, r: 3.5 })));
  const node = svg("g", { class: "station", tabindex: 0, role: "button", transform: `translate(${cx} ${cy})` },
    tip,
    svg("g", { class: "lift" },
      box(-90, -90, -16, 180, 180, 16, floor),
      face([[-78, -78, 0.5], [78, -78, 0.5], [78, 78, 0.5], [-78, 78, 0.5]], shade(floor, 0.95)),
      svg("g", { transform: `translate(${iso(-10, -10).join(" ")})` }, PROPS[key]()),
      staff(key), badge, bubble),
    svg("rect", { class: "label", x: -112, y: 96, width: 224, height: 44, rx: 12 }), name, line);
  node.onclick = onclick;
  node.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onclick(); } };
  return { node, line, tip, title };
}

function buildScene() {
  const root = svg("svg", { viewBox: "0 0 1000 820", preserveAspectRatio: "xMidYMid meet" });
  const flows = svg("g");
  for (const [from, to] of PATHS) {
    const [a, b] = SPOTS[from], [c, d] = SPOTS[to];
    stations[to] = { flow: svg("path", { class: "flow", d: `M${a} ${b}L${c} ${d}` }) };
    flows.append(stations[to].flow);
  }
  root.append(flows);
  const all = [["director", "AI chính", () => $("#chat").elements.text.focus()],
    ...DEPTS.map(([key, name]) => [key, name, () => openSheet(name, () => roomDetail(state.steps.filter((s) => s.dept === key)))])];
  for (const [key, title, onclick] of all) {
    stations[key] = { ...stations[key], ...station(key, title, onclick) };
    root.append(stations[key].node);
  }
  $("#scene").replaceChildren(root);
}

function setStation(key, status, label, detail) {
  if (!stations.director) buildScene();
  const s = stations[key];
  const text = detail ? `${label} · ${detail}` : label;
  s.node.setAttribute("class", `station ${status}`);
  s.node.setAttribute("aria-label", `${s.title}: ${text}`);
  s.line.textContent = text.length > 33 ? text.slice(0, 32) + "…" : text;
  s.tip.textContent = `${s.title}: ${text}`;
  if (s.flow) s.flow.setAttribute("class", `flow ${status}`);
}

function render() {
  const steps = state.steps;
  const last = steps[steps.length - 1];
  const job = state.job;
  let head = "Đang rảnh, chờ bạn giao việc";
  let headStatus = "";
  if (job) {
    const where = last && DEPTS.find((d) => d[0] === last.dept);
    if (job.status === "running") {
      head = `Việc #${job.id}: ${where ? "đang giao cho " + where[1] : "đang chia việc"}`;
      headStatus = "running";
    } else {
      head = `Việc #${job.id} (${job.topic}): ${STATUS[job.status] || job.status}`;
      headStatus = job.status === "partial" ? "failed" : job.status;
    }
  }
  if (state.queued) head += ` · còn ${state.queued} việc chờ`;
  const headLabel = state.stopped ? "đang dừng đăng" : headStatus ? STATUS[job.status] || job.status : "sẵn sàng";
  setStation("director", headStatus, headLabel, job ? head.replace(/ \(.*\)/, "") : "chờ bạn giao việc");

  for (const [key] of DEPTS) {
    const mine = steps.filter((s) => s.dept === key);
    const step = mine[mine.length - 1];
    const skipped = key === "video" && job && !step && job.status !== "queued";
    const label = step ? STATUS[step.status] || step.status : skipped ? "nghỉ" : "đang chờ";
    setStation(key, step ? step.status : skipped ? "off" : "", label, step ? step.detail : "");
  }

  const report = $("#report");
  const atEnd = report.scrollHeight - report.scrollTop - report.clientHeight < 40;
  report.replaceChildren(...(state.messages.length ? state.messages.map((m) =>
    el("div", { className: `msg ${m.role}` }, el("small", {}, `${m.role === "user" ? "Bạn" : "AI chính"} · ${m.at}`), linkify(m.text)))
    : [el("div", { className: "empty" }, el("strong", {}, "Chưa có việc nào"),
        el("span", {}, "AI chính sẽ báo việc đang làm, link đã đăng và lỗi cần xử lý ở đây."))]));
  if (atEnd) report.scrollTop = report.scrollHeight;

  $("#cost").textContent = `Gemini hôm nay $${state.cost_today.toFixed(2)} · tháng $${state.cost_month.toFixed(2)}/${state.budget}`;
  const stop = $("#stop");
  stop.classList.toggle("on", state.stopped);
  stop.textContent = state.stopped ? "Đang dừng · Cho đăng lại" : "Dừng đăng tất cả";
}

const link = (url, label) => el("a", { href: url, target: "_blank", rel: "noopener" }, label || url);
const linkify = (text) => text.split(/(https?:\/\/\S+)/).map((part, i) => (i % 2 ? link(part) : part));

function roomDetail(steps) {
  if (!steps.length) return [el("p", { className: "muted" }, "Phòng này chưa có việc.")];
  return steps.map((s) => el("div", { className: "card" },
    el("div", { className: "row" }, el("strong", {}, s.agent),
      el("span", { className: `tag ${s.status}` }, STATUS[s.status] || s.status),
      el("span", { className: "muted" }, s.at)),
    el("div", {}, s.detail)));
}

async function refresh() {
  clearTimeout(timer);
  try {
    state = await api("/api/state");
    render();
  } catch (e) {
    if ($("#office").hidden) return;
    toast("Mất kết nối với công cụ: " + e.message);
  }
  timer = setTimeout(refresh, 3000);
}

// ---------- Các mục mở đè lên ----------

let current = null;

async function openSheet(title, build) {
  current = [title, build];
  $("#sheet-title").textContent = title;
  $("#overlay").hidden = false;
  try {
    const nodes = await build();
    if (current && current[0] === title) $("#sheet-body").replaceChildren(...nodes);
  } catch (e) {
    toast(e.message);
  }
}
const reload = () => current && openSheet(...current);
const post = async (path, body) => { await api(path, body); await reload(); await refresh(); };

function frame(html) {
  // sandbox rỗng: HTML bên trong không chạy được mã
  const node = el("iframe", { srcdoc: `<meta charset="utf-8"><base target="_blank"><body style="font-family:sans-serif">${html}` });
  node.setAttribute("sandbox", "");
  return node;
}

const fileUrl = (job, name, download) => `/api/file?job=${job}&name=${name}${download ? "&download=1" : ""}`;

function jobCard(job) {
  const pubs = job.publications.map((p) => el("div", { className: "row" },
    el("span", { className: `tag ${p.status}` }, `${CHANNEL[p.channel]}: ${STATUS[p.status] || p.status}`),
    p.url && p.status === "published" ? link(p.url) : null,
    p.stats ? el("span", { className: "muted" }, Object.entries(JSON.parse(p.stats)).map(([k, v]) => `${v} ${k}`).join(" · ")) : null,
    p.error ? el("span", { className: "muted" }, p.error) : null,
    p.status === "published" && p.channel !== "tiktok" ? act("Gỡ bài", async () => {
      if (window.confirm(`Gỡ bài khỏi ${CHANNEL[p.channel]}?`)) await post("/api/publication", { id: p.id, action: "remove" });
    }, { className: "danger" }) : null,
    p.status === "unknown" ? [
      act("Đã lên rồi", () => post("/api/publication", { id: p.id, action: "confirm" })),
      act("Chưa lên, đăng lại", () => post("/api/publication", { id: p.id, action: "repost" })),
    ] : null));

  const web = job.web;
  return el("div", { className: "card" },
    el("h3", {}, `#${job.id} · ${web ? web.title : job.topic}`),
    el("div", { className: "row" },
      el("span", { className: `tag ${job.status}` }, STATUS[job.status] || job.status),
      el("span", { className: "muted" }, `${job.created_at} · ${job.request}`)),
    job.error ? el("div", { className: "error" }, job.error) : null,
    job.issues.length ? el("div", { className: "error" }, "Kiểm tra: " + job.issues.join("; ")) : null,
    pubs,
    web ? el("details", {}, el("summary", {}, "Bài web"),
      job.cover ? el("img", { src: fileUrl(job.id, job.cover), alt: "Ảnh đại diện" }) : null,
      el("p", { className: "muted" }, `Chuyên mục: ${web.category || "-"} · SEO: ${web.seo_description || "-"}`),
      frame(web.html)) : null,
    job.facebook ? el("details", {}, el("summary", {}, "Bài Facebook"), el("pre", {}, job.facebook)) : null,
    job.has_video ? el("details", {}, el("summary", {}, "Video"),
      el("video", { src: fileUrl(job.id, "video.mp4"), controls: true, preload: "none" }),
      el("div", { className: "row" }, el("a", { href: fileUrl(job.id, "video.mp4", true) }, "Tải video"),
        job.tiktok_caption ? act("Chép caption TikTok", async () => {
          await navigator.clipboard.writeText(job.tiktok_caption);
          toast("Đã chép caption");
        }) : null),
      job.tiktok_caption ? el("pre", {}, job.tiktok_caption) : null) : null,
    job.sources.length ? el("details", {}, el("summary", {}, `Nguồn (${job.sources.length})`),
      el("ul", {}, job.sources.map((s) => el("li", {}, link(s.url, s.title)))),
      job.suggestions ? frame(job.suggestions) : null) : null,
    el("div", { className: "row" },
      ["failed", "partial", "cancelled", "draft"].includes(job.status) ? act("Làm lại phần chưa xong", () => post("/api/job", { id: job.id, action: "retry" })) : null,
      ["queued", "waiting", "ready", "running"].includes(job.status) ? act("Hủy việc", () => post("/api/job", { id: job.id, action: "cancel" }), { className: "danger" }) : null));
}

async function resultsView() {
  const { jobs } = await api("/api/results");
  return jobs.length ? jobs.map(jobCard) : [el("p", { className: "muted" }, "Chưa có bài nào.")];
}

async function schedulesView() {
  const { schedules, upcoming } = await api("/api/schedules");
  const cards = schedules.map((s) => {
    const time = el("input", { type: "time", value: s.time });
    const end = el("input", { type: "date", value: s.end_date || "" });
    const topics = el("textarea", { rows: 3, value: s.topics.join("\n") });
    return el("div", { className: "card" },
      el("h3", {}, `Lệnh #${s.id}: ${s.topic}`),
      el("div", { className: "row" },
        el("span", { className: `tag ${s.active ? "done" : "draft"}` }, s.active ? "đang chạy" : "tạm dừng"),
        el("span", { className: "muted" }, s.channels.split(",").map((c) => CHANNEL[c]).join(", ") + (s.video ? " · có video" : ""))),
      el("div", { className: "grid" }, el("label", {}, "Giờ chạy", time), el("label", {}, "Ngày kết thúc", end)),
      el("label", {}, "Danh sách chủ đề con (mỗi dòng một chủ đề, để trống thì tự chọn)", topics),
      el("div", { className: "row" },
        act("Lưu", () => post("/api/schedule", { id: s.id, action: "save", time: time.value, end_date: end.value, topics: topics.value })),
        act(s.active ? "Tạm dừng" : "Chạy tiếp", () => post("/api/schedule", { id: s.id, action: "toggle" })),
        act("Chạy ngay", () => post("/api/schedule", { id: s.id, action: "run" })),
        act("Xóa", async () => {
          if (window.confirm("Xóa lệnh lặp này?")) await post("/api/schedule", { id: s.id, action: "delete" });
        }, { className: "danger" })));
  });
  const next = upcoming.map((j) => el("div", { className: "card row" },
    el("strong", {}, `#${j.id} ${j.topic}`), el("span", { className: `tag ${j.status}` }, STATUS[j.status]),
    el("span", { className: "muted" }, j.publish_at ? `đăng lúc ${j.publish_at}` : ""),
    act("Hủy", () => post("/api/job", { id: j.id, action: "cancel" }), { className: "danger" })));
  return [
    el("h3", {}, "Lệnh lặp hằng ngày"),
    ...(cards.length ? cards : [el("p", { className: "muted" }, "Chưa có. Nhắn AI chính, ví dụ: “Mỗi ngày 8 giờ sáng viết một bài về camera an ninh”.")]),
    el("h3", {}, "Bài sắp đăng"),
    ...(next.length ? next : [el("p", { className: "muted" }, "Không có.")]),
  ];
}

async function brandView() {
  const brand = await api("/api/brand");
  const fields = [["intro", "Giới thiệu"], ["voice", "Giọng văn"], ["products", "Sản phẩm"],
    ["prices", "Giá và khuyến mãi"], ["contact", "Liên hệ"], ["banned", "Không được nói (mỗi dòng một từ hoặc cụm từ)"]];
  const form = el("form", {}, fields.map(([key, label]) =>
    el("label", {}, label, el("textarea", { name: key, rows: 3, value: brand[key] || "" }))),
    el("button", { className: "primary" }, "Lưu hồ sơ"));
  form.onsubmit = (e) => {
    e.preventDefault();
    run(e.submitter, async () => {
      await api("/api/brand", Object.fromEntries(new FormData(form)));
      toast("Đã lưu hồ sơ thương hiệu");
    });
  };
  return [form];
}

async function connectionsView() {
  const c = await api("/api/connections");
  const input = (name, label, secret) => {
    const locked = c.from_env.includes(name);
    return el("label", {}, label + (locked ? " (lấy từ .env)" : ""), el("input", {
      name, disabled: locked, type: secret ? "password" : "text", autocomplete: "off",
      value: secret ? "" : c[name] || "",
      placeholder: secret && c[name] ? "đã lưu, để trống nếu giữ nguyên" : "",
    }));
  };
  const box = (title, key, ...body) => {
    const result = el("span", { className: "muted" });
    return el("div", { className: "card" }, el("h3", {}, title), ...body,
      key ? el("div", { className: "row" }, act("Kiểm tra", async () => {
        result.textContent = "đang kiểm tra…";
        try { result.textContent = "✔ " + (await api("/api/check", { name: key })).message; }
        catch (e) { result.textContent = "✘ " + e.message; }
      }), result) : null);
  };
  const models = Object.entries(c.models).map(([k, v]) =>
    el("label", {}, `Model ${k}`, el("input", { name: "model." + k, value: v })));
  const limits = Object.entries(c.limits).map(([k, v]) =>
    el("label", {}, `Số bài tối đa một ngày: ${CHANNEL[k]}`, el("input", { name: "limit." + k, type: "number", min: 0, value: v })));

  const form = el("form", {},
    box("Claude", "claude", el("p", { className: "muted" }, "Dùng Claude Code đã đăng nhập trên máy. Đăng nhập lại bằng lệnh: claude auth login")),
    box("Gemini", "gemini", input("gemini_key", "API key", true)),
    box("WordPress", "wordpress", el("div", { className: "grid" },
      input("wp_url", "Địa chỉ web (https://…)"), input("wp_user", "Tên đăng nhập"), input("wp_password", "Mật khẩu ứng dụng", true))),
    box("Facebook Page", "facebook", el("div", { className: "grid" },
      input("fb_page_id", "Page ID"), input("fb_token", "Page access token", true))),
    box("YouTube", "youtube",
      el("div", { className: "grid" }, input("yt_client_id", "OAuth Client ID"), input("yt_client_secret", "Client secret", true),
        input("yt_privacy", "Chế độ video: public, unlisted, private")),
      el("p", {}, "Lưu Client ID và secret trước, rồi ",
        el("a", { href: "/oauth/youtube/start" }, c.yt_connected ? "kết nối lại kênh" : "đăng nhập kênh YouTube"))),
    box("Giới hạn và chi phí", null, el("div", { className: "grid" }, limits,
      el("label", {}, "Chi tối đa cho Gemini mỗi tháng (USD)", el("input", { name: "budget_month", type: "number", min: 0, step: "0.5", value: c.budget_month })),
      el("label", {}, "Giờ báo cáo cuối ngày", el("input", { name: "report_time", type: "time", value: c.report_time })))),
    el("details", { className: "card" }, el("summary", {}, "Model AI (nâng cao)"), el("div", { className: "grid" }, models)),
    el("button", { className: "primary" }, "Lưu"));

  form.onsubmit = (e) => {
    e.preventDefault();
    run(e.submitter, async () => {
      const body = { models: {}, limits: {} };
      for (const [name, value] of new FormData(form)) {
        const [group, key] = name.split(".");
        if (group === "model") body.models[key] = value;
        else if (group === "limit") body.limits[key] = value;
        else body[name] = value;
      }
      await api("/api/connections", body);
      toast("Đã lưu");
      await reload();
    });
  };

  const password = el("form", { className: "card" }, el("h3", {}, "Đổi mật khẩu đăng nhập"),
    el("div", { className: "grid" },
      el("label", {}, "Mật khẩu cũ", el("input", { name: "old", type: "password", required: true })),
      el("label", {}, "Mật khẩu mới", el("input", { name: "new", type: "password", required: true, minLength: 6 }))),
    el("button", {}, "Đổi mật khẩu"));
  password.onsubmit = (e) => {
    e.preventDefault();
    run(e.submitter, async () => {
      await api("/api/password", Object.fromEntries(new FormData(password)));
      showLogin(false);
    });
  };
  return [form, password];
}

const PANELS = {
  results: ["Kết quả", resultsView], schedules: ["Lịch đăng", schedulesView],
  brand: ["Thương hiệu", brandView], connections: ["Kết nối", connectionsView],
};

// ---------- Khởi động ----------

function showLogin(setup) {
  clearTimeout(timer);
  $("#office").hidden = true;
  $("#login").hidden = false;
  $("#login-form").dataset.setup = setup ? "1" : "";
  $("#login-hint").textContent = setup ? "Lần đầu chạy: đặt mật khẩu cho tài khoản admin (ít nhất 6 ký tự)." : "";
}

function showOffice() {
  $("#login").hidden = true;
  $("#office").hidden = false;
  refresh();
  const panel = PANELS[location.hash.slice(1)];
  if (panel) openSheet(...panel);
}

$("#login-form").onsubmit = (e) => {
  e.preventDefault();
  const form = e.target;
  run(e.submitter, async () => {
    $("#login-error").textContent = "";
    const body = Object.fromEntries(new FormData(form));
    try {
      if (form.dataset.setup) await api("/api/setup", body);
      await api("/api/login", body);
      form.reset();
      showOffice();
    } catch (err) {
      $("#login-error").textContent = err.message;
    }
  });
};

$("#chat").onsubmit = (e) => {
  e.preventDefault();
  const box = e.target.elements.text;
  run(e.submitter, async () => {
    const text = box.value;
    box.value = "";
    setTimeout(refresh, 400);
    try { await api("/api/chat", { text }); } catch (err) { box.value = text; throw err; }
    await refresh();
  });
};
$("#chat textarea").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    e.target.form.requestSubmit();
  }
};

document.querySelectorAll("nav button").forEach((b) => (b.onclick = () => openSheet(...PANELS[b.dataset.panel])));
const closeSheet = () => { $("#overlay").hidden = true; current = null; history.replaceState(null, "", "/"); };
$("#close").onclick = closeSheet;
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeSheet(); });
$("#stop").onclick = (e) => run(e.target, async () => { await api("/api/stop", { stop: !state.stopped }); await refresh(); });
$("#logout").onclick = (e) => run(e.target, async () => { await api("/api/logout", {}); showLogin(false); });
$("#fullscreen").onclick = () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen());
document.addEventListener("fullscreenchange", () => {
  $("#fullscreen").textContent = document.fullscreenElement ? "Thoát toàn màn hình" : "Toàn màn hình";
});

// Mặc định theo Windows, bấm nút thì nhớ lựa chọn
const setTheme = (name) => (document.documentElement.dataset.theme = name);
setTheme(localStorage.getItem("theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
$("#theme").onclick = () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  localStorage.setItem("theme", next);
  setTheme(next);
};
document.querySelectorAll("#hints button").forEach((b) => (b.onclick = () => {
  const box = $("#chat").elements.text;
  box.value = b.textContent;
  box.focus();
}));

api("/api/me").then((me) => (me.login ? showOffice() : showLogin(me.setup)));
