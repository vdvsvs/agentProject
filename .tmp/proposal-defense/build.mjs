import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

const workspaceDir = "E:/agentProject";
const buildDir = path.join(workspaceDir, ".tmp/proposal-defense");
const renderDir = path.join(buildDir, "rendered");
const candidatePath = path.join(buildDir, "candidate.pptx");
const finalPath = path.join(
  workspaceDir,
  "output/proposal_defense_20261124/开题答辩-王荣添-答辩稿.pptx",
);
const skillDir =
  "C:/Users/王荣添/.codex/plugins/cache/openai-primary-runtime/presentations/26.1119.11507/skills/presentations";
const pythonExecutable =
  "C:/Users/王荣添/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe";
const artifactModule =
  "C:/Users/王荣添/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs";
process.env.RUNTIME_NODE_MODULES = path.resolve(path.dirname(artifactModule), "../../..");
process.env.RUNTIME_NODE = process.execPath;
process.env.RUNTIME_PYTHON = pythonExecutable;

const { Presentation, PresentationFile } = await import(
  pathToFileURL(artifactModule).href,
);

const W = 1280;
const H = 720;
const FONT = "Microsoft YaHei";
const C = {
  ink: "#1B2928",
  teal: "#177E78",
  tealLight: "#DCEEEA",
  coral: "#D97557",
  coralLight: "#F7E4DC",
  gold: "#D2A13B",
  goldLight: "#F4EACD",
  paper: "#F8FAF7",
  white: "#FFFFFF",
  mist: "#EEF3F0",
  line: "#D7E1DC",
  muted: "#586663",
  mutedLight: "#788581",
};

const presentation = Presentation.create({
  slideSize: { width: W, height: H },
});

function rect(slide, x, y, width, height, fill, options = {}) {
  return slide.shapes.add({
    geometry: options.geometry ?? "rect",
    name: options.name,
    position: { left: x, top: y, width, height },
    fill,
    line: options.line ?? { style: "solid", fill: "none", width: 0 },
  });
}

function line(slide, x, y, width, color = C.line, height = 1) {
  return rect(slide, x, y, width, height, color);
}

function text(slide, value, x, y, width, height, options = {}) {
  const shape = slide.shapes.add({
    geometry: "textbox",
    name: options.name,
    position: { left: x, top: y, width, height },
    fill: "none",
    line: { style: "solid", fill: "none", width: 0 },
  });
  shape.text = value;
  shape.text.style = {
    fontSize: options.size ?? 24,
    typeface: FONT,
    color: options.color ?? C.ink,
    bold: options.bold ?? false,
    alignment: options.align ?? "left",
    verticalAlignment: options.valign ?? "middle",
    insets: options.insets ?? 0,
  };
  return shape;
}

function addNotes(slide, notes) {
  slide.speakerNotes.text = notes;
}

function addHeader(slide, title, page) {
  slide.background.fill = C.paper;
  rect(slide, 72, 48, 56, 5, C.teal);
  text(slide, title, 72, 67, 1136, 66, {
    size: 43,
    bold: true,
    color: C.ink,
  });
  line(slide, 72, 149, 1136, C.line, 1);
  text(slide, String(page).padStart(2, "0"), 1165, 665, 44, 24, {
    size: 16,
    color: C.mutedLight,
    align: "right",
  });
}

function addConnector(slide, from, to, fromSide = "right", toSide = "left") {
  return slide.shapes.connect(from, to, {
    kind: "straight",
    fromSide,
    toSide,
    line: { style: "solid", fill: C.teal, width: 2.5 },
    tail: { type: "arrow", width: "med", length: "med" },
  });
}

function sectionRow(slide, y, index, label, body, accent = C.teal) {
  text(slide, index, 80, y, 54, 48, {
    size: 28,
    bold: true,
    color: accent,
  });
  text(slide, label, 150, y, 190, 48, {
    size: 26,
    bold: true,
    color: C.ink,
  });
  text(slide, body, 355, y, 430, 58, {
    size: 20,
    color: C.muted,
  });
}

