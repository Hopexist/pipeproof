import { firstDifference, trace, type Cycle, type Difference } from "./core";
import { load, type Bug, type Data, type Program, type Results, type Suites } from "./data";
import { commit, el, file, hex, link, table, type Child } from "./dom";
import { simulate } from "./simulator";

export interface Catch {
  program: Program;
  cycle: number | null;
  difference: Difference;
}

/** The first instruction of a run that disagrees with the golden trace, or null. */
export function compare(cycles: Cycle[], program: Program, fields: string[]): Catch | null {
  const retired = trace(cycles, fields);
  const difference = firstDifference(retired.map((r) => r.slice(1)), program.golden, fields);
  return difference && { program, cycle: retired[difference.index]?.[0] ?? null, difference };
}

/** Run the bundled programs in order, and stop at the first instruction that disagrees with the golden trace. */
export async function hunt(core: string, { fields, programs }: Data["programs"], each: (program: Program, wrong: boolean) => void = () => {}): Promise<Catch | null> {
  for (const program of programs) {
    const found = compare(await simulate(core, program.words), program, fields);
    each(program, Boolean(found));
    if (found) return found;
  }
  return null;
}

const missed = (suites: Suites) => Object.values(suites).every((s) => s.where === "SURVIVED");
const catches = (suites: Suites) => Object.entries(suites).filter(([, s]) => s.where !== "SURVIVED").map(([suite, s]) => `${suite}: ${s.where}`).join("; ");

function history(bug: Bug, results: Results) {
  const { blindFirst, blindAfter, blockTests } = results;
  if (!(bug.id in blockTests.rows)) return null;
  const { failed, message } = blockTests.rows[bug.id];
  return el("div", {},
    el("h3", {}, `How the tests did on ${bug.id}`),
    table(
      ["Tests", "Result", "Recorded in"],
      [
        ["Original whole-core tests (random, directed, rv32ui)", missed(blindFirst.rows[bug.id]) ? "Missed it" : `Caught it: ${catches(blindFirst.rows[bug.id])}`, el("span", {}, file("bugs/blind/first_run.txt"), ", commit ", commit(blindFirst.commit))],
        ["Block tests", el("span", {}, `Caught it: the ${failed.join(", ")} test. `, el("code", {}, message)), el("span", {}, file("bugs/blind/block_tests.txt"), ", commit ", commit(blockTests.commit))],
        ["Whole-core tests after the fixes", missed(blindAfter.rows[bug.id]) ? "Missed it" : `Caught it: ${catches(blindAfter.rows[bug.id])}`, el("span", {}, file("bugs/blind/after_fix.txt"), ", commit ", commit(blindAfter.commit))],
      ],
    ),
  );
}

/** The lines that a patch takes out and puts in. */
function change(patch: string) {
  const lines = patch.split("\n").filter((line) => /^[-+](?![-+])/.test(line));
  const indent = Math.min(...lines.map((line) => line.slice(1).search(/\S|$/)));
  return el("pre", { className: "change", tabIndex: 0 }, ...lines.map((line) => el(line[0] === "-" ? "del" : "ins", {}, `${line[0]} ${line.slice(1 + indent)}`)));
}

/** What the scoreboard saw, and the lines in the RTL that caused it. */
export function verdict(bug: Bug, results: Results, found: Catch | null, { fields, programs }: Data["programs"], moments: Child, ran: string[], acts: number | null) {
  const cell = (values: number[] | null, field: string) => el("code", {}, values ? hex(values[fields.indexOf(field)]) : "nothing");
  const module = bug.file.replace(/^.*\/|\.sv$/g, "");
  return el("div", { className: "verdict" },
    el("div", {},
      el("h3", {}, el("strong", {}, found ? `${bug.id} caught` : `${bug.id} not caught by this program`)),
      found
        ? el("p", {}, `The program ${found.program.name} exposed it. Every finished instruction is compared with a separate golden model.`)
        : el("p", {}, acts ? `The bug acts in cycle ${acts}, but every instruction still finishes with the right values. It takes another program to expose it.` : "The bug makes no difference to this program."),
      moments,
      found && table(["Signal", "Expected", "Actual"], found.difference.wrong.map((field) => [el("code", {}, field), cell(found.difference.expected, field), cell(found.difference.actual, field)])),
    ),
    el("div", {},
      el("h3", {}, "The bug is in the module ", el("code", {}, module)),
      el("p", {}, `${bug.title.replace(/\.$/, "")}. The planted change, in `, file(bug.file), ":"),
      change(bug.patch),
      bug.trigger && el("p", {}, `What triggers it: ${bug.trigger}`),
    ),
    el("div", { className: "wide" },
      history(bug, results),
      found && el("details", {}, el("summary", {}, "Every value of this instruction"),
        table(["Field", "Expected (golden model)", "Actual (this CPU)", ""], fields.map((field) => [field, cell(found.difference.expected, field), cell(found.difference.actual, field), found.difference.wrong.includes(field) ? el("strong", {}, "differs") : ""]))),
      ran.length > 0 && el("details", {}, el("summary", {}, `Programs run: ${ran.length} of ${programs.length}`), el("ol", {}, ...ran.map((r) => el("li", {}, r)))),
    ),
  );
}

