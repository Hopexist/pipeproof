// The pipeline and the waveforms. Both show the same cycle of the same run.
import { firstDifference, trace, type Cycle } from "./core";
import { load, type Program } from "./data";
import { el, fill, hex } from "./dom";
import { simulate } from "./simulator";

const STAGES = ["IF", "ID", "EX", "MEM", "WB"];
const FORWARD = ["", "MEM", "WB"]; // fwd_sel_e in rtl/rv32_pkg.sv
const ONE_BIT = new Set(["halted", "stall_if_id", "flush_id", "flush_ex", "flush_mem", "id_valid", "ex_valid", "ex_redirect", "mem_valid", "retire_valid", "trap"]);
const SIGNALS = [
  "if_pc", "stall_if_id", "flush_id", "id_valid", "id_pc", "flush_ex", "ex_valid", "ex_pc", "ex_fwd_rs1", "ex_fwd_rs2", "ex_redirect",
  "flush_mem", "mem_valid", "mem_pc", "retire_valid", "pc", "insn", "next_pc", "rd_addr", "rd_wdata", "mem_addr", "mem_rdata", "mem_wdata", "trap",
];

function stages(c: Cycle) {
  return [
    { valid: !c.halted, pc: c.if_pc, held: c.stall_if_id },
    { valid: c.id_valid, pc: c.id_pc, held: c.stall_if_id },
    { valid: c.ex_valid, pc: c.ex_pc, held: 0 },
    { valid: c.mem_valid, pc: c.mem_pc, held: 0 },
    { valid: c.retire_valid, pc: c.pc, held: 0 },
  ];
}

function forwards(c: Cycle, program: Program): string[] {
  if (!c.ex_valid) return [];
  const reads = program.reads[Math.floor(c.ex_pc / 4)] ?? 0;
  return ["rs1", "rs2"].flatMap((operand, i) => (reads & (1 << i) && c[`ex_fwd_${operand}`] ? [`${operand} from ${FORWARD[c[`ex_fwd_${operand}`]]}`] : []));
}

function events(c: Cycle, program: Program): string[] {
  const bubbles = ["id", "ex", "mem"].filter((s) => c[`flush_${s}`]).map((s) => s.toUpperCase());
  return [
    c.stall_if_id && "Stall: the instruction in ID needs a value that is still being loaded, so IF and ID wait.",
    c.ex_redirect && "Redirect: a branch or jump in EX changes the PC.",
    bubbles.length && `Flush: an empty slot enters ${bubbles.join(" and ")} next.`,
    ...forwards(c, program).map((f) => `Forward: EX takes ${f}.`),
    c.retire_valid && c.rd_addr && `Retire: x${c.rd_addr} = ${hex(c.rd_wdata)}.`,
    c.retire_valid && c.trap && "Trap: the core halts.",
  ].filter((e): e is string => Boolean(e));
}

const WIDTH = 76;
const ROW = 18;

function waveforms(cycles: Cycle[], cursor: number, select: (cycle: number) => void) {
  const canvas = el("canvas", { height: (SIGNALS.length + 1) * ROW });
  canvas.setAttribute("role", "img");
  const box = el("div", { className: "waves" }, el("pre", {}, ["cycle", ...SIGNALS].join("\n")), canvas);
  let first = 0;
  function draw(now: number) {
    const width = (canvas.width = canvas.clientWidth || 800);
    const shown = Math.max(1, Math.floor(width / WIDTH));
    first = Math.min(Math.max(0, cycles.length - shown), now < first ? now : now >= first + shown ? now - shown + 1 : first);
    canvas.setAttribute("aria-label", `Waveforms of cycles ${first + 1} to ${Math.min(cycles.length, first + shown)}. The cursor is at cycle ${now + 1}. The values of that cycle are in the table below.`);
    const g = canvas.getContext("2d")!;
    g.font = "12px monospace";
    g.textBaseline = "middle";
    g.fillStyle = "#ffe9a8";
    g.fillRect((now - first) * WIDTH, 0, WIDTH, canvas.height);
    g.fillStyle = g.strokeStyle = "#222";
    cycles.slice(first, first + shown).forEach((c, i) => {
      const x = i * WIDTH;
      const before = cycles[first + i - 1];
      g.fillText(String(first + i + 1), x + 4, ROW / 2);
      SIGNALS.forEach((name, row) => {
        const y = (row + 1) * ROW;
        g.beginPath();
        if (ONE_BIT.has(name)) {
          const level = (value: number) => y + (value ? 4 : ROW - 4);
          g.moveTo(x, level(before ? before[name] : c[name]));
          g.lineTo(x, level(c[name]));
          g.lineTo(x + WIDTH, level(c[name]));
        } else {
          g.moveTo(x, y + ROW - 2);
          g.lineTo(x + WIDTH, y + ROW - 2);
          if (!before || before[name] !== c[name]) {
            g.moveTo(x, y + 2);
            g.lineTo(x, y + ROW - 2);
          }
          g.fillText(name.includes("fwd") ? FORWARD[c[name]] || "regs" : name === "rd_addr" ? `x${c[name]}` : c[name].toString(16).padStart(8, "0"), x + 4, y + ROW / 2);
        }
        g.stroke();
      });
    });
  }
  canvas.onclick = (event) => select(Math.min(cycles.length - 1, first + Math.floor(event.offsetX / WIDTH)));
  new ResizeObserver(() => draw(cursor)).observe(box);
  return { box, draw: (now: number) => draw((cursor = now)) };
}

