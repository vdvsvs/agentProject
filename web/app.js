const $ = (selector) => document.querySelector(selector);
const form = $("#ask-form");
const question = $("#question");
const answer = $("#answer");
const sourceList = $("#source-list");
const dialog = $("#document-dialog");
const initialAnswer = answer.innerHTML;
const initialSources = sourceList.innerHTML;
let modelReady = false;
let loading = false;
let lastQuestion = "";

function icon(name) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  element.classList.add("icon");
  element.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(element.namespaceURI, "use");
  use.setAttribute("href", `#i-${name}`);
  element.append(use);
  return element;
}

function setConnection(connected) {
  $("#connection").classList.toggle("offline", !connected);
  $("#connection span:last-child").textContent = connected ? "本地已连接" : "本地服务未连接";
}

async function request(path, options) {
  let response;
  try { response = await fetch(path, options); }
  catch (error) {
    if (!(error instanceof TypeError)) throw error;
    setConnection(false);
    throw new Error("无法连接本地知识库服务，请确认服务正在运行，恢复后重新打开文档或刷新页面。");
  }
  setConnection(true);
  if (response.status === 401) throw new Error("登录未通过，请刷新页面后重新登录。");
  let data;
  try { data = await response.json(); }
  catch { throw new Error(`服务响应异常 (${response.status})`); }
  if (!response.ok) {
    const messages = {
      400: "问题内容未通过检查，请修改后重试。", 403: "此次操作未获许可，请检查账号权限与本次远端授权。",
      404: "文档不存在，或当前账号无权访问。", 421: "访问地址未获许可，请从配置的知识库地址打开。",
      422: "检测到不适合外发的敏感内容，请改用本地检索。",
      502: "模型服务暂时未能完成请求，可稍后重试或改用本地检索。", 503: "模型配置暂不可用，请联系管理员或使用本地检索。",
    };
    throw new Error(messages[response.status] || `请求失败 (${response.status})`);
  }
  return data;
}

function setFormMessage(message) {
  $("#form-message").textContent = message;
  $("#form-message").hidden = !message;
}

function updateMode() {
  const ai = form.elements.mode.value === "answer";
  $("#permission-wrap").hidden = !ai;
  $("#mode-hint").textContent = ai ? "本次授权后，相关内容将发送给模型服务商" : "仅在本地检索，文档内容不外传";
  $("#submit-label").textContent = loading ? (ai ? "生成中…" : "检索中…") : (ai ? "生成回答" : "开始检索");
  if (!ai) $("#allow-remote").checked = false;
}

function setBusy(busy) {
  loading = busy;
  answer.classList.toggle("loading", busy);
  answer.setAttribute("aria-busy", String(busy));
  for (const element of form.querySelectorAll("button, input")) element.disabled = busy;
  $("#answer-option input").disabled = busy || !modelReady;
  for (const button of document.querySelectorAll(".suggestion, #new-question")) button.disabled = busy;
  question.readOnly = busy;
  $("#local-search").disabled = busy;
  updateMode();
}

function showState(title, description, busy = false) {
  const container = document.createElement("div");
  container.className = "empty-state";
  if (busy) container.innerHTML = '<div class="loading-dots" aria-hidden="true"><i></i><i></i><i></i></div>';
  else container.append(icon("search"));
  const heading = document.createElement("h3");
  heading.textContent = title;
  const text = document.createElement("p");
  text.textContent = description;
  container.append(heading, text);
  answer.replaceChildren(container);
}

function setLibraryOpen(open) {
  const mobile = matchMedia("(max-width: 760px)").matches;
  document.body.classList.toggle("library-open", open);
  $("#library-toggle").setAttribute("aria-expanded", String(open));
  $("#library").inert = !open && mobile;
  $(".content-shell").inert = open && mobile;
  if (open && mobile) $("#library-close").focus();
  else if (mobile) $("#library-toggle").focus();
}