// 1. Cover
{
  const slide = presentation.slides.add();
  slide.background.fill = C.paper;
  const coverPath = path.join(buildDir, "assets/cover.png");
  const image = await fs.readFile(coverPath);
  const imageBytes = image.buffer.slice(
    image.byteOffset,
    image.byteOffset + image.byteLength,
  );
  slide.images.add({
    blob: imageBytes,
    contentType: "image/png",
    alt: "个人文档检索与原文核验主题插画",
    fit: "cover",
    position: { left: 0, top: 0, width: W, height: H },
  });
  rect(slide, 0, 0, 600, H, "#F8FAF7/90");
  text(slide, "开题答辩", 76, 92, 330, 46, {
    size: 28,
    bold: true,
    color: C.teal,
  });
  text(slide, "基于混合检索的\n个人知识库问答系统\n设计与实现", 76, 154, 540, 236, {
    size: 47,
    bold: true,
    color: C.ink,
  });
  rect(slide, 78, 418, 68, 5, C.coral);
  text(slide, "王荣添    软件工程    学号 2023140034731", 78, 444, 540, 36, {
    size: 20,
    color: C.ink,
  });
  text(slide, "指导教师：位亚    郑州西亚斯学院    2026年11月24日", 78, 486, 560, 34, {
    size: 18,
    color: C.muted,
  });
  addNotes(
    slide,
    "开场：本课题面向个人中文 Markdown 资料，研究如何结合关键词和语义检索找到原文依据，并让问答结果能够回查。\n依据：任务书-王荣添-2023140034731-位亚-任务书.docx；开题报告-工作记录.md。",
  );
}

// 2. Background and problem
{
  const slide = presentation.slides.add();
  addHeader(slide, "研究背景与问题", 2);
  text(slide, "对象：分散保存的个人学习笔记与项目文档，以 Markdown 为主", 82, 174, 1085, 43, {
    size: 25,
    color: C.muted,
  });

  rect(slide, 82, 252, 5, 175, C.teal);
  text(slide, "关键词检索", 108, 250, 430, 44, {
    size: 30,
    bold: true,
    color: C.teal,
  });
  text(slide, "擅长精确术语、命令和标识符", 108, 312, 455, 40, {
    size: 22,
    color: C.ink,
  });
  text(slide, "提问换了说法时，可能找不到相关原文", 108, 361, 455, 54, {
    size: 21,
    color: C.muted,
  });

  line(slide, 632, 250, 1, C.line, 178);
  rect(slide, 678, 252, 5, 175, C.coral);
  text(slide, "向量检索", 704, 250, 430, 44, {
    size: 30,
    bold: true,
    color: C.coral,
  });
  text(slide, "擅长含义相近、用词不同的问题", 704, 312, 455, 40, {
    size: 22,
    color: C.ink,
  });
  text(slide, "精确术语和稀有标识符也可能排位靠后", 704, 361, 455, 54, {
    size: 21,
    color: C.muted,
  });

  rect(slide, 72, 491, 1136, 117, C.ink);
  text(slide, "研究切入", 102, 510, 150, 32, {
    size: 19,
    bold: true,
    color: C.goldLight,
  });
  text(slide, "如何兼顾精确匹配与语义召回，并让答案能回到原文证据？", 102, 547, 1055, 42, {
    size: 27,
    bold: true,
    color: C.white,
  });
  addNotes(
    slide,
    "说明问题来源：个人资料既有术语、命令等精确词，也会出现同义表达。单一检索方式可能漏掉另一类证据，因此需要在同一语料中比较，并把回答与原文位置关联。这里是研究问题，不预设混合检索一定更优。\n依据：任务书中的研究目的与评测要求；开题报告审阅稿第一、二部分。",
  );
}

