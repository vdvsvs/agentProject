import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

const artifactPath =
  "C:/Users/王荣添/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs";
const { FileBlob, PresentationFile } = await import(pathToFileURL(artifactPath).href);
const finalPath =
  "E:/agentProject/output/proposal_defense_20261124/开题答辩-王荣添-答辩稿.pptx";
const renderDir = "E:/agentProject/.tmp/proposal-defense/final-rendered";
await fs.mkdir(renderDir, { recursive: true });
const deck = await PresentationFile.importPptx(await FileBlob.load(finalPath));
for (const [index, slide] of deck.slides.items.entries()) {
  const blob = await deck.export({ slide, format: "png", scale: 1 });
  const fileName = `slide-${String(index + 1).padStart(2, "0")}.png`;
  await fs.writeFile(path.join(renderDir, fileName), new Uint8Array(await blob.arrayBuffer()));
}
console.log(JSON.stringify({ finalPath, renderedSlideCount: deck.slides.items.length }));