function renderDocuments(documents) {
  const list = $("#document-list");
  list.replaceChildren();
  for (const entry of documents) {
    const item = document.createElement("li");
    item.dataset.path = entry.path.toLocaleLowerCase();
    const button = document.createElement("button");
    button.type = "button";
    button.title = `${entry.path} · ${entry.chunks} 个片段`;
    const fileIcon = document.createElement("span");
    fileIcon.className = "file-icon";
    fileIcon.append(icon("file"));
    const name = document.createElement("span");
    name.className = "file-label";
    name.textContent = entry.path;
    const count = document.createElement("span");
    count.className = "file-count";
    count.textContent = entry.chunks;
    button.append(fileIcon, name, count);
    button.addEventListener("click", () => {
      document.querySelectorAll(".document-list [aria-current]").forEach((element) => element.removeAttribute("aria-current"));
      button.setAttribute("aria-current", "true");
      openDocument(entry.path);
    });
    item.append(button);
    list.append(item);
  }
  $("#filter-empty").hidden = documents.length > 0;
}

async function loadLibrary() {
  try {
    const [status, documents] = await Promise.all([request("/api/status"), request("/api/documents")]);
    modelReady = status.model_ready;
    $("#library-name").textContent = status.name;
    $("#document-count").textContent = status.documents;
    $("#library-stats").textContent = `${status.documents} 份文档 · ${status.chunks} 个可检索片段`;
    $("#answer-option input").disabled = !modelReady;
    $("#answer-option").title = modelReady ? "使用已配置的模型生成回答" : "模型尚未配置，或当前账号未获远端使用权限";
    $("#suggestions").hidden = status.name !== "sample_docs";
    renderDocuments(documents);
  } catch (error) {
    $("#library-stats").textContent = "暂时无法连接，请刷新页面重试。";
    $("#answer-option input").disabled = true;
    setFormMessage(`无法载入知识库：${error.message}`);
  }
}

function renderSources(sources, message = "没有可引用的文档片段。") {
  sourceList.replaceChildren();
  $("#source-count").textContent = sources.length;
  if (!sources.length) {
    const empty = document.createElement("div");
    empty.className = "source-empty";
    const text = document.createElement("p");
    text.textContent = message;
    empty.append(icon("book"), text);
    sourceList.append(empty);
  }
  for (const [index, source] of sources.entries()) {
    const card = document.createElement("button");
    card.className = "source-card";
    card.type = "button";
    const title = document.createElement("span");
    title.className = "source-path";
    const number = document.createElement("span");
    number.className = "source-number";
    number.textContent = String(index + 1).padStart(2, "0");
    title.append(number, document.createTextNode(source.path), icon("out"));
    const location = document.createElement("span");
    location.className = "source-location";
    location.textContent = `片段 ${source.chunk_id} · 字符 ${source.start}–${source.end}`;
    const preview = document.createElement("span");
    preview.className = "source-preview";
    preview.textContent = source.content;
    const open = document.createElement("span");
    open.className = "source-open";
    open.append(document.createTextNode("查看原文"), icon("arrow"));
    card.append(title, location, preview, open);
    card.addEventListener("click", () => openDocument(source.path, source));
    sourceList.append(card);
  }
}

async function openDocument(path, source) {
  setLibraryOpen(false);
  $("#document-title").textContent = path;
  $("#document-meta").textContent = source ? `片段 ${source.chunk_id} · 字符 ${source.start}–${source.end}` : "文档全文 · 只读预览";
  $("#document-content").textContent = "正在载入原文…";
  dialog.showModal();
  try {
    const entry = await request(`/api/document?path=${encodeURIComponent(path)}`);
    if (!dialog.open || $("#document-title").textContent !== path) return;
    const content = $("#document-content");
    content.replaceChildren();
    if (source && source.start >= 0 && source.end >= source.start && entry.content.slice(source.start, source.end + 1) === source.content) {
      content.append(entry.content.slice(0, source.start));
      const highlighted = document.createElement("mark");
      highlighted.textContent = source.content;
      content.append(highlighted, entry.content.slice(source.end + 1));
      $("#document-meta").textContent += " · 已高亮引用位置";
      highlighted.scrollIntoView({ block: "center" });
    } else content.textContent = entry.content;
  } catch (error) { $("#document-content").textContent = `无法读取文档：${error.message}`; }
}

