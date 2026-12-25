// The files that tools/site_data.py exports. No result on the site is typed in by hand.

export interface Program {
  name: string;
  source: string;
  words: number[];
  asm: string[];
  reads: number[]; // bit 0: uses rs1, bit 1: uses rs2
  golden: number[][];
}

export interface Bug {
  id: string;
  title: string;
  file: string;
  trigger?: string;
  patch: string;
}

interface Origin {
  run: string;
  commit: string;
}

export type Suites = Record<"random" | "directed" | "rv32ui", { where: string; by: string }>;

export interface Table extends Origin {
  caught: number;
  total: number;
  byRandom: number;
  rows: Record<string, Suites>;
}

interface Count {
  hit: number;
  total: number;
  percent: number;
}

export interface Results {
  coverage: {
    commit: string;
    total: Record<string, Count>;
    functional: {
      total: Count;
      random_only: Count;
      random_programs: number;
      excluded: Record<string, string>;
      hits: Record<string, number>;
      examples: Record<string, { testbench: string; seed: number; program: string | null }>;
    };
  };
  formal: { commit: string; runs: { target: string; proof: string; task: string; outcome: string; found: string[]; good: boolean }[] };
  bugs: Bug[];
  listed: Table;
  blindFirst: Table;
  blindAfter: Table;
  secondRound: Table;
  blockTests: Origin & { rows: Record<string, { failed: string[]; message: string }> };
}

export interface Data {
  programs: { fields: string[]; programs: Program[] };
  native: { commit: string; traces: Record<string, number[][]> };
  results: Results;
  sources: Record<string, string>;
}

const loaded = new Map<string, unknown>();

export async function load<Name extends keyof Data>(name: Name): Promise<Data[Name]> {
  if (!loaded.has(name)) {
    const response = await fetch(`${import.meta.env.BASE_URL}data/${name}.json`);
    if (!response.ok) throw new Error(`data/${name}.json: HTTP ${response.status}`);
    loaded.set(name, await response.json());
  }
  return loaded.get(name) as Data[Name];
}