// 3. Related work and scope
{
  const slide = presentation.slides.add();
  addHeader(slide, "相关研究与课题定位", 3);
  text(slide, "研究脉络", 80, 176, 180, 35, {
    size: 20,
    bold: true,
    color: C.teal,
  });
  line(slide, 80, 217, 710, C.line, 1);
  sectionRow(slide, 232, "01", "混合检索", "孙飒等、张凯等（2026）\n讨论分块与混合检索 [1][2]", C.teal);
  line(slide, 80, 303, 710, C.line, 1);
  sectionRow(slide, 323, "02", "文档切分", "谢圣富（2026）\n研究基于语义分块的 RAG 系统 [3]", C.coral);
  line(slide, 80, 394, 710, C.line, 1);
  sectionRow(slide, 414, "03", "效果评价", "陈阳等（2026）\n研究内嵌 RAG 系统的评测方法 [4]", C.gold);

  line(slide, 830, 181, 1, C.line, 389);
  text(slide, "本课题范围", 870, 184, 300, 38, {
    size: 26,
    bold: true,
    color: C.ink,
  });
  text(slide, "个人中文 Markdown", 870, 245, 325, 40, {
    size: 24,
    bold: true,
    color: C.teal,
  });
  text(slide, "关键词、向量与 RRF 融合", 870, 301, 325, 36, {
    size: 21,
    color: C.ink,
  });
  text(slide, "比较证据召回、排序与耗时", 870, 350, 325, 52, {
    size: 21,
    color: C.muted,
  });
  text(slide, "核对回答事实与引用位置", 870, 416, 325, 44, {
    size: 21,
    color: C.muted,
  });
  rect(slide, 870, 493, 310, 4, C.coral);
  text(slide, "采用成熟的 RRF 融合方法\n开展方法应用与对照验证", 870, 513, 325, 48, {
    size: 18,
    color: C.muted,
  });
  addNotes(
    slide,
    "相关研究按主题概括，不把其他领域的实验数据外推到本课题。\n[1] 孙飒，张经伟，江卫. 面向企业知识库的层次化分块与混合检索增强生成方法设计[J]. 通信技术, 2026, 59(7): 745-754. DOI: 10.3969/j.issn.1002-0802.2026.07.002。\n[2] 张凯，满广垠，叶治荣. 基于混合RAG的铁路工程规范智能问答方法研究[J]. 中国铁路, 2026(9): 214-223. DOI: 10.19549/j.issn.1001-683x.2026.05.14.006。\n[3] 谢圣富. 基于语义分块的RAG智能问答系统设计与实现[D]. 贵州师范大学, 2026。\n[4] 陈阳，孟旭阳，陈熙. 内嵌RAG的科技文献发现系统测评方法研究[J]. 数字图书馆论坛, 2026, 22(6): 59-69. DOI: 10.3772/j.issn.1673-2286.2026.06.006。\n来源文件位于 C:\\Users\\王荣添\\Desktop\\论文；铁路论文页码已核到末页，重复副本不重复引用。",
  );
}

// 4. Objectives and research questions
{
  const slide = presentation.slides.add();
  addHeader(slide, "研究目标与关键问题", 4);
  text(slide, "目标", 84, 186, 95, 38, {
    size: 21,
    bold: true,
    color: C.teal,
  });
  text(slide, "完成可本地运行、能够回查原文依据的个人知识库问答系统。", 84, 228, 1085, 67, {
    size: 30,
    bold: true,
    color: C.ink,
  });
  line(slide, 84, 325, 1088, C.line, 1);

  text(slide, "RQ1", 84, 360, 100, 48, {
    size: 34,
    bold: true,
    color: C.teal,
  });
  text(slide, "混合检索相对单路检索，在哪些问题类型上改变了证据召回与排序？", 196, 356, 966, 68, {
    size: 25,
    color: C.ink,
  });
  line(slide, 84, 445, 1088, C.line, 1);
  text(slide, "RQ2", 84, 478, 100, 48, {
    size: 34,
    bold: true,
    color: C.coral,
  });
  text(slide, "如何验证回答引用对应实际读取片段，并在证据不足时停止断言？", 196, 474, 966, 68, {
    size: 25,
    color: C.ink,
  });
  text(slide, "预期形成：系统原型 + 同条件对照记录 + 人工核查与失败分析", 84, 583, 1088, 38, {
    size: 20,
    color: C.muted,
  });
  addNotes(
    slide,
    "课题的重点不是宣布某个检索器必然更好，而是在个人中文 Markdown 的固定语料和问题集上观察方法差异。另一个重点是将自动来源身份核验与人工语义核验分开。\n依据：任务书“研究目的与任务”和审阅稿“研究目的、拟解决问题”。",
  );
}

