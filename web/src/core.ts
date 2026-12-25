// Drives the compiled RTL. Nothing here knows how a CPU works.

export type Cycle = Record<string, number>;

interface Module {
  HEAPU32: Uint32Array;
  UTF8ToString(pointer: number): string;
  _field_names(): number;
  _load_program(words: number): number;
  _reset(): void;
  _step(): void;
  _read_state(): number;
}

export async function loadCore(url: string): Promise<Module> {
  const { default: create } = await import(/* @vite-ignore */ url);
  return create();
}

const QUIET = 20; // cycles without a retirement before a run ends: the longest legal gap is 3
const LIMIT = 5000; // a buggy core may loop forever

/** Run a program and return every cycle, from the first fetch to the trap that ends it. */
export function runProgram(core: Module, words: number[]): Cycle[] {
  const names = core.UTF8ToString(core._field_names()).split(",").filter(Boolean);
  const pointer = core._load_program(words.length); // may move the heap, so HEAPU32 is read after it
  core.HEAPU32.set(words, pointer / 4);
  core._reset();
  const cycles: Cycle[] = [];
  let trapped = 0; // a few cycles more after the trap, when nothing else may retire
  for (let quiet = 0; quiet < QUIET && trapped < 10 && cycles.length < LIMIT; quiet++) {
    core._step();
    const start = core._read_state() / 4;
    const cycle: Cycle = {};
    names.forEach((name, i) => (cycle[name] = core.HEAPU32[start + i]));
    cycles.push(cycle);
    if (cycle.retire_valid) quiet = 0;
    if (trapped || (cycle.retire_valid && cycle.trap)) trapped++;
  }
  return cycles;
}

/** What retired: one row per instruction, starting with its cycle. The testbench saves the same rows. */
export function trace(cycles: Cycle[], fields: string[]): number[][] {
  return cycles.flatMap((c, i) => (c.retire_valid ? [[i + 1, ...fields.map((f) => c[f])]] : []));
}

export interface Difference {
  index: number;
  expected: number[] | null; // null if nothing more should have retired
  actual: number[] | null; // null if the core stopped retiring
  wrong: string[];
}

/** The first row that disagrees, or null. */
export function firstDifference(actual: number[][], expected: number[][], names: string[]): Difference | null {
  for (let index = 0; index < Math.max(actual.length, expected.length); index++) {
    const [a, e] = [actual[index] ?? null, expected[index] ?? null];
    const wrong = names.filter((_, i) => a?.[i] !== e?.[i]);
    if (wrong.length) return { index, expected: e, actual: a, wrong };
  }
  return null;
}
