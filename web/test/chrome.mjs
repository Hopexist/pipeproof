// Drives headless Chrome through its own debugging protocol, so that no package is needed.
import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

export async function openChrome() {
  const chrome = spawn(process.env.CHROME ?? "google-chrome", [
    "--headless=new", "--no-sandbox", "--remote-debugging-port=0", "--window-size=1280,1400",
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
  const problems = []; // uncaught errors and failed requests since the last takeProblems()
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
  for (const domain of ["Runtime", "Log", "Page"]) await send(`${domain}.enable`);

  const evaluate = async (expression) => {
    const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (exceptionDetails) throw new Error(`${expression}: ${exceptionDetails.exception?.description}`);
    return result.value;
  };
  return {
    evaluate,
    async open(url) {
      await send("Page.navigate", { url: "about:blank" });
      await send("Page.navigate", { url });
    },
    async waitFor(expression, seconds = 20) {
      for (const end = Date.now() + seconds * 1000; Date.now() < end; await new Promise((r) => setTimeout(r, 50))) {
        const value = await evaluate(`document.readyState === "complete" && (${expression})`);
        if (value) return value;
      }
      throw new Error(`waited ${seconds} s for ${expression}\n${await evaluate("document.body.innerText")}`);
    },
    resize: (width, height) => send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false }),
    async key(key, windowsVirtualKeyCode) {
      for (const type of ["rawKeyDown", "keyUp"]) await send("Input.dispatchKeyEvent", { type, key, code: key, windowsVirtualKeyCode });
    },
    async screenshot(path) {
      writeFileSync(path, Buffer.from((await send("Page.captureScreenshot")).data, "base64"));
    },
    takeProblems: () => problems.splice(0),
    close() {
      chrome.removeAllListeners("exit");
      chrome.kill();
    },
  };
}