// 5. System architecture
{
  const slide = presentation.slides.add();
  addHeader(slide, "系统总体方案", 5);
  text(slide, "文档进入本地索引", 82, 178, 380, 35, {
    size: 20,
    bold: true,
    color: C.teal,
  });

  const nodes = [
    rect(slide, 72, 247, 150, 142, C.mist),
    rect(slide, 252, 247, 170, 142, C.tealLight),
    rect(slide, 452, 247, 210, 142, C.goldLight),
    rect(slide, 692, 247, 140, 142, C.coralLight),
    rect(slide, 862, 247, 160, 142, C.mist),
    rect(slide, 1052, 247, 156, 142, C.tealLight),
  ];
  const nodeTitles = [
    ["01", "文档读取", "Markdown 授权目录"],
    ["02", "解析与切分", "路径 / 片段 / 原文位置"],
    ["03", "双路索引", "关键词 + 本地向量"],
    ["04", "RRF 融合", "合并并去重排名"],
    ["05", "证据片段", "保留来源定位信息"],
    ["06", "问答输出", "引用回答 / 依据不足"],
  ];
  for (let i = 0; i < nodes.length; i += 1) {
    text(slide, nodeTitles[i][0], nodes[i].position.left + 14, 258, 38, 27, {
      size: 16,
      bold: true,
      color: i === 3 ? C.coral : C.teal,
    });
    text(slide, nodeTitles[i][1], nodes[i].position.left + 14, 294, nodes[i].position.width - 28, 45, {
      size: i === 1 ? 22 : 24,
      bold: true,
      color: C.ink,
      align: "center",
    });
    text(slide, nodeTitles[i][2], nodes[i].position.left + 12, 344, nodes[i].position.width - 24, 36, {
      size: 16,
      color: C.muted,
      align: "center",
    });
  }
  for (let i = 0; i < nodes.length - 1; i += 1) {
    addConnector(slide, nodes[i], nodes[i + 1]);
  }

  const query = rect(slide, 452, 447, 210, 58, C.white, {
    line: { style: "solid", fill: C.teal, width: 1.5 },
  });
  text(slide, "用户问题", 466, 456, 182, 39, {
    size: 21,
    bold: true,
    color: C.teal,
    align: "center",
  });
  slide.shapes.connect(query, nodes[2], {
    kind: "straight",
    fromSide: "top",
    toSide: "bottom",
    line: { style: "solid", fill: C.teal, width: 2 },
    tail: { type: "arrow", width: "med", length: "med" },
  });
  text(slide, "技术选型：Python 服务端、浏览器界面、本地中文嵌入模型与 Chroma 索引。", 84, 538, 1080, 36, {
    size: 20,
    color: C.ink,
  });
  text(slide, "远端模型经明确授权后参与生成，检索与来源查看可本地运行。", 84, 585, 1080, 36, {
    size: 19,
    color: C.muted,
  });
  addNotes(
    slide,
    "讲解数据流：解析 Markdown 后按段落与长度切分，保存路径、片段编号和字符范围；关键词与本地向量两路召回，由 RRF 按名次融合，再把候选证据传给回答层。远端模型需要明确授权，模型失败时保留本地检索。\n依据：任务书技术与方法要求；项目现状记录 PROJECT_CONTEXT.md、knowledge_agent.py、vector_search.py。",
  );
}