export interface Place {
  core: string;
  program: string;
  cycle: number;
}

export async function workbench(place: Partial<Place>) {
  const [{ fields, programs }, results] = await Promise.all([load("programs"), load("results")]);
  const core = el("select", {}, el("option", { value: "clean" }, "Unmodified core"), ...results.bugs.map((b) => el("option", { value: b.id }, `${b.id}: ${b.title}`)));
  const name = el("select", {}, ...programs.map((p) => el("option", { value: p.name }, p.name)));
  core.value = place.core ?? "clean";
  name.value = place.program ?? "cpi_load_use";
  const box = el("div");
  let stop = () => {};

  function show(start: number) {
    stop();
    const program = programs.find((p) => p.name === name.value)!;
    return fill(box, `the core "${core.value}"`, async () => {
      const cycles = await simulate(core.value, program.words);
      let cursor = 0;
      let timer = 0;
      const slider = el("input", { type: "range", min: "1", max: String(cycles.length), oninput: () => move(slider.valueAsNumber - 1) });
      slider.setAttribute("aria-label", "Cycle");
      const position = el("output");
      const boxes = el("div", { className: "stages" });
      const happened = el("ul", { className: "events" });
      const values = el("div");
      const waves = waveforms(cycles, 0, move);
      const play = el("button", { type: "button", onclick: () => (timer ? pause() : start_()) }, "Play");
      const listing = el("ol", { className: "listing", start: 0 }, ...program.asm.map((text, i) => el("li", {}, `${hex(4 * i)}  ${text}`)));

      function pause() {
        clearInterval(timer);
        timer = 0;
        play.textContent = "Play";
      }
      function start_() {
        if (cursor === cycles.length - 1) move(0);
        timer = window.setInterval(() => (cursor < cycles.length - 1 ? move(cursor + 1) : pause()), 500);
        play.textContent = "Pause";
      }
      stop = pause;

      function move(to: number) {
        cursor = Math.max(0, Math.min(cycles.length - 1, to));
        const c = cycles[cursor];
        slider.value = String(cursor + 1);
        position.textContent = `cycle ${cursor + 1} of ${cycles.length}`;
        const forwarded = forwards(c, program);
        const now = stages(c);
        boxes.replaceChildren(
          ...now.map(({ valid, pc, held }, i) =>
            el("div", { className: valid ? "stage" : "stage empty" },
              el("strong", {}, STAGES[i]),
              el("code", {}, valid ? (program.asm[Math.floor(pc / 4)] ?? "outside the program") : "empty"),
              valid ? el("small", {}, hex(pc)) : null,
              held ? el("small", {}, "held by a stall") : null,
              i === 2 && forwarded.length ? el("small", {}, forwarded.join(", ")) : null,
              i >= 3 && forwarded.some((f) => f.endsWith(STAGES[i])) ? el("small", {}, "forwarding to EX") : null,
            ),
          ),
        );
        const list = events(c, program);
        happened.replaceChildren(...(list.length ? list : ["Nothing special in this cycle."]).map((e) => el("li", {}, e)));
        [...listing.children].forEach((line, i) => line.classList.toggle("now", now.some((s) => s.valid && Math.floor(s.pc / 4) === i)));
        waves.draw(cursor);
        values.replaceChildren(el("details", { open: (values.firstChild as HTMLDetailsElement | null)?.open ?? false }, el("summary", {}, "Values in this cycle"), el("pre", {}, SIGNALS.map((s) => `${s.padEnd(13)}${hex(c[s])}`).join("\n"))));
      }

      const retired = trace(cycles, fields);
      const wrong = firstDifference(retired.map((r) => r.slice(1)), program.golden, fields);
      queueMicrotask(() => move(start));
      return [
        el("p", {},
          wrong
            ? `Disagrees with the golden model at instruction ${wrong.index + 1}: ${wrong.wrong.join(", ")}. `
            : `All ${retired.length} retired instructions match the golden model.`,
          wrong && retired[wrong.index] && el("button", { type: "button", onclick: () => move(retired[wrong.index][0] - 1) }, `Go to cycle ${retired[wrong.index][0]}`),
        ),
        el("div", { className: "controls" },
          el("button", { type: "button", onclick: () => move(0) }, "Start"),
          el("button", { type: "button", onclick: () => move(cursor - 1) }, "Back"),
          el("button", { type: "button", onclick: () => move(cursor + 1) }, "Step"),
          play, slider, position,
        ),
        el("h3", {}, "Pipeline"), boxes, happened,
        el("h3", {}, "Waveforms"), el("p", {}, "Click a cycle to move the cursor."), waves.box, values,
        el("h3", {}, "Program"), listing,
      ];
    });
  }

  core.onchange = name.onchange = () => show(0);
  show((place.cycle ?? 1) - 1);
  return [
    el("h2", {}, "Pipeline and waveforms"),
    el("p", {}, "This is the real RTL, compiled to WebAssembly and running in your browser."),
    el("div", { className: "controls" }, el("label", {}, "Core ", core), el("label", {}, "Program ", name)),
    box,
  ];
}
