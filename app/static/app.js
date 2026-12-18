const $ = (id) => document.getElementById(id);
let toastTimer;
const say = (text) => {
  const t = $("toast"); if (!t) return;
  t.textContent = text; t.classList.add("on");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("on"), 5000);
};
const flash = (b, text) => { const old = b.textContent; b.textContent = text; b.disabled = true; setTimeout(() => { b.textContent = old; b.disabled = false; }, 1600); };
const on = (id, fn) => $(id)?.addEventListener(id === "file" ? "change" : "click", async (ev) => {
  try { await fn(ev.currentTarget); } catch (e) { say(e.message); }
});

async function call(url, body) {
  const options = body === undefined ? {} : body instanceof FormData ? { method: "POST", body }
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const res = await fetch(url, options);
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new Error(typeof data?.detail === "string" ? data.detail
      : res.status === 422 ? "Check the input. The job description needs 50+ characters." : "Server error " + res.status + ". See the terminal.");
  }
  return res;
}
const json = async (url, body) => (await call(url, body)).json();
const values = (ids) => Object.fromEntries(ids.filter($).map((id) => [id, $(id).value]));
const details = ["resume", "extra", "contact", "skills"];
let kind = "resume", mode = "live", pdfUrl = null, pdfRun = 0, pdfTimer, personId = null;