// 6. Features and access boundary
{
  const slide = presentation.slides.add();
  addHeader(slide, "主要功能与访问边界", 6);
  const leftRows = [
    ["01", "文档管理", "浏览 Markdown，切分并维护本地索引。"],
    ["02", "检索对照", "查看关键词、向量与混合检索命中片段。"],
    ["03", "依据问答", "授权后生成回答，引用可回查到原文位置。"],
    ["04", "失败处理", "证据不足时提示；模型不可用时退回本地检索。"],
  ];
  for (let i = 0; i < leftRows.length; i += 1) {
    const y = 188 + i * 102;
    text(slide, leftRows[i][0], 80, y, 58, 42, {
      size: 26,
      bold: true,
      color: i === 3 ? C.coral : C.teal,
    });
    text(slide, leftRows[i][1], 150, y, 175, 42, {
      size: 25,
      bold: true,
      color: C.ink,
    });
    text(slide, leftRows[i][2], 342, y, 470, 52, {
      size: 20,
      color: C.muted,
    });
    if (i < leftRows.length - 1) line(slide, 80, y + 70, 730, C.line, 1);
  }

  line(slide, 855, 184, 1, C.line, 422);
  text(slide, "访问边界", 895, 190, 270, 42, {
    size: 27,
    bold: true,
    color: C.ink,
  });
  rect(slide, 895, 246, 52, 4, C.coral);
  text(slide, "只读", 895, 268, 90, 38, {
    size: 22,
    bold: true,
    color: C.coral,
  });
  text(slide, "限于用户指定目录", 895, 309, 292, 38, {
    size: 20,
    color: C.muted,
  });
  rect(slide, 895, 371, 52, 4, C.teal);
  text(slide, "按次授权", 895, 393, 130, 38, {
    size: 22,
    bold: true,
    color: C.teal,
  });
  text(slide, "远端模型调用前取得许可", 895, 434, 292, 38, {
    size: 20,
    color: C.muted,
  });
  rect(slide, 895, 496, 52, 4, C.gold);
  text(slide, "可回退", 895, 518, 100, 38, {
    size: 22,
    bold: true,
    color: C.gold,
  });
  text(slide, "模型失败不阻断本地检索", 895, 559, 292, 38, {
    size: 20,
    color: C.muted,
  });
  addNotes(
    slide,
    "功能演示顺序建议：先浏览文档，再切换检索方式，最后演示引用回查与证据不足问题。权限边界是设计要求，不宣称系统能识别所有隐私信息；仅按已有规则处理可识别格式。\n依据：任务书访问要求；开题报告工作记录；项目 PROJECT_CONTEXT.md 的现有边界说明。",
  );
}

// 7. Technical route
{
  const slide = presentation.slides.add();
  addHeader(slide, "研究技术路线", 7);
  const steps = [
    ["01", "资料与问题集", "确定授权语料\n按问题类型标注证据", C.teal],
    ["02", "文档处理", "Markdown 切分\n保留来源与字符位置", C.coral],
    ["03", "检索实现", "关键词 / 本地向量\nRRF 融合候选", C.gold],
    ["04", "同条件评测", "固定配置与 Top-5\n比较排序和耗时", C.teal],
    ["05", "回答核查", "核对事实与引用\n整理失败案例", C.coral],
  ];
  const x0 = 78;
  const stepW = 196;
  const gap = 42;
  const stepShapes = [];
  for (let i = 0; i < steps.length; i += 1) {
    const x = x0 + i * (stepW + gap);
    const node = rect(slide, x, 263, stepW, 8, steps[i][3]);
    stepShapes.push(node);
    text(slide, steps[i][0], x, 207, 50, 34, {
      size: 22,
      bold: true,
      color: steps[i][3],
    });
    text(slide, steps[i][1], x, 292, stepW, 43, {
      size: 23,
      bold: true,
      color: C.ink,
    });
    text(slide, steps[i][2], x, 351, stepW, 86, {
      size: 19,
      color: C.muted,
    });
    if (i < steps.length - 1) {
      const connector = slide.shapes.add({
        geometry: "connector",
        kind: "straight",
        position: { left: x + stepW + 7, top: 267, width: gap - 14, height: 0 },
        line: { style: "solid", fill: C.line, width: 2 },
        tail: { type: "arrow", width: "sm", length: "sm" },
      });
      connector.bringToFront();
    }
  }
  line(slide, 78, 471, 1124, C.line, 1);
  text(slide, "实验原则", 80, 499, 135, 35, {
    size: 21,
    bold: true,
    color: C.teal,
  });
  text(slide, "冻结语料、切分、问题集和输出数量；先完成检索评测，再单独检查答案与引用。", 226, 494, 950, 56, {
    size: 21,
    color: C.ink,
  });
  rect(slide, 78, 581, 1124, 42, C.ink);
  text(slide, "RRF 作为成熟融合方法使用，实验结论以实际结果为准。", 98, 585, 1080, 32, {
    size: 18,
    color: C.white,
    align: "center",
  });
  addNotes(
    slide,
    "技术路线按先固定实验对象、再实现和评测、最后人工核查的顺序推进。对开发回归集与独立验收集分开管理，避免把参数调优数据当作泛化证据。\n依据：任务书原始资料及测试要求；开题报告审阅稿研究方法部分。",
  );
}

