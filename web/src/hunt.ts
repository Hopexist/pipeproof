import { firstDifference, trace, type Difference } from "./core";
import { load, type Bug, type Data, type Program, type Results, type Suites } from "./data";
import { commit, el, file, fill, hex, link, table } from "./dom";
import { simulate } from "./simulator";
import type { Place } from "./workbench";

export interface Catch {
  program: Program;
  cycle: number | null;
  difference: Difference;
}

/** Run the bundled programs in order, and stop at the first instruction that disagrees with the golden trace. */
export async function hunt(core: string, { fields, programs }: Data["programs"], each: (program: Program, wrong: boolean) => void = () => {}): Promise<Catch | null> {
  for (const program of programs) {
    const retired = trace(await simulate(core, program.words), fields);
    const difference = firstDifference(retired.map((r) => r.slice(1)), program.golden, fields);
    each(program, Boolean(difference));
    if (difference) return { program, cycle: retired[difference.index]?.[0] ?? null, difference };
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

export async function bugHunt(open: (place: Place) => void) {
  const [programs, results] = await Promise.all([load("programs"), load("results")]);
  const option = (b: Bug) => el("option", { value: b.id }, `${b.id}: ${b.title}`);
  const group = (label: string, blind: boolean) => el("optgroup", { label }, ...results.bugs.filter((b) => b.id.startsWith("X") === blind).map(option));
  const pick = el("select", { id: "bug" }, group("Listed bugs", false), group("Blind bugs that the original whole-core tests missed", true));
  const about = el("div");
  const box = el("div", { id: "hunt" });

  function describe() {
    const bug = results.bugs.find((b) => b.id === pick.value)!;
    about.replaceChildren(
      el("div", {},
        bug.trigger && el("p", {}, `What triggers it: ${bug.trigger}`),
        el("details", {}, el("summary", {}, `The change to ${bug.file}`), el("pre", {}, bug.patch)),
        history(bug, results),
      ),
    );
    box.replaceChildren();
  }

  function start() {
    const core = pick.value;
    return fill(box, `the core with ${core}`, async () => {
      const ran: string[] = [];
      const found = await hunt(core, programs, (program, wrong) => ran.push(`${program.name}: ${wrong ? "disagrees" : `${program.golden.length} instructions match`}`));
      const log = el("details", {}, el("summary", {}, `Programs run: ${ran.length} of ${programs.programs.length}`), el("ol", {}, ...ran.map((r) => el("li", {}, r))));
      if (!found) return [el("p", {}, el("strong", {}, "Not caught.")), log];
      const { program, cycle, difference } = found;
      const pc = (difference.expected ?? difference.actual!)[programs.fields.indexOf("pc")];
      return [
        el("p", {}, el("strong", {}, `${core} caught`), ` by ${program.name}, at instruction ${difference.index + 1}${cycle ? `, in cycle ${cycle}` : " (the core stopped)"}: `, el("code", {}, program.asm[pc / 4] ?? hex(pc))),
        table(
          ["Field", "Expected (golden model)", "Actual (this core)", ""],
          programs.fields.map((field, i) => [field, difference.expected ? hex(difference.expected[i]) : "nothing", difference.actual ? hex(difference.actual[i]) : "nothing", difference.wrong.includes(field) ? el("strong", {}, "differs") : ""]),
        ),
        cycle && el("p", {}, el("button", { type: "button", onclick: () => open({ core, program: program.name, cycle }) }, "Show this cycle in the pipeline")),
        log,
      ];
    });
  }

  pick.onchange = describe;
  describe();
  return [
    el("h2", {}, "Bug hunt"),
    el("p", {}, "Pick a bug. The CPU is compiled with that one mistake in it. The bundled programs then run in order, and the hunt stops at the first instruction that disagrees with the golden model."),
    el("div", { className: "controls" }, el("label", {}, "Bug ", pick), el("button", { type: "button", id: "start", onclick: start }, "Run")),
    box,
    about,
  ];
}

export async function results() {
  const { listed, blindFirst, blindAfter, blockTests, formal, coverage } = await load("results");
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
      ],
    ),
    el("p", {}, `The blind bugs were written from the RTL and the RISC-V specification alone, and committed before the tests ran on them. The original whole-core tests missed ${Object.keys(blockTests.rows).join(", ")}. The block tests, which check one module at a time, caught them.`),
    suites("listed bugs", listed), suites("blind bugs, first run", blindFirst), suites("blind bugs, after the fixes", blindAfter),
    el("h3", {}, "Coverage"),
    el("p", {}, `Line ${total.line.percent}%, branch ${total.branch.percent}%, functional bins ${functional.total.hit} of ${functional.total.total}. From reports/coverage.json, commit `, commit(coverage.commit), "."),
    el("h3", {}, "Formal proofs"),
    el("p", {}, "From reports/formal.json, commit ", commit(formal.commit), ". A proof must pass on the unmodified module, and fail on every listed bug in it."),
    table(["Module", "Core", "Task", "Outcome", "Named"], formal.runs.map((r) => [r.proof === "alu" ? "ALU" : "hazard unit", r.target === "clean" ? "unmodified" : r.target, r.task, r.outcome + (r.good ? ", as it must" : ", WRONG"), r.found.join(", ")])),
    el("h3", {}, "What is not proven"),
    el("p", {}, "The formal proofs cover only the ALU and the hazard unit. The rest of the CPU is tested, not proven: the decoder, the immediates, branches, loads and stores, the register file, traps, and the pipeline as a whole."),
  ];
}
