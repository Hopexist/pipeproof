// The exit criteria of Phase 6, in a real browser.
// node web/test/site.mjs            tests web/dist on its own server, which can also break files on purpose
// node web/test/site.mjs URL COMMIT tests a deployed site, once it shows that commit
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { openChrome } from "./chrome.mjs";

const [liveUrl, commit] = process.argv.slice(2);
const DIST = fileURLToPath(new URL("../dist", import.meta.url));
const SHOTS = fileURLToPath(new URL("../screenshots", import.meta.url));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm", ".json": "application/json", ".css": "text/css", ".txt": "text/plain" };

const broken = new Set(); // paths that answer 404
const replaced = new Map(); // path -> other content
let requests = [];
const server = createServer(async (request, response) => {
  const path = request.url.split("?")[0].replace(/\/$/, "/index.html");
  requests.push(path);
  try {
    if (!path.startsWith("/pipeproof/") || broken.has(path)) throw new Error("not found");
    const body = replaced.get(path) ?? (await readFile(join(DIST, path.slice("/pipeproof/".length))));
    response.writeHead(200, { "content-type": TYPES[extname(path)] ?? "application/octet-stream" }).end(body);
  } catch {
    response.writeHead(404).end("not found");
  }
});
if (!liveUrl) await new Promise((resolve) => server.listen(4173, "127.0.0.1", resolve));
const url = liveUrl ?? "http://127.0.0.1:4173/pipeproof/";

mkdirSync(SHOTS, { recursive: true });
const chrome = await openChrome();
const text = (selector) => chrome.evaluate(`document.querySelector(${JSON.stringify(selector)}).innerText`);
const click = (selector) => chrome.evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);

async function checkEverything() {
  await chrome.open(`${url}#check`);
  await chrome.waitFor(`document.querySelector("#start")`);
  await click("#start");
  await chrome.waitFor(`document.querySelector("#outcome, .error")`, 60);
  return text("#check");
}

async function pickBug(id) {
  await chrome.waitFor(`document.querySelector("#bug")`);
  await chrome.evaluate(`(() => { const s = document.querySelector("#bug"); s.value = "${id}"; s.onchange(); })()`);
  await click("#start");
  return chrome.waitFor(`document.querySelector("#hunt .error, #hunt strong") && document.querySelector("#hunt").innerText`);
}

try {
  if (commit) {
    // A deployment can take a while to reach every server.
    const shown = async () => (await fetch(`${url}data/native.json`, { cache: "no-store" })).json().then((data) => data.commit);
    for (let left = 120, found; (found = await shown().catch((error) => error.message)) !== commit; left--) {
      console.log(`waiting for commit ${commit}: ${found}`);
      assert(left, `${url} still does not show commit ${commit}`);
      await new Promise((r) => setTimeout(r, 5000));
    }
  }

  console.log(`== every program and every bug, at ${url}`);
  const outcome = await checkEverything();
  console.log(outcome);
  assert(outcome.endsWith("PASS"));
  if (commit) assert(outcome.startsWith(`commit ${commit}`));

  console.log("\n== every view opens, without an error");
  for (const [view, ready] of [["pipeline", ".stages .stage"], ["coverage", ".source"], ["hunt", "#bug"], ["results", "details"], ["check", "#start"]]) {
    await chrome.open(`${url}#${view}`);
    await chrome.waitFor(`document.querySelector("${ready}")`);
    await chrome.screenshot(join(SHOTS, `${view}.png`));
    console.log(`${view}: ${await text("h2")}`);
  }
  assert((await (await fetch(`${url}licenses.txt`)).text()).includes("Verilator runtime"));
  assert.deepEqual(chrome.takeProblems(), []);

  await chrome.open(`${url}#results`);
  await chrome.waitFor(`document.querySelector("table")`);
  assert((await text("main")).includes("7 of 10 by the whole-core tests on the first run"));
  for (const id of ["X01", "X04", "X06"]) {
    await chrome.open(`${url}#hunt`);
    console.log(`\n${(await pickBug(id)).split("\n")[0]}`);
    const history = await chrome.evaluate(`[...document.querySelectorAll("main > div:last-child tbody tr, main div div table tbody tr")].map((r) => r.innerText.replaceAll("\\t", " | ")).filter((r) => /tests/.test(r)).join("\\n")`);
    console.log(history);
    assert.match(history, /Original whole-core tests .*Missed it/);
    assert.match(history, /Block tests .*Caught it/);
    assert.match(history, /Whole-core tests after the fixes .*Caught it/);
  }

  if (!liveUrl) {
    console.log("\n== a core is only downloaded when it is picked");
    requests = [];
    const wasm = () => requests.filter((r) => r.endsWith(".wasm")).map((r) => r.split("/").pop());
    await chrome.open(`${url}#pipeline`);
    await chrome.waitFor(`document.querySelector(".stages .stage")`);
    assert.deepEqual(wasm(), ["clean.wasm"]);
    await chrome.evaluate(`location.hash = "hunt"`);
    assert.match(await pickBug("B05"), /B05 caught/);
    assert.deepEqual(wasm(), ["clean.wasm", "B05.wasm"]);
    console.log(wasm().join(", "));

    console.log("\n== a file that does not load gives a message and a retry");
    for (const [id, path] of [["B07", "wasm/B07.wasm"], ["B08", "wasm/B08.mjs"]]) {
      chrome.takeProblems();
      broken.add(`/pipeproof/${path}`);
      const message = await pickBug(id);
      console.log(message.replaceAll("\n\n", "\n"));
      assert.match(message, /Could not load .*try again/s);
      if (id === "B07") await chrome.screenshot(join(SHOTS, "failed_load.png"));
      broken.clear();
      await click("#hunt .error button");
      console.log(`after a retry: ${(await chrome.waitFor(`!document.querySelector("#hunt .error") && document.querySelector("#hunt strong") && document.querySelector("#hunt").innerText`)).split("\n")[0]}\n`);
    }
    broken.add("/pipeproof/data/results.json");
    await chrome.open(`${url}#results`);
    assert.match(await chrome.waitFor(`document.querySelector(".error")?.innerText`), /Could not load this page/);
    broken.clear();

    console.log("== one corrupted value in one native trace fails the check");
    const native = JSON.parse(await readFile(join(DIST, "data/native.json"), "utf8"));
    const { fields } = JSON.parse(await readFile(join(DIST, "data/programs.json"), "utf8"));
    native.traces.memory[7][1 + fields.indexOf("rd_wdata")] ^= 1; // each record starts with its cycle
    replaced.set("/pipeproof/data/native.json", JSON.stringify(native));
    const corrupted = await checkEverything();
    console.log(corrupted.split("\n").filter((l) => /DIFFERS|programs:|bugs caught|FAIL|PASS/.test(l)).join("\n"));
    assert.match(corrupted, /^memory +DIFFERS from the native trace at record 7: rd_wdata$/m);
    assert.equal(corrupted.match(/DIFFERS/g).length, 1);
    assert(corrupted.endsWith("FAIL"));
  }
  console.log("\nsite test passed");
} finally {
  chrome.close();
  server.close();
}