// 8. Evaluation plan
{
  const slide = presentation.slides.add();
  addHeader(slide, "实验设计与评价指标", 8);
  text(slide, "拟比较的检索方式", 80, 177, 340, 36, {
    size: 22,
    bold: true,
    color: C.teal,
  });
  text(slide, "正式实验结果待测", 770, 177, 410, 36, {
    size: 19,
    bold: true,
    color: C.coral,
    align: "right",
  });

  const table = slide.tables.add({
    rows: 4,
    columns: 3,
    left: 80,
    top: 230,
    width: 1120,
    height: 246,
    columnWidths: [220, 390, 510],
    values: [
      ["方案", "检索方法", "比较目的"],
      ["关键词", "中文词项匹配", "观察术语、命令等字面查询表现"],
      ["向量", "本地中文文本嵌入", "观察同义改写与语义查询表现"],
      ["混合", "关键词与向量排名经 RRF 融合", "检验互补效果、排名变化与耗时"],
    ],
  });
  table.borders.assign({ style: "solid", fill: C.line, width: 1 });
  table.cells.block({ row: 0, column: 0, rowCount: 4, columnCount: 3 }).assign({
    textStyle: { fontSize: 21, typeface: FONT, color: C.ink },
    margins: { left: 16, right: 14, top: 8, bottom: 8 },
    anchor: "middle",
  });
  table.cells.block({ row: 0, column: 0, rowCount: 1, columnCount: 3 }).assign({
    fill: C.ink,
    textStyle: { fontSize: 20, typeface: FONT, color: C.white, bold: true },
  });
  table.cells.block({ row: 1, column: 0, rowCount: 1, columnCount: 3 }).fill = C.white;
  table.cells.block({ row: 2, column: 0, rowCount: 1, columnCount: 3 }).fill = C.mist;
  table.cells.block({ row: 3, column: 0, rowCount: 1, columnCount: 3 }).fill = C.white;
  for (let i = 0; i < 4; i += 1) table.rows[i].height = i === 0 ? 54 : 64;

  text(slide, "固定条件", 82, 505, 130, 32, {
    size: 19,
    bold: true,
    color: C.teal,
  });
  text(slide, "同一语料、切分规则、问题集、Top-5 与运行环境", 214, 503, 960, 34, {
    size: 19,
    color: C.ink,
  });
  text(slide, "指标", 82, 550, 130, 32, {
    size: 19,
    bold: true,
    color: C.coral,
  });
  text(slide, "Recall@5、MRR@5、无答案误命中率、检索耗时", 214, 548, 960, 34, {
    size: 19,
    color: C.ink,
  });
  text(slide, "人工核查：回答事实是否有原文支持，引用位置是否正确。", 82, 600, 1080, 32, {
    size: 19,
    color: C.muted,
  });
  addNotes(
    slide,
    "问题集计划覆盖精确术语、同义改写、多片段证据和无答案问题。检索部分以 Recall@5、MRR@5、无答案误命中率和耗时作为拟采用指标；多片段题另检查必要证据是否找全。答案质量与引用支持由人工检查。当前没有正式论文实验测量结果。\n依据：任务书“设计技术要求”及“原始资料（数据）”；开题报告审阅稿研究方法部分。",
  );
}