function render() {
  const paper = $("paper");
  paper.className = "paper " + $("style").value;
  paper.replaceChildren();
  const text = $("out-" + kind).value;
  if (!text.trim()) {
    const p = document.createElement("p");
    p.className = "empty";
    p.textContent = "Your " + (kind === "letter" ? "cover letter" : "resume") + " will appear here.";
    return paper.append(p);
  }
  let named = kind === "letter", top = kind === "resume", list = null;
  for (const raw of text.split("\n")) {
    const line = raw.trim().replaceAll("**", "");
    if (!line) continue;
    const clean = line.replace(/^[#: ]+|[#: ]+$/g, "");
    let tag = "p", shown = line, cls = "";
    if (!named) { named = true; tag = "h1"; shown = clean; }
    else if (kind === "resume" && clean === clean.toUpperCase() && clean !== clean.toLowerCase() && clean.length < 45 && !/^[-\u2022] /.test(line)) { top = false; tag = "h2"; shown = clean; }
    else if (/^(- |\u2022 )/.test(line)) { tag = "li"; shown = line.slice(2); }
    else if (top) cls = "sub";
    if (tag === "li" && !list) { list = document.createElement("ul"); paper.append(list); }
    if (tag !== "li") list = null;
    const el = document.createElement(tag);
    el.textContent = shown;
    if (cls) el.className = cls;
    (tag === "li" ? list : paper).append(el);
  }
}
const exportBody = (fmt) => ({ text: $("out-" + kind).value, kind, fmt, style: $("style").value, pages: Number($("pages").value) });

async function refreshPdf() {
  if (!$("out-" + kind).value.trim()) { $("pdf").removeAttribute("src"); return; }
  const mine = ++pdfRun;
  say("Rendering PDF...");
  try {
    const url = URL.createObjectURL(await (await call("/api/export", exportBody("pdf"))).blob());
    if (mine !== pdfRun) return URL.revokeObjectURL(url);
    if (pdfUrl) URL.revokeObjectURL(pdfUrl);
    pdfUrl = url;
    $("pdf").src = url;
  } catch (e) { say(e.message); }
}
function later() { if (mode === "pdf") { clearTimeout(pdfTimer); pdfTimer = setTimeout(refreshPdf, 600); } }
function show() {
  $("paper").hidden = mode !== "live";
  $("pdf").hidden = mode !== "pdf";
  $("out-resume").hidden = mode !== "edit" || kind !== "resume";
  $("out-letter").hidden = mode !== "edit" || kind !== "letter";
  document.querySelectorAll("[data-kind]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.kind === kind)));
  document.querySelectorAll("[data-mode]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
  render();
  if (mode === "pdf") refreshPdf();
}
function setOutput(resume, letter) {
  $("out-resume").value = resume || "";
  $("out-letter").value = letter || "";
  mode = "live";
  show();
}

async function loadHistory() {
  const list = $("history");
  if (!list) return;
  list.replaceChildren();
  const items = await json("/api/history");
  if (!items.length) {
    const li = document.createElement("li");
    li.className = "empty";
    li.textContent = "Nothing yet. Every document you generate lands here.";
    return list.append(li);
  }
  for (const item of items) {
    const li = document.createElement("li");
    const open = document.createElement("button");
    open.textContent = item.label;
    const date = document.createElement("small");
    date.textContent = item.created;
    open.append(date);
    open.onclick = async () => { const a = await json("/api/history/" + item.id); setOutput(a.resume, a.letter); };
    const del = document.createElement("button");
    del.className = "x";
    del.textContent = "x";
    del.setAttribute("aria-label", "Delete " + item.label);
    del.onclick = async () => { await call("/api/history/" + item.id + "/delete", {}); loadHistory(); };
    li.append(open, del);
    list.append(li);
  }
}

async function loadPeople(select) {
  const list = await json("/api/people");
  const sel = $("person");
  sel.replaceChildren(new Option("New profile", ""));
  list.forEach((p) => sel.append(new Option(p.name, String(p.id))));
  if (select) sel.value = String(select);
  return list;
}
async function openPerson(id) {
  const p = await json("/api/people/" + id);
  details.forEach((k) => { $(k).value = p[k] || ""; });
  personId = id;
}
function clearForm() {
  [...details, "job", "focus"].forEach((k) => { if ($(k)) $(k).value = ""; });
  personId = null;
  if ($("person")) $("person").value = "";
  $("missing").textContent = "";
  setOutput("", "");
}

on("login", async () => { await call("/api/login", values(["user", "password"])); location.href = "/studio"; });
on("logout", async () => { await call("/api/logout", {}); location.href = "/"; });
on("save", async (b) => {
  const res = await json("/api/people", { id: personId, ...values(details) });
  personId = res.id;
  await loadPeople(res.id);
  flash(b, "Saved!");
  say("Profile saved: " + res.name);
});
on("clear", clearForm);
on("newperson", clearForm);
on("delperson", async () => {
  if (!personId) return say("Pick a saved profile first.");
  if (!confirm("Delete this profile?")) return;
  await call("/api/people/" + personId + "/delete", {});
  await loadPeople();
  clearForm();
  say("Profile deleted.");
});
on("savehist", async (b) => {
  if (!$("label").value.trim()) return say("Name this application first.");
  await call("/api/history", { label: $("label").value, resume: $("out-resume").value, letter: $("out-letter").value });
  $("label").value = "";
  flash(b, "Saved!");
  loadHistory();
});
on("file", async () => {
  const form = new FormData();
  form.append("file", $("file").files[0]);
  say("Reading your file...");
  $("resume").value = (await json("/api/extract", form)).text;
  say("File read. Check the text.");
});
on("go", async () => {
  $("go").disabled = true;
  say("Writing... this takes 20 to 40 seconds.");
  try {
    const out = await json("/api/generate", values([...details, "job", "pages", "tone", "focus"]));
    setOutput(out.resume, out.cover_letter);
    const bits = [], m = out.match || { found: [], absent: [] }, total = m.found.length + m.absent.length;
    if (total) bits.push("ATS keywords in your resume: " + m.found.length + " of " + total + (m.absent.length ? ". Not shown: " + m.absent.join(", ") : "") + ".");
    if (out.missing.length) bits.push("The job also asks for, not in your material: " + out.missing.join("; ") + ".");
    if (out.warnings.length) bits.push("Check these terms, they are not in your material: " + out.warnings.join(", ") + ".");
    $("missing").textContent = bits.join("\n");
    if ($("label")) $("label").value = out.label || "";
    if ($("savehist")) {
      await call("/api/history", { label: out.label || "Untitled application", resume: out.resume, letter: out.cover_letter });
      loadHistory();
    }
    say("Done. Read every line before you send it.");
  } finally { $("go").disabled = false; }
});

if ($("paper")) {
  document.querySelectorAll("[data-kind]").forEach((b) => b.addEventListener("click", () => { kind = b.dataset.kind; show(); }));
  document.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => { mode = b.dataset.mode; show(); }));
  ["out-resume", "out-letter"].forEach((id) => $(id).addEventListener("input", render));
  ["style", "pages"].forEach((id) => $(id).addEventListener("change", () => { render(); later(); }));
  document.querySelectorAll("[data-fmt]").forEach((button) => button.addEventListener("click", async () => {
    const fmt = button.dataset.fmt;
    if (!$("out-" + kind).value.trim()) return say("Write your documents first.");
    say("Preparing " + fmt.toUpperCase() + "...");
    try {
      const url = URL.createObjectURL(await (await call("/api/export", exportBody(fmt))).blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = (kind === "letter" ? "cover-letter." : "resume.") + fmt;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      say("Downloaded.");
    } catch (e) { say(e.message); }
  }));
  const copy = document.createElement("button");
  copy.textContent = "Copy text";
  copy.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("out-" + kind).value); say("Copied. Paste it into the portal."); }
    catch (e) { say("Copy failed. Use Edit text and select all."); }
  });
  document.querySelector("[data-fmt='docx']").after(copy);
  show();
  if ($("save")) {
    $("person").addEventListener("change", () => { const id = Number($("person").value); return id ? openPerson(id).catch((e) => say(e.message)) : clearForm(); });
    loadHistory().catch((e) => say(e.message));
    loadPeople().then(async (list) => {
      if (list.length) { $("person").value = String(list[0].id); await openPerson(list[0].id); }
    }).catch((e) => say(e.message));
  }
}