export async function results() {
  const { listed, blindFirst, blindAfter, secondRound, blockTests, formal, coverage } = await load("results");
  const from = (path: string, t: { run: string; commit: string }) => el("span", {}, file(path), ", commit ", commit(t.commit), ", ", link(t.run, "CI run"));
  const suites = (which: string, t: typeof listed) =>
    el("details", {}, el("summary", {}, `What caught each bug first: ${which}`), table(["Bug", "Random", "Directed", "rv32ui"], Object.entries(t.rows).map(([id, s]) => [id, s.random.where, s.directed.where, s.rv32ui.where])));
  const { functional, total } = coverage;
  return [
    el("h2", {}, "Results"),
    el("h3", {}, "Planted bugs"),
    table(
      ["Test", "Result", "Recorded in"],
      [
        [`${listed.total} listed bugs`, `${listed.caught} of ${listed.total} caught, ${listed.byRandom} by random programs alone`, from("bugs/after_fix.txt", listed)],
        [`${blindFirst.total} blind bugs`, `${blindFirst.caught} of ${blindFirst.total} by the whole-core tests on the first run`, from("bugs/blind/first_run.txt", blindFirst)],
        ["The same blind bugs, after the fixes", `${blindAfter.caught} of ${blindAfter.total} by the whole-core tests`, from("bugs/blind/after_fix.txt", blindAfter)],
        [`Second round, ${secondRound.total} new bugs`, `${secondRound.caught} of ${secondRound.total} by the whole-core tests on the first run`, from("bugs/fresh/ci_run.txt", secondRound)],
      ],
    ),
    el("p", {}, `The blind bugs were written from the RTL and the RISC-V specification alone, and committed before the tests ran on them. The original whole-core tests missed ${Object.keys(blockTests.rows).join(", ")}. The block tests, which check one module at a time, caught them.`),
    el("p", {}, `Another AI session wrote the second round of bugs after seeing the RTL and the earlier bug lists, but not the testbench code. By then, the whole-core tests had been broadened to close the gaps from the first round. Random programs alone caught ${secondRound.byRandom} of ${secondRound.total}.`),
    suites("listed bugs", listed), suites("blind bugs, first run", blindFirst), suites("blind bugs, after the fixes", blindAfter), suites("second round", secondRound),
    el("h3", {}, "Coverage"),
    el("p", {}, `Line ${total.line.percent}%, branch ${total.branch.percent}%, functional bins ${functional.total.hit} of ${functional.total.total}. From reports/coverage.json, commit `, commit(coverage.commit), "."),
    el("h3", {}, "Formal proofs"),
    el("p", {}, "From reports/formal.json, commit ", commit(formal.commit), ". A proof must pass on the unmodified module, and fail on every listed bug in it."),
    table(["Module", "Core", "Task", "Outcome", "Named"], formal.runs.map((r) => [r.proof === "alu" ? "ALU" : "hazard unit", r.target === "clean" ? "unmodified" : r.target, r.task, r.outcome + (r.good ? ", as it must" : ", WRONG"), r.found.join(", ")])),
    el("h3", {}, "What is not proven"),
    el("p", {}, "The formal proofs cover only the ALU and the hazard unit. The rest of the CPU is tested, not proven: the decoder, the immediates, branches, loads and stores, the register file, traps, and the pipeline as a whole."),
  ];
}
