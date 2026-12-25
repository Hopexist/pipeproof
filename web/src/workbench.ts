// The first screen, and the waveforms below it. The diagram, the waveforms and the listing share one cursor.
import type { Cycle } from "./core";
import { load, type Bug, type Program } from "./data";
import { diagram, motionless, painter } from "./diagram";
import { code, el, fill, hex, type Child } from "./dom";
import { compare, hunt, verdict, type Catch } from "./hunt";
import { simulate } from "./simulator";
import { STAGES, caption, firstEffect, lastCycle, nameOf, stagesOf, type Effect } from "./timeline";

const FIRST = { bug: "B04", program: "cpi_load_use" };
const SPEED = 260; // milliseconds per cycle
const FORWARD = ["REG", "MEM", "WB"]; // fwd_sel_e in rtl/rv32_pkg.sv
const ONE_BIT = new Set(["halted", "stall_if_id", "flush_id", "flush_ex", "flush_mem", "id_valid", "ex_valid", "ex_redirect", "mem_valid", "retire_valid", "trap"]);
const SIGNALS = [
  "if_pc", "stall_if_id", "flush_id", "id_valid", "id_pc", "flush_ex", "ex_valid", "ex_pc", "ex_fwd_rs1", "ex_fwd_rs2", "ex_redirect",
  "flush_mem", "mem_valid", "mem_pc", "retire_valid", "pc", "insn", "next_pc", "rd_addr", "rd_wdata", "mem_addr", "mem_rdata", "mem_wdata", "trap",
];

export const show = (signal: string, value: number) => (signal.includes("fwd") ? (["taken from the registers", "taken from MEM", "taken from WB"][value] ?? String(value)) : ONE_BIT.has(signal) ? String(value) : hex(value));

const WIDTH = 80;
const LINE = 18;

function waveforms(cycles: () => Cycle[], cursor: () => number, select: (cycle: number) => void) {
  const canvas = el("canvas");
  canvas.style.height = `${(SIGNALS.length + 1) * LINE}px`;
  canvas.setAttribute("role", "img");
  let first = 0;
  const paint = painter(canvas, (g, width, height, color) => {
    const [all, now] = [cycles(), cursor()];
    const shown = Math.max(1, Math.floor(width / WIDTH));
    first = Math.max(0, Math.min(all.length - shown, now < first || now >= first + shown ? now - Math.floor(shown / 2) : first));
    canvas.setAttribute("aria-label", `Waveforms of cycles ${first + 1} to ${Math.min(all.length, first + shown)}. The cursor is at cycle ${now + 1}. Its values are in the table below.`);
    const x = (now - first) * WIDTH;
    g.fillStyle = color("cursor");
    g.fillRect(x, 0, WIDTH, height);
    g.fillStyle = color("cursor-edge");
    g.fillRect(x, 0, 2, height);
    g.fillRect(x + WIDTH - 2, 0, 2, height);
    all.slice(first, first + shown).forEach((c, i) => {
      const x = i * WIDTH;
      const before = all[first + i - 1];
      g.fillStyle = g.strokeStyle = first + i === now ? color("on-cursor") : color("ink");
      g.fillText(String(first + i + 1), x + 6, LINE / 2);
      SIGNALS.forEach((name, row) => {
        const y = (row + 1) * LINE;
        g.beginPath();
        if (ONE_BIT.has(name)) {
          const level = (value: number) => y + (value ? 4 : LINE - 4);
          g.moveTo(x, level(before ? before[name] : c[name]));
          g.lineTo(x, level(c[name]));
          g.lineTo(x + WIDTH, level(c[name]));
        } else {
          g.moveTo(x, y + LINE - 2);
          g.lineTo(x + WIDTH, y + LINE - 2);
          if (!before || before[name] !== c[name]) {
            g.moveTo(x, y + 2);
            g.lineTo(x, y + LINE - 2);
          }
          g.fillText(name.includes("fwd") ? FORWARD[c[name]] : name === "rd_addr" ? `x${c[name]}` : c[name].toString(16).padStart(8, "0"), x + 6, y + LINE / 2);
        }
        g.stroke();
      });
    });
  });
  canvas.onclick = (event) => select(first + Math.floor(event.offsetX / WIDTH));
  return { box: el("div", { className: "waves" }, el("pre", {}, ["cycle", ...SIGNALS].join("\n")), canvas), paint };
}

