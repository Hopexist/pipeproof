// Checks the diagram's model of the pipeline against the real RTL: every program, on every core.
// Run it after 'make wasm site-data': node web/test/timeline.mjs
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { firstDifference, loadCore, runProgram, trace } from "../src/core.ts";
import { BROKE, inWords } from "../src/plain.ts";
import { caption, firstEffect, lastCycle, timeline } from "../src/timeline.ts";

const PUBLIC = new URL("../public/", import.meta.url);
const read = (name) => JSON.parse(readFileSync(new URL(`data/${name}.json`, PUBLIC), "utf8"));
const { fields, programs } = read("programs");
const { bugs } = read("results");
const names = readdirSync(new URL("wasm/", PUBLIC)).filter((f) => f.endsWith(".mjs")).map((f) => f.slice(0, -4));
assert.deepEqual(names.sort(), ["clean", ...bugs.map((b) => b.id)].sort());
const cores = Object.fromEntries(await Promise.all(names.map(async (name) => [name, await loadCore(new URL(`wasm/${name}.mjs`, PUBLIC).href)])));
const catchOf = (cycles, program) => {
  const retired = trace(cycles, fields);
  const difference = firstDifference(retired.map((r) => r.slice(1)), program.golden, fields);
  return difference && { cycle: retired[difference.index]?.[0] ?? null, difference };
};

// Every valid stage of every cycle is in the diagram exactly once, with the PC that the RTL shows.
let cells = 0;
for (const name of names) {
  for (const program of programs) {
    const cycles = runProgram(cores[name], program.words);
    const drawn = new Map();
    for (const row of timeline(cycles)) {
      row.cells.forEach((cell, i) => {
        const key = `${cell.cycle} ${cell.stage}`;
        assert(!drawn.has(key), `${name} ${program.name}: two instructions in ${key}`);
        drawn.set(key, row.pc);
        if (i) assert.equal(cell.cycle, row.cells[i - 1].cycle + 1, "an instruction never skips a cycle");
      });
    }
    cycles.forEach((c, i) => {
      const stages = [[!c.halted, c.if_pc], [c.id_valid, c.id_pc], [c.ex_valid, c.ex_pc], [c.mem_valid, c.mem_pc], [c.retire_valid, c.pc]];
      stages.forEach(([valid, pc], stage) => assert.equal(drawn.get(`${i} ${stage}`), valid ? pc : undefined, `${name} ${program.name} cycle ${i + 1} stage ${stage}`));
      const text = caption(cycles, i, program);
      assert(text.startsWith(`Cycle ${i + 1}: `) && text.length <= 140 && !/undefined|NaN/.test(text), `${name} ${program.name}: ${text}`);
    });
    cells += drawn.size;
  }
}
console.log(`${cells} cells match the RTL: ${programs.length} programs on ${names.length} cores`);

// The run that the site opens with.
const load_use = programs.find((p) => p.name === "cpi_load_use");
const clean = runProgram(cores.clean, load_use.words);
assert.equal(lastCycle(clean), 22); // cycle 23, as the native trace says
const rows = timeline(clean);
const held = rows.flatMap((r) => r.cells.filter((c) => c.held && c.stage === 1).map((c) => c.cycle + 1));
assert.deepEqual(held, [6, 12, 16]);
assert.equal(caption(clean, 5, load_use), "Cycle 6: `addi a1, a0, 1` waits one cycle for `lw a0, 0(s0)` to finish loading.");
// A stall puts an empty slot into EX, which is not a flush. Only the three fetches behind the ecall are thrown away.
assert.deepEqual(rows.filter((r) => r.dropped).map((r) => r.pc), [0x40, 0x44, 0x48]);

// "Break this CPU": where the stall is missing, and where the scoreboard sees the wrong value.
const b04 = runProgram(cores.B04, load_use.words);
const effect = firstEffect(clean, b04, load_use);
assert.deepEqual(effect, { cycle: 11, signal: "stall_if_id", expected: 1, actual: 0 });
assert.equal(caption(b04, 12, load_use), "Cycle 13: `sw a4, 4(s0)` takes a4 from `lw a4, 0(s0)`, which has not loaded it yet.");
const caught = catchOf(b04, load_use);
assert.equal(caught.cycle, 15);
assert.deepEqual(caught.difference.wrong, ["mem_wdata"]);
const wdata = fields.indexOf("mem_wdata");
assert.deepEqual([caught.difference.expected[wdata], caught.difference.actual[wdata]], [7, 0x10000]);
console.log("B04 on cpi_load_use: stall missing in cycle 12, caught in cycle 15, mem_wdata 0x00000007 expected, 0x00010000 actual");

// The text after a catch is for readers who are not engineers: what broke, and the values of the real run without hex or signal names.
assert.deepEqual(Object.keys(BROKE).sort(), bugs.map((b) => b.id).sort());
assert.equal(inWords(caught.difference, fields, load_use).text, "It stored 65536. The correct value is 7.");

// Each bug shows an effect at or before the cycle in which it is caught.
for (const { id } of bugs) {
  const program = programs.find((p) => catchOf(runProgram(cores[id], p.words), p));
  const cycles = runProgram(cores[id], program.words);
  const { cycle, difference } = catchOf(cycles, program);
  const { text, short } = inWords(difference, fields, program);
  for (const plain of [BROKE[id], text, short]) assert(plain && plain.length <= 125 && !/0x|undefined|NaN|_|\b(EX|MEM|WB|ID|rs[12]|rd)\b/.test(plain), `${id}: ${plain}`);
  const first = firstEffect(runProgram(cores.clean, program.words), cycles, program);
  assert(first && first.cycle + 1 <= (cycle ?? cycles.length), id);
  console.log(`${id} ${program.name}: ${first.signal} is wrong from cycle ${first.cycle + 1}, caught in cycle ${cycle ?? "none"}\n    ${BROKE[id]}\n    ${text} [${short}]`);
}
// A bug can act without a wrong result. The site then must not say that the program never meets it.
const quiet = bugs.flatMap(({ id }) => programs.filter((p) => {
  const cycles = runProgram(cores[id], p.words);
  return !catchOf(cycles, p) && firstEffect(runProgram(cores.clean, p.words), cycles, p);
}).map((p) => `${id} ${p.name}`));
console.log(`${quiet.length} pairs of bug and program where the bug acts and nothing goes wrong, such as ${quiet[0]}`);
console.log("timeline test passed");