form.addEventListener("change", () => { updateMode(); setFormMessage(""); });
question.addEventListener("input", () => { $("#character-count").textContent = `${question.value.length} / 2000`; });
question.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !event.isComposing) { event.preventDefault(); form.requestSubmit(); }
});
$("#document-filter").addEventListener("input", (event) => {
  const text = event.target.value.trim().toLocaleLowerCase();
  const items = [...$("#document-list").children];
  items.forEach((item) => { item.hidden = !item.dataset.path.includes(text); });
  $("#filter-empty").hidden = items.some((item) => !item.hidden);
});
for (const button of document.querySelectorAll(".suggestion")) button.addEventListener("click", () => {
  question.value = button.dataset.question;
  question.dispatchEvent(new Event("input"));
  question.focus();
});
$("#new-question").addEventListener("click", () => {
  form.reset(); updateMode(); setFormMessage("");
  $("#answer-recovery").hidden = true;
  question.dispatchEvent(new Event("input"));
  answer.innerHTML = initialAnswer;
  sourceList.innerHTML = initialSources;
  $("#source-count").textContent = "0";
  $("#result-title").textContent = "检索结果";
  $("#result-tag").textContent = "等待提问";
  question.focus();
});

$("#local-search").addEventListener("click", () => {
  question.value = lastQuestion;
  question.dispatchEvent(new Event("input"));
  form.elements.mode.value = "search";
  updateMode(); form.requestSubmit();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (loading) return;
  const mode = form.elements.mode.value;
  const text = question.value.trim();
  if (!text) { setFormMessage("请输入问题。"); question.focus(); return; }
  if (mode === "answer" && (!modelReady || !$("#allow-remote").checked)) {
    setFormMessage(modelReady ? "请先确认允许向模型服务商发送本次问题、相关文档片段及文件名。" : "模型尚未配置，请使用本地检索。");
    return;
  }
  const allowRemote = mode === "answer" && $("#allow-remote").checked;
  lastQuestion = text;
  $("#answer-recovery").hidden = true;
  setBusy(true); setFormMessage("");
  $("#result-title").textContent = mode === "answer" ? "模型回答" : "检索结果";
  $("#result-tag").textContent = "处理中";
  renderSources([], "正在查找相关来源…");
  showState(mode === "answer" ? "正在检索依据并生成回答…" : "正在翻阅你的知识库…", "请稍候，相关文档片段会显示在右侧或下方。", true);
  try {
    const result = await request("/api/ask", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: text, mode, allow_remote: allowRemote }),
    });
    if (result.sources.length || result.mode === "answer") {
      const content = document.createElement("div");
      content.className = "answer-text"; content.textContent = result.answer;
      answer.replaceChildren(content);
    } else showState("暂时没有足够的依据", "试着换个关键词，或先浏览左侧文档，确认知识库中是否包含相关内容。");
    const blocked = result.mode === "answer" && /引用未通过核对|已达到工具调用轮次上限/.test(result.answer);
    $("#result-tag").textContent = blocked ? "回答未通过核对" : result.sources.length ? `${result.sources.length} 条来源` : result.mode === "answer" ? "无引用来源" : "依据不足";
    $("#answer-recovery").hidden = !blocked;
    renderSources(result.sources);
  } catch (error) {
    showState("这次请求没有完成", error.message);
    $("#answer-recovery").hidden = mode !== "answer";
    renderSources([], "本次请求未获取到来源。");
    $("#result-tag").textContent = "请求失败";
    setFormMessage(error.message);
  } finally { $("#allow-remote").checked = false; setBusy(false); }
});

$("#library-toggle").addEventListener("click", () => setLibraryOpen(!document.body.classList.contains("library-open")));
$("#library-close").addEventListener("click", () => setLibraryOpen(false));
$("#library-overlay").addEventListener("click", () => setLibraryOpen(false));
$(".workspace-link").addEventListener("click", () => setLibraryOpen(false));
matchMedia("(max-width: 760px)").addEventListener("change", () => setLibraryOpen(false));
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !dialog.open) setLibraryOpen(false);
  if (event.key === "/" && !dialog.open && !/INPUT|TEXTAREA|SELECT/.test(event.target.tagName) && !event.target.isContentEditable) {
    event.preventDefault(); setLibraryOpen(true); $("#document-filter").focus();
  }
});
$("#close-dialog").addEventListener("click", () => dialog.close());
dialog.addEventListener("click", (event) => {
  const bounds = dialog.getBoundingClientRect();
  if (event.target === dialog && (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom)) dialog.close();
});
setLibraryOpen(false);
loadLibrary();
