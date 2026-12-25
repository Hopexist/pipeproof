// Phase 6, step 1: does the real core run in a Web Worker in a real browser?
import { firstDifference, type Cycle } from "./core";

const base = new URL(import.meta.env.BASE_URL, location.href).href;
const output = document.querySelector("pre")!;
const print = (line: string) => (output.textContent += line + "\n");
const hex = (value: number) => "0x" + value.toString(16).padStart(8, "0");

try {
  const { fields, programs } = await (await fetch(base + "data/programs.json")).json();
  const program = programs.find((p: { name: string }) => p.name === "cpi_load_use");
  const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  const { cycles, scope } = await new Promise<{ cycles: Cycle[]; scope: string }>((resolve, reject) => {
    worker.onmessage = ({ data }) => resolve(data);
    worker.onerror = (event) => reject(new Error(event.message));
    worker.postMessage({ url: base + "wasm/clean.mjs", words: program.words });
  });
  const retired = cycles.filter((c) => c.retire_valid);

  print(`page          ${location.pathname}`);
  print(`core ran in   ${scope}`);
  print(`program       ${program.name}`);
  print(`cycles        ${cycles.length}, hand count ${program.handCount.cycles}`);
  print(`retired       ${retired.length}, hand count ${program.handCount.retired}`);
  print(`stall cycles  ${cycles.flatMap((c, i) => (c.stall_if_id ? [i + 1] : [])).join(", ")} (an internal signal)`);
  const difference = firstDifference(cycles, program.golden, fields);
  print(`golden trace  ${difference ? "DIFFERS " + JSON.stringify(difference) : `all ${fields.length} fields of all ${retired.length} records match`}`);

  const broken = structuredClone(program.golden);
  broken[5][fields.indexOf("next_pc")] ^= 4;
  const caught = firstDifference(cycles, broken, fields);
  print(`corrupted     record 5 on purpose: ${caught ? `caught at record ${caught.index}, ${caught.wrong}` : "NOT CAUGHT"}`);

  print("\ncycle pc         instruction rd  value");
  cycles.forEach((c, i) => c.retire_valid && print(`${String(i + 1).padStart(5)} ${hex(c.pc)} ${hex(c.insn)}  x${String(c.rd_addr).padEnd(2)} ${hex(c.rd_wdata)}`));
  const good = !difference && caught?.index === 5 && cycles.length === program.handCount.cycles && retired.length === program.handCount.retired;
  document.body.dataset.status = good ? "pass" : "fail";
  print(`\n${good ? "PASS" : "FAIL"}`);
} catch (error) {
  print(`FAIL ${error}`);
  document.body.dataset.status = "fail";
}