// 9. Feasibility, risks, and deliverables
{
  const slide = presentation.slides.add();
  addHeader(slide, "可行性、风险与预期成果", 9);
  text(slide, "前期基础", 80, 184, 200, 38, {
    size: 23,
    bold: true,
    color: C.teal,
  });
  text(slide, "已有原型覆盖 Markdown 读取与切分、关键词 / 向量 / 混合检索、网页问答和来源定位。", 80, 228, 1094, 54, {
    size: 22,
    color: C.ink,
  });
  text(slide, "开发回归数据来自合成示例，不能代替独立验收和正式实验。", 80, 286, 1094, 40, {
    size: 19,
    color: C.coral,
  });
  line(slide, 80, 347, 1110, C.line, 1);

  const risks = [
    ["风险", "开发集调参后高估效果", "措施", "冻结配置，另设独立验收题", C.coral],
    ["风险", "回答有引用但语义不被支持", "措施", "自动核来源身份，再人工核事实", C.teal],
    ["风险", "远端模型波动或不可用", "措施", "将本地检索与生成解耦", C.gold],
  ];
  for (let i = 0; i < risks.length; i += 1) {
    const y = 365 + i * 62;
    text(slide, risks[i][0], 82, y, 66, 32, {
      size: 17,
      bold: true,
      color: risks[i][4],
    });
    text(slide, risks[i][1], 150, y, 325, 34, {
      size: 20,
      color: C.ink,
    });
    text(slide, risks[i][2], 516, y, 66, 32, {
      size: 17,
      bold: true,
      color: C.teal,
    });
    text(slide, risks[i][3], 584, y, 560, 34, {
      size: 20,
      color: C.ink,
    });
  }

  rect(slide, 80, 570, 1110, 56, C.ink);
  text(slide, "预期成果  系统与源代码  /  运行说明  /  评测记录  /  毕业论文", 104, 578, 1065, 39, {
    size: 20,
    bold: true,
    color: C.white,
    align: "center",
  });
  addNotes(
    slide,
    "前期原型是可行性基础，但已有数据多是开发回归样例，部分问题曾用于改进系统，因此不能作为最终独立评测。课题仍需执行固定实验、独立验收和人工审查。预期成果按任务书准备代码、配置说明、测试记录和论文。\n依据：PROJECT_CONTEXT.md（截至 2026-10-18 的实现与评测边界）、任务书成果提交要求。",
  );
}

