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
  for (let quiet = 0; quiet < QUIET && cycles.length < LIMIT; quiet++) {
    core._step();
    const start = core._read_state() / 4;
    const cycle: Cycle = {};
    names.forEach((name, i) => (cycle[name] = core.HEAPU32[start + i]));
    cycles.push(cycle);
    if (cycle.retire_valid) quiet = 0;
    if (cycle.retire_valid && cycle.trap) break;
  }
  return cycles;
}

export interface Difference {
  index: number;
  cycle: number | null; // null if the core stopped retiring
  expected: number[] | null; // null if the program should have ended
  actual: number[] | null;
  wrong: string[];
}

/** The first retired instruction that disagrees with the golden trace, or null. */
export function firstDifference(cycles: Cycle[], golden: number[][], fields: string[]): Difference | null {
  const retired = cycles.flatMap((c, i) => (c.retire_valid ? [{ cycle: i + 1, values: fields.map((f) => c[f]) }] : []));
  for (let index = 0; index < Math.max(retired.length, golden.length); index++) {
    const expected = golden[index] ?? null;
    const actual = retired[index]?.values ?? null;
    const wrong = fields.filter((_, i) => expected?.[i] !== actual?.[i]);
    if (wrong.length) return { index, cycle: retired[index]?.cycle ?? null, expected, actual, wrong };
  }
  return null;
}
