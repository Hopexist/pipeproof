// The exit criteria of Phase 6, run in this browser.
import { firstDifference, trace } from "./core";
import { load } from "./data";
import { commit, el, fill } from "./dom";
import { hunt } from "./hunt";
import { simulate } from "./simulator";

export async function check() {
  const box = el("div", { id: "checked" });
  const start = () =>
    fill(box, "every core", async () => {
      const [programs, native, results] = await Promise.all([load("programs"), load("native"), load("results")]);
      const { fields } = programs;
      const lines: string[] = [];
      let records = 0;
      let same = 0;
      for (const program of programs.programs) {
        const actual = trace(await simulate("clean", program.words), fields);
        const expected = native.traces[program.name] ?? [];
        const wrong = firstDifference(actual, expected, ["cycle", ...fields]);
        const golden = firstDifference(actual.map((r) => r.slice(1)), program.golden, fields);
        records += actual.length;
        if (!wrong && !golden && actual.length) same++;
        lines.push(
          `${program.name.padEnd(28)} ` +
            (wrong ? `DIFFERS from the native trace at record ${wrong.index}: ${wrong.wrong.join(", ")}` : golden ? `DIFFERS from the golden trace at record ${golden.index}` : `${String(actual.length).padStart(3)} records match`),
        );
      }
      const total = programs.programs.length;
      lines.push(`\n${same} of ${total} programs: WebAssembly trace equals the native trace and the golden trace (${records} records, ${fields.length + 1} values each)\n`);
      let caught = 0;
      for (const bug of results.bugs) {
        const found = await hunt(bug.id, programs);
        if (found) caught++;
        lines.push(`${bug.id} ` + (found ? `caught by ${found.program.name}, cycle ${found.cycle ?? "none"}: ${found.difference.wrong.join(", ")}` : "NOT CAUGHT"));
      }
      lines.push(`\n${caught} of ${results.bugs.length} bugs caught`);
      const good = same === total && caught === results.bugs.length;
      const output = el("pre", { id: "outcome" }, `commit ${native.commit}\n${navigator.userAgent}\n\n${lines.join("\n")}\n\n${good ? "PASS" : "FAIL"}`);
      output.dataset.good = String(good);
      return [output];
    });
  const [native, { bugs }] = await Promise.all([load("native"), load("results")]);
  return [
    el("h2", {}, "Check everything"),
    el("p", {}, "Runs every bundled program on the unmodified core and compares each retired instruction, and its cycle, with the native simulation at commit ", commit(native.commit), `. Then hunts all ${bugs.length} bugs. This downloads all ${bugs.length + 1} cores.`),
    el("p", {}, el("button", { type: "button", id: "check-all", onclick: start }, "Run")),
    box,
  ];
}