// 10. Schedule and close
{
  const slide = presentation.slides.add();
  addHeader(slide, "进度安排与预期交付", 10);
  text(slide, "当前阶段：查阅资料、完善开题报告并参加开题答辩（至 2026年11月29日）", 80, 176, 1110, 42, {
    size: 20,
    bold: true,
    color: C.coral,
  });

  const phases = [
    ["01", "2026.10.19 至 11.29", "确定课题与范围\n整理资料，完成开题", C.coral],
    ["02", "2026.11.30 至\n2027.02.14", "细化需求和访问边界\n完成架构、模块设计", C.teal],
    ["03", "2027.02.15 至 04.04", "完善交互与评测准备\n三种检索对照、独立验收", C.gold],
    ["04", "2027.04.05 至 05.16", "论文初稿、修改与定稿\n整理代码，准备答辩演示", C.teal],
  ];
  const startX = 80;
  const colW = 264;
  const colGap = 24;
  for (let i = 0; i < phases.length; i += 1) {
    const x = startX + i * (colW + colGap);
    rect(slide, x, 255, colW, 6, phases[i][3]);
    text(slide, phases[i][0], x, 280, 46, 38, {
      size: 24,
      bold: true,
      color: phases[i][3],
    });
    text(slide, phases[i][1], x, 327, colW, 50, {
      size: 18,
      bold: true,
      color: C.ink,
    });
    text(slide, phases[i][2], x, 391, colW, 76, {
      size: 19,
      color: C.muted,
    });
    if (i < phases.length - 1) line(slide, x + colW + 11, 280, 1, C.line, 194);
  }
  line(slide, 80, 500, 1112, C.line, 1);
  text(slide, "阶段成果", 80, 523, 120, 34, {
    size: 20,
    bold: true,
    color: C.teal,
  });
  text(slide, "可运行原型、同条件评测记录、独立验收与失败案例分析、毕业论文及答辩演示。", 210, 518, 982, 50, {
    size: 20,
    color: C.ink,
  });
  text(slide, "请各位老师批评指正", 80, 592, 1110, 38, {
    size: 22,
    bold: true,
    color: C.coral,
    align: "center",
  });
  addNotes(
    slide,
    "时间安排按任务书汇总为四段，具体阶段如下：\n1. 2026年10月19日—10月25日：沟通任务要求，确定课题，梳理已有原型和资料范围。\n2. 2026年10月26日—11月29日：查阅混合检索、RAG 与引用核验资料，完成开题报告和开题答辩。当前日期为 2026年11月24日，此阶段仍在进行。\n3. 2026年11月30日—2027年1月6日：细化功能和访问边界，确定评测口径与验收题方案。\n4. 2027年1月7日—2月14日：整理文档处理、向量索引与融合方案，完成架构、模块和接口设计。\n5. 2027年2月15日—3月7日：完善网页交互、来源定位与资料不足提示，固化语料、切分规则和实验记录。\n6. 2027年3月8日—3月21日：完成必要功能与离线回归，开展三种检索方式同条件评测。\n7. 2027年3月22日—4月4日：功能测试、独立验收、失败分析及回答引用人工核查。\n8. 2027年4月5日—4月25日：完成论文初稿并修改，整理实验分析，准备预答辩。\n9. 2027年4月26日—5月16日：完成论文定稿、代码与运行说明，准备演示和答辩。\n依据：任务书-王荣添-2023140034731-位亚-任务书.docx。",
  );
}

await fs.mkdir(renderDir, { recursive: true });
await fs.mkdir(path.dirname(finalPath), { recursive: true });
const draft = await PresentationFile.exportPptx(presentation);
await draft.save(candidatePath);

for (const [index, slide] of presentation.slides.items.entries()) {
  const png = await presentation.export({ slide, format: "png", scale: 1 });
  const bytes = new Uint8Array(await png.arrayBuffer());
  const fileName = `slide-${String(index + 1).padStart(2, "0")}.png`;
  await fs.writeFile(path.join(renderDir, fileName), bytes);
}

const { finalizePresentation } = await import(
  pathToFileURL(path.join(skillDir, "container_tools/artifact_tool_utils.mjs")).href,
);
const finalizerDir = path.join(buildDir, "finalizer");
await fs.mkdir(finalizerDir, { recursive: true });
const validation = await finalizePresentation({
  workspaceDir,
  candidatePath,
  finalPath,
  pythonExecutable,
  integrityValidatorPath: path.join(
    skillDir,
    "container_tools/inspect_presentation_package_integrity.py",
  ),
  layoutValidatorPath: path.join(
    skillDir,
    "container_tools/inspect_presentation_layout_geometry.py",
  ),
  layoutArgs: [
    "--expected-slide-size-emu",
    "12192000,6858000",
    "--validate-bullet-geometry",
    "--validate-heading-fit",
    "--require-native-table-slide",
    "8",
  ],
  explicitTotalSlideCount: 10,
  requiredNativeTableOwnerSlides: [8],
  requiredNativeChartOwnerSlides: [],
  fontPolicy: { basis: "design", families: [FONT] },
  verifyArtifactToolImport: true,
  receiptPath: path.join(finalizerDir, "validation-v2.json"),
});

console.log(
  JSON.stringify(
    {
      finalPath,
      slideCount: presentation.slides.items.length,
      validation,
    },
    null,
    2,
  ),
);
