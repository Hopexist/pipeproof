// Opens a page in headless Chrome and waits for <body data-status>. No dependencies: Chrome's own debugging protocol.
// node web/test/browser.mjs URL [screenshot.png]
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [url, screenshot] = process.argv.slice(2);
const chrome = spawn(process.env.CHROME ?? "google-chrome", [
  "--headless=new", "--no-sandbox", "--remote-debugging-port=0", "--window-size=1280,900",
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "chrome-"))}`, "about:blank",
]);
const port = await new Promise((resolve, reject) => {
  let text = "";
  chrome.stderr.on("data", (chunk) => {
    const match = (text += chunk).match(/ws:\/\/[^:]+:(\d+)/);
    if (match) resolve(match[1]);
  });
  chrome.on("error", reject);
  chrome.on("exit", () => reject(new Error(`Chrome stopped: ${text}`)));
});
const [page] = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).filter((t) => t.type === "page");
const socket = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((resolve) => (socket.onopen = resolve));
const waiting = new Map();
const problems = [];
socket.onmessage = ({ data }) => {
  const { id, result, method, params } = JSON.parse(data);
  if (id) waiting.get(id)(result);
  if (method === "Runtime.exceptionThrown") problems.push(params.exceptionDetails.exception?.description ?? params.exceptionDetails.text);
  if (method === "Log.entryAdded" && params.entry.level === "error") problems.push(`${params.entry.text} ${params.entry.url ?? ""}`);
};
let next = 0;
const send = (method, params = {}) =>
  new Promise((resolve) => {
    waiting.set(++next, resolve);
    socket.send(JSON.stringify({ id: next, method, params }));
  });
const evaluate = async (expression) => (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result.value;

await send("Runtime.enable");
await send("Log.enable");
await send("Page.enable");
await send("Page.navigate", { url });
let status;
for (const end = Date.now() + 60_000; !status && Date.now() < end; await new Promise((r) => setTimeout(r, 100))) {
  status = await evaluate("document.body?.dataset.status");
}
console.log(await evaluate("navigator.userAgent"));
console.log(await evaluate("document.body.innerText"));
if (screenshot) writeFileSync(screenshot, Buffer.from((await send("Page.captureScreenshot")).data, "base64"));
if (problems.length) console.log("browser errors:", ...problems);
chrome.removeAllListeners("exit");
chrome.kill();
process.exit(status === "pass" && !problems.length ? 0 : 1);
