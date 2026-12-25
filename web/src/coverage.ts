import { load } from "./data";
import { commit, el, table } from "./dom";

const PRODUCERS = ["alu", "load", "upper", "link"];
const CONSUMERS = ["alu", "load", "store", "branch", "jalr"];
const OPERANDS = ["rs1", "rs2", "both"];

export async function coverage(open: (program: string) => void) {
  const [{ coverage }, sources] = await Promise.all([load("results"), load("sources")]);
  const { functional } = coverage;
  const detail = el("div", { className: "detail" }, el("p", {}, "Pick a cell to see a program that hit it."));
  detail.setAttribute("aria-live", "polite");
  const most = Math.log(Math.max(...Object.values(functional.hits)));

  function cell(bin: string) {
    const reason = functional.excluded[bin];
    const hits = functional.hits[bin];
    const button = el("button", { type: "button", title: bin, onclick: () => explain(bin) }, reason ? "–" : hits);
    button.setAttribute("aria-label", `${bin}: ${reason ? "impossible" : `${hits} hits`}`);
    if (!reason) button.style.setProperty("--share", `${Math.round(6 + (30 * Math.log(hits || 1)) / most)}%`);
    return button;
  }

  function explain(bin: string) {
    const example = functional.examples[bin];
    detail.replaceChildren(
      el("h4", {}, bin),
      functional.excluded[bin]
        ? el("p", {}, `This cannot happen: ${functional.excluded[bin]}.`)
        : el("p", {}, `Hit ${functional.hits[bin]} times. `,
            example.program
              ? el("button", { type: "button", onclick: () => open(example.program!) }, `Run ${example.program} in the diagram`)
              : el("span", {}, "No bundled program hits it, but a random one does: ", el("code", {}, `make replay SEED=${example.seed}`))),
    );
  }

  const code = el("pre", { className: "source", tabIndex: 0 });
  const pick = el("select", { onchange: () => (code.textContent = sources[pick.value]) }, ...Object.keys(sources).map((name) => el("option", {}, name)));
  pick.value = "core.sv";
  code.textContent = sources[pick.value];
  return [
    el("h2", {}, "Coverage"),
    el("p", {}, `From reports/coverage.json at commit `, commit(coverage.commit), `: the block tests, the directed programs and ${functional.random_programs} random programs.`),
    table(
      ["Kind", "Hit", "Total", "Percent"],
      [
        ...Object.entries(coverage.total).map(([kind, c]) => [kind + (kind === "line" || kind === "branch" ? "" : " (reported, no gate)"), c.hit, c.total, `${c.percent}%`]),
        ["functional bins", functional.total.hit, functional.total.total, `${functional.total.percent}%`],
        ["functional bins, random programs alone", functional.random_only.hit, functional.random_only.total, `${functional.random_only.percent}%`],
      ],
    ),
    el("h3", {}, "Which instruction feeds which"),
    el("p", {}, "Rows: the instruction that writes a register, and how many instructions later it is used. Columns: the instruction that uses it, and as which operand. A dash marks a case that cannot happen."),
    el("div", { className: "heat" }, table(
      ["Written by", ...CONSUMERS.flatMap((c) => OPERANDS.map((o) => `${c} ${o}`))],
      PRODUCERS.flatMap((p) => [1, 2, 3].map((d) => [`${p}, ${d} later`, ...CONSUMERS.flatMap((c) => OPERANDS.map((o) => cell(`dependency ${p} -> ${c} ${o} distance ${d}`)))])),
    )),
    detail,
    el("h3", {}, "Annotated source"),
    el("p", {}, "The number is how often a line ran. A ~ means that some bits of the signal never changed both ways."),
    el("label", {}, "File ", pick),
    code,
  ];
}
