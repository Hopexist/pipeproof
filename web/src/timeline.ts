// Turns the signals of a run into what the diagram shows. It only reads signals: it does not know how the CPU should behave.
import type { Cycle } from "./core";
import type { Program } from "./data";

export const STAGES = ["IF", "ID", "EX", "MEM", "WB"];
const SOURCE = [0, 3, 4]; // fwd_sel_e in rtl/rv32_pkg.sv: from the registers, from MEM, from WB
const ABI = ["zero", "ra", "sp", "gp", "tp", "t0", "t1", "t2", "s0", "s1", "a0", "a1", "a2", "a3", "a4", "a5", "a6", "a7", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10", "s11", "t3", "t4", "t5", "t6"];

export interface Cell {
  cycle: number; // from 0
  stage: number;
  held: boolean; // a stall keeps it here for the next cycle too
}

/** One instruction on its way through the pipeline. A loop gives a row for each time round. */
export interface Row {
  pc: number;
  cells: Cell[];
  dropped: boolean; // it left the pipeline before WB
}

/** The PC in each stage, or null where the stage is empty. */
export const stagesOf = (c: Cycle) => [c.halted ? null : c.if_pc, c.id_valid ? c.id_pc : null, c.ex_valid ? c.ex_pc : null, c.mem_valid ? c.mem_pc : null, c.retire_valid ? c.pc : null];

export function timeline(cycles: Cycle[]): Row[] {
  const rows: Row[] = [];
  let before: (Row | null)[] = [null, null, null, null, null];
  cycles.forEach((c, cycle) => {
    const waited = cycle > 0 && cycles[cycle - 1].stall_if_id;
    const now = stagesOf(c).map((pc, stage) => {
      if (pc === null) return null;
      let row = stage < 2 && waited ? before[stage] : stage ? before[stage - 1] : null;
      if (row?.pc !== pc) rows.push((row = { pc, cells: [], dropped: false })); // a new fetch, or a broken core that jumps
      row.cells.push({ cycle, stage, held: stage < 2 && c.stall_if_id === 1 });
      return row;
    });
    for (const row of before.slice(0, 4)) if (row && !now.includes(row)) row.dropped = true;
    before = now;
  });
  return rows;
}

/** The last cycle worth showing: when the last instruction retires. A run goes on for a few cycles after it. */
export const lastCycle = (cycles: Cycle[]) => cycles.reduce((last, c, i) => (c.retire_valid ? i : last), 0);

export interface Forward {
  register: string;
  stage: number; // where EX takes it from
}

export function forwards(c: Cycle, program: Program): Forward[] {
  const index = Math.floor(c.ex_pc / 4);
  if (!c.ex_valid || !(index in program.words)) return [];
  return [0, 1].flatMap((operand) => {
    const stage = SOURCE[c[`ex_fwd_rs${operand + 1}`]];
    return stage && program.reads[index] & (1 << operand) ? [{ register: ABI[(program.words[index] >>> (15 + 5 * operand)) & 31], stage }] : [];
  });
}

export const nameOf = (pc: number, program: Program) => program.asm[pc / 4] ?? `0x${pc.toString(16)} (no code)`;

const LOAD = 0x03; // the opcode of every load
const short = (value: number) => `\`0x${value.toString(16)}\``;
const plural = (count: number, one: string) => `${["no", "one", "two", "three"][count] ?? count} ${one}${count === 1 ? "" : "s"}`;

/** What happens in a cycle, in one line. Text between backticks is code. */
export function caption(cycles: Cycle[], cycle: number, program: Program): string {
  return `Cycle ${cycle + 1}: ${event(cycles, cycle, program)}.`;
}

function event(cycles: Cycle[], cycle: number, program: Program): string {
  const c = cycles[cycle];
  const name = (pc: number) => `\`${nameOf(pc, program)}\``;
  const inFlight = stagesOf(c).filter((pc) => pc !== null).length;
  if (c.retire_valid && c.trap) return `${name(c.pc)} finishes with a trap, which stops the program`;
  if (c.flush_mem) return `${name(c.mem_pc)} traps, so the instructions behind it are thrown away`;
  if (c.ex_valid && c.ex_redirect) {
    const lost = [!c.halted && c.flush_id, c.id_valid && c.flush_ex].filter(Boolean).length;
    return `${name(c.ex_pc)} jumps, so ${plural(lost, "instruction")} fetched behind it ${lost === 1 ? "is" : "are"} thrown away`;
  }
  if (c.stall_if_id) {
    let [first, end] = [cycle, cycle];
    while (cycles[first - 1]?.stall_if_id) first--;
    while (cycles[end]?.stall_if_id) end++;
    const loading = c.ex_valid && (program.words[c.ex_pc / 4] & 0x7f) === LOAD;
    return `${name(c.id_pc)} waits ${plural(end - first, "cycle")}${loading ? ` for ${name(c.ex_pc)} to finish loading` : ""}`;
  }
  const taken = forwards(c, program);
  if (taken.length) {
    const from = taken.map(({ register, stage }) => `${register} from ${name(stage === 3 ? c.mem_pc : c.pc)}`);
    const early = taken.some(({ stage }) => stage === 3) && (program.words[c.mem_pc / 4] & 0x7f) === LOAD; // only a broken core does this
    return `${name(c.ex_pc)} takes ${[...new Set(from)].join(" and ")}, ${early ? "which has not loaded it yet" : "before the registers have it"}`;
  }
  if (c.retire_valid && c.mem_wmask) return `${name(c.pc)} finishes and stores ${short(c.mem_wdata)}`;
  if (c.retire_valid && c.rd_addr) return `${name(c.pc)} finishes and writes ${short(c.rd_wdata)} to ${ABI[c.rd_addr]}`;
  if (c.retire_valid) return `${name(c.pc)} finishes`;
  if (!cycles.slice(0, cycle).some((b) => b.retire_valid)) return `the pipeline fills up, with ${plural(inFlight, "instruction")} on the way`;
  return inFlight ? "an empty slot reaches the end, so no instruction finishes" : "the CPU has stopped";
}

export interface Effect {
  cycle: number;
  signal: string;
  expected: number;
  actual: number;
}

const CONTROL = ["stall_if_id", "flush_id", "flush_ex", "flush_mem", "id_valid", "ex_valid", "mem_valid", "retire_valid", "halted"];
const RETIRED = ["pc", "insn", "next_pc", "rd_addr", "rd_wdata", "mem_addr", "mem_rmask", "mem_wmask", "mem_rdata", "mem_wdata", "trap"];

/** The first cycle in which a broken core differs from the working one. A signal counts only while its stage holds an instruction. */
export function firstEffect(clean: Cycle[], broken: Cycle[], program: Program): Effect | null {
  for (let cycle = 0; cycle < Math.min(clean.length, broken.length); cycle++) {
    const [a, b] = [clean[cycle], broken[cycle]];
    const used = program.reads[a.ex_pc / 4] ?? 0;
    const signals = [
      ...CONTROL,
      ...(a.ex_valid ? ["ex_redirect", "ex_pc", ...["ex_fwd_rs1", "ex_fwd_rs2"].filter((_, i) => used & (1 << i))] : []),
      "if_pc",
      ...(a.id_valid ? ["id_pc"] : []),
      ...(a.mem_valid ? ["mem_pc"] : []),
      ...(a.retire_valid ? RETIRED : []),
    ];
    const signal = signals.find((name) => a[name] !== b[name]);
    if (signal) return { cycle, signal, expected: a[signal], actual: b[signal] };
  }
  return null;
}