const LEGEND: [string, string, string][] = [
  ["forward", "M7 0h3v7h4L8.500 14 3 7h4z", "Forward: a value goes straight to EX"],
  ["stall", "M3 1h4v12H3zM10 1h4v12h-4z", "Stall: waits a cycle"],
  ["flush", "M2 3l2-2 4.500 4.500L13 1l2 2-4.500 4.500L15 12l-2 2-4.500-4.500L4 14l-2-2 4.500-4.500z", "Flush: thrown away"],
];

function legend() {
  const list = el("ul", { className: "legend" });
  list.innerHTML = LEGEND.map(([name, path, text]) => `<li><svg width="17" height="15" aria-hidden="true"><path fill="var(--${name})" d="${path}"/></svg>${text}</li>`).join("");
  return list;
}

export function workbench(top: HTMLElement, below: HTMLElement, action: HTMLButtonElement, hint: HTMLElement) {
  let run = { core: "clean", program: null as Program | null, cycles: [] as Cycle[], count: 0, effect: null as Effect | null, found: null as Catch | null };
  let asked = "clean"; // the core that is wanted, which may still be loading
  let cursor = 0;
  let timer = 0;
  let arrived = () => {};

  const button = (text: Child, onclick: () => void, ...more: Child[]) => el("button", { type: "button", onclick }, text, ...more);
  const says = el("p", { className: "caption", tabIndex: -1 });
  const picture = diagram(jump);
  const play = button("Play", () => (timer ? pause() : start(run.count - 1)));
  const position = el("output");
  const outcome = el("div", { id: "hunt" });
  outcome.setAttribute("aria-live", "polite");
  top.replaceChildren(
    el("h2", { className: "hidden" }, "Pipeline"),
    says,
    picture.box,
    el("div", { className: "controls" }, button("Restart", () => jump(0)), button("Back", () => jump(cursor - 1)), play, button("Step", () => jump(cursor + 1)), position, legend()),
    outcome,
  );

  const name = el("select", { id: "program", onchange: () => (asked === "clean" ? open(name.value) : plant(asked, name.value)) });
  const slider = el("input", { type: "range", min: "1", oninput: () => jump(slider.valueAsNumber - 1) });
  slider.setAttribute("aria-label", "Cycle");
  const keys = el("input", { type: "checkbox", checked: true });
  const waves = waveforms(() => run.cycles.slice(0, run.count), () => cursor, jump);
  const values = el("pre");
  const listing = el("ol", { className: "listing", tabIndex: 0 });
  listing.setAttribute("aria-label", "Instructions of the program");
  below.replaceChildren(
    el("h2", {}, "Program and waveforms"),
    el("p", {}, "The same run, signal by signal. These are the RTL's own signals, and the cursor is the one in the diagram."),
    el("div", { className: "controls" }, el("label", {}, "Program ", name), slider),
    waves.box,
    el("details", {}, el("summary", {}, "Values in this cycle"), values),
    el("h3", {}, "Instructions"),
    listing,
    el("p", {}, "Keys: Space plays and pauses, the left and right arrows step, R restarts, B breaks the CPU. ", el("label", {}, keys, " Use these keys")),
  );

  function pause() {
    clearInterval(timer);
    timer = 0;
    play.textContent = "Play";
    says.setAttribute("aria-live", "polite"); // while it plays, a new line every quarter second would be too much to read out
    arrived();
  }

  function start(end: number) {
    pause();
    if (cursor >= end) move(0);
    play.textContent = "Pause";
    says.setAttribute("aria-live", "off");
    timer = window.setInterval(() => {
      if (cursor < end) move(cursor + 1);
      if (cursor >= end) pause();
    }, SPEED);
  }

  function jump(to: number) {
    pause();
    move(to);
  }

  function move(to: number) {
    const { program, cycles, count, effect, found } = run;
    if (!program) return;
    cursor = Math.max(0, Math.min(count - 1, to));
    const c = cycles[cursor];
    says.replaceChildren(...code(sentence()));
    position.textContent = `cycle ${cursor + 1} of ${count}`;
    slider.max = String(count);
    slider.value = String(cursor + 1);
    picture.move(cursor);
    waves.paint();
    values.textContent = SIGNALS.map((s) => `${s.padEnd(13)}${show(s, c[s])}`).join("\n");
    const stages = stagesOf(c);
    [...listing.children].forEach((line, i) => {
      const stage = stages.indexOf(4 * i);
      line.classList.toggle("now", stage >= 0);
      line.lastElementChild!.textContent = STAGES[stage] ?? "";
    });

    function sentence() {
      if (found && cursor === end()) {
        const { difference } = found;
        const field = difference.wrong[0];
        const { expected, actual } = verdictValues(found, field);
        return `Cycle ${cursor + 1}: caught. \`${nameOf(c.pc, program!)}\` finishes with \`${field}\` \`${actual}\`, and the golden model expected \`${expected}\`.`;
      }
      if (effect?.cycle === cursor) return `Cycle ${cursor + 1}: the bug acts here. ${explain(effect)}`;
      return caption(cycles, cursor, program!);
    }
  }

  const verdictValues = ({ difference: { expected, actual } }: Catch, field: string) => {
    const at = fields.indexOf(field);
    return { expected: expected ? hex(expected[at]) : "nothing", actual: actual ? hex(actual[at]) : "nothing" };
  };
  let fields: string[] = [];

  /** The cycle in which the run is caught, or the last one if the core just stopped. */
  const end = () => (run.found?.cycle ? run.found.cycle - 1 : run.count - 1);

  function explain({ signal, expected, actual, cycle }: Effect) {
    const waiting = `\`${nameOf(run.cycles[cycle].id_pc, run.program!)}\``;
    if (signal === "stall_if_id") return expected ? `${waiting} should wait here for its data, but this broken CPU lets it go on.` : `${waiting} waits here for no reason.`;
    const value = (v: number) => (signal.includes("fwd") ? show(signal, v) : `\`${show(signal, v)}\``);
    return `\`${signal}\` is ${value(actual)}, and ${value(expected)} on the working CPU.`;
  }

  /** Show a finished run in the diagram that is already on the page. */
  async function display(core: string, program: Program, found: Catch | null) {
    const cycles = await simulate(core, program.words);
    const clean = core === "clean" ? cycles : await simulate("clean", program.words);
    if (asked !== core) return false; // something else was picked in the meantime
    pause();
    const count = Math.max(lastCycle(cycles), found?.cycle ?? 0) + 1;
    run = { core, program, cycles, count, found, effect: core === "clean" ? null : firstEffect(clean, cycles, program) };
    name.value = program.name;
    listing.replaceChildren(...program.asm.map((text, i) => el("li", {}, `${hex(4 * i)}  ${text.padEnd(26)}`, el("b", {}))));
    const text = found ? verdictValues(found, found.difference.wrong[0]) : null;
    picture.show(cycles, count, program, { effect: run.effect, caught: found && text ? { cycle: end(), text: `expected ${text.expected}, got ${text.actual}` } : null });
    return true;
  }

  /** Play up to a cycle and wait until it is reached, or show it at once if motion is not wanted. */
  function playTo(from: number, to: number) {
    move(motionless.matches ? to : from);
    if (motionless.matches || from >= to) return Promise.resolve();
    start(to);
    return new Promise<void>((resolve) => (arrived = resolve));
  }

  function ask(core: string) {
    asked = core;
    action.textContent = core === "clean" ? "Break this CPU" : "Repair this CPU"; // even if the core then fails to load
  }

  /** The unmodified CPU. */
  function open(program = run.program?.name ?? FIRST.program, scroll = false) {
    ask("clean");
    return fill(outcome, "the CPU", async () => {
      const { programs, fields: names } = await load("programs");
      fields = names;
      if (!name.options.length) name.append(...programs.map((p) => el("option", {}, p.name)));
      if (!(await display("clean", programs.find((p) => p.name === program)!, null))) return [];
      hint.textContent = "We plant one bug. The tests find the instruction it ruins.";
      if (scroll) scrollTo({ top: 0 });
      playTo(0, run.count - 1);
      return [];
    });
  }

  /** The CPU with one bug, on a given program, or on the first bundled one that catches it. */
  function plant(id: string, program?: string) {
    ask(id);
    pause();
    return fill(outcome, `the CPU with bug ${id}`, async () => {
      const [data, results] = await Promise.all([load("programs"), load("results")]);
      const bug = results.bugs.find((b) => b.id === id)!;
      const chosen = data.programs.find((p) => p.name === program);
      const ran: string[] = [];
      const found = chosen
        ? compare(await simulate(id, chosen.words), chosen, data.fields)
        : await hunt(id, data, (p, wrong) => ran.push(`${p.name}: ${wrong ? "disagrees" : `${p.golden.length} instructions match`}`));
      if (!(await display(id, found?.program ?? chosen ?? data.programs[0], found))) return [];
      hint.textContent = `Bug ${id} is in the CPU now. ${bug.title.replace(/\.$/, "")}.`;
      await playTo(found ? Math.max(0, (run.effect?.cycle ?? end()) - 2) : 0, end());
      if (asked !== id) return [];
      return [verdict(bug, results, found, data, moments(bug), ran, run.effect && run.effect.cycle < run.count ? run.effect.cycle + 1 : null), others(bug, results.bugs)];
    });
  }

  function moments(bug: Bug): Child {
    const { effect, found } = run;
    if (!found) return null;
    const go = (cycle: number) => button(`Go to cycle ${cycle + 1}`, () => { jump(cycle); picture.box.scrollIntoView({ block: "nearest" }); });
    const apart = effect && effect.cycle < end();
    return el("ol", { className: "moments" },
      apart && el("li", {}, el("p", {}, ...code(`The bug acts in cycle ${effect.cycle + 1}: ${explain(effect)}`)), go(effect.cycle)),
      el("li", {}, el("p", {}, `The scoreboard catches ${bug.id} in cycle ${end() + 1}, at instruction ${found.difference.index + 1}: `, el("code", {}, nameOf(run.cycles[end()].pc, run.program!))), go(end())),
    );
  }

  function others(bug: Bug, bugs: Bug[]) {
    return el("section", { className: "others" },
      el("h3", { id: "others", tabIndex: -1 }, "Plant another bug"),
      el("ul", {}, ...bugs.filter((b) => b.id !== bug.id).map((b) => el("li", {}, button(el("b", {}, b.id), () => { plant(b.id); top.scrollIntoView(); says.focus(); }, ` ${b.title.replace(/\.$/, "")}`)))),
    );
  }

  const broken = () => asked !== "clean";
  action.onclick = (event) => {
    if (event.detail > 1) return; // the second half of a double click would undo the first
    if (broken()) open();
    else plant(FIRST.bug, FIRST.program);
  };

  addEventListener("keydown", (event) => {
    if (!keys.checked || event.ctrlKey || event.metaKey || event.altKey || event.defaultPrevented) return;
    const on = event.target as HTMLElement;
    if (on.closest("select, input:not([type=checkbox]), textarea")) return;
    if (event.key === " " && on.closest("button, summary, a, input")) return;
    if (/^( |Arrow.*)$/.test(event.key) && on.closest("[tabindex='0']:not(.diagram)")) return; // these scroll the panel that has the focus
    const act: Record<string, () => void> = {
      " ": () => (timer ? pause() : start(run.count - 1)),
      ArrowLeft: () => jump(cursor - 1),
      ArrowRight: () => jump(cursor + 1),
      r: () => jump(0),
      b: () => {
        const list = document.getElementById("others");
        if (broken()) list?.focus();
        else plant(FIRST.bug, FIRST.program);
      },
    };
    const chosen = act[event.key.length === 1 ? event.key.toLowerCase() : event.key];
    if (!chosen) return;
    event.preventDefault();
    chosen();
  });

  return { open };
}
