// The exit criteria of Phases 6 and 7, in a real browser.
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
  await chrome.waitFor(`document.querySelector("#check-all")`);
  await click("#check-all");
  await chrome.waitFor(`document.querySelector("#outcome, #checked .error")`, 60);
  return text("#checked");
}

/** Plant a bug the way a visitor does: the big button plants B04, and the list under it has the others. */
async function pickBug(id) {
  const listed = `[...document.querySelectorAll(".others button")].find((b) => b.innerText.startsWith("${id} "))`;
  if (!(await chrome.evaluate(`Boolean(${listed})`))) {
    await chrome.waitFor(`document.querySelector("#check-all")`); // the page is complete
    await click("#break");
    await chrome.waitFor(listed);
  }
  await chrome.evaluate(`${listed}.click()`);
  return chrome.waitFor(`(document.querySelector("#hunt .error") || document.querySelector("#hunt strong")?.innerText.startsWith("${id}")) && document.querySelector("#hunt").innerText`);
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

  console.log("\n== every section opens, without an error, and the page never scrolls sideways");
  for (const width of [1440, 768, 375]) {
    await chrome.resize(width, width === 375 ? 812 : 900);
    await chrome.open(url);
    for (const [section, ready] of [["pipeline", ".diagram canvas"], ["waveforms", ".waves canvas"], ["coverage", ".source"], ["results", "#results details"], ["check", "#check-all"]]) {
      await chrome.waitFor(`document.querySelector("${ready}")`);
      console.log(`${width} px, ${section}: ${await text(`#${section} h2`)}`);
    }
    await chrome.waitFor(`document.querySelector("output").innerText === "cycle 23 of 23"`); // it plays once, and stops at the end
    await chrome.screenshot(join(SHOTS, `first_${width}.png`));

    // One click: the CPU breaks, and the diagram stops where the scoreboard catches it.
    await click("#break");
    const caught = await chrome.waitFor(`document.querySelector("#hunt .verdict")?.innerText`);
    await chrome.screenshot(join(SHOTS, `caught_${width}.png`));
    assert.equal(await text(".caption"), "Cycle 15: caught. It stored 65536. The correct value is 7.");
    assert.equal(await text("#hint"), "We removed a safety pause, so one instruction reads a value before it's ready.");
    assert.match(caught, /B04 caught.*acts in cycle 12: sw a4, 4\(s0\) should wait.*catches B04 in cycle 15.*mem_wdata\s+0x00000007\s+0x00010000.*module\s+hazard_unit.*ex_rd == id_rs1;/s);
    assert.equal(await chrome.evaluate(`document.querySelectorAll(".others button").length`), 14);
    if (width === 375) {
      // The arrow keys scroll a wide panel that has the focus, and move the cursor everywhere else.
      const press = async (selector) => {
        await chrome.evaluate(`document.querySelector("${selector}").focus()`);
        await chrome.key("ArrowRight", 39);
        await new Promise((r) => setTimeout(r, 400));
        return [await text("output"), await chrome.evaluate(`document.querySelector(".heat .scroll").scrollLeft > 0`)];
      };
      assert.deepEqual(await press(".heat .scroll"), ["cycle 15 of 21", true]);
      assert.deepEqual(await press("#break"), ["cycle 16 of 21", true]);
    }
    assert.equal(await chrome.evaluate(`document.documentElement.scrollWidth - document.documentElement.clientWidth`), 0);
  }
  console.log(await text(".caption"));
  assert((await (await fetch(`${url}licenses.txt`)).text()).includes("Verilator runtime"));
  assert.equal((await (await fetch(`${url}licenses.txt`)).text()).match(/SIL OPEN FONT LICENSE Version 1.1/g)?.length, 2);
  assert.deepEqual(chrome.takeProblems(), []);

  assert((await text("main")).includes("7 of 10 by the whole-core tests on the first run"));
  console.log("\n== every bug, planted with its own button");
  // Both first runs stay in view: the blind bugs that slipped through, and the second round.
  for (const score of ["10 blind bugs\t7 of 10 by the whole-core tests on the first run", "Second round, 10 new bugs\t10 of 10 by the whole-core tests on the first run"])
    assert((await text("#results")).includes(score), score);
  const { bugs } = await (await fetch(`${url}data/results.json`)).json();
  await chrome.resize(1440, 900);
  await chrome.open(url);
  for (const { id, file } of bugs) {
    const said = await pickBug(id);
    const [, program, cycle] = outcome.match(new RegExp(`^${id} caught by (\\w+), cycle (\\d+)`, "m"));
    assert(said.includes(`The program ${program} exposed it`) && said.includes(`catches ${id} in cycle ${cycle},`), said);
    assert(said.includes(`module ${file.match(/(\w+)\.sv$/)[1]}`) && (await text(".caption")).startsWith(`Cycle ${cycle}: caught.`));
    console.log(`${id}: ${await text("#hint")} ${await text(".caption")}`);
  }
  assert.deepEqual(chrome.takeProblems(), []);

  for (const id of ["X01", "X04", "X06"]) {
    await chrome.open(url);
    console.log(`\n${(await pickBug(id)).split("\n")[0]}`);
    const history = await chrome.evaluate(`[...document.querySelectorAll("#hunt tbody tr")].map((r) => r.innerText.replaceAll("\\t", " | ")).filter((r) => /tests/.test(r)).join("\\n")`);
    console.log(history);
    assert.match(history, /Original whole-core tests .*Missed it/);
    assert.match(history, /Block tests .*Caught it/);
    assert.match(history, /Whole-core tests after the fixes .*Caught it/);
  }

  if (!liveUrl) {
    console.log("\n== a core is only downloaded when it is picked");
    requests = [];
    const wasm = () => requests.filter((r) => r.endsWith(".wasm")).map((r) => r.split("/").pop());
    await chrome.open(url);
    await chrome.waitFor(`document.querySelector("#check-all")`);
    assert.deepEqual(wasm(), ["clean.wasm"]);
    assert.match(await pickBug("B05"), /B05 caught/);
    assert.deepEqual(wasm(), ["clean.wasm", "B04.wasm", "B05.wasm"]);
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
      console.log(`after a retry: ${(await chrome.waitFor(`!document.querySelector("#hunt .error") && document.querySelector("#hunt .verdict") && document.querySelector("#hunt").innerText`)).split("\n")[0]}\n`);
    }
    broken.add("/pipeproof/data/results.json");
    await chrome.open(url);
    assert.match(await chrome.waitFor(`document.querySelector("#results .error")?.innerText`), /Could not load the results/);
    assert.match(await text(".caption"), /^Cycle \d+: /); // the CPU still runs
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
