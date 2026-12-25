// The timing diagram: one row per instruction, one column per cycle. Only the part in view is drawn.
import type { Cycle } from "./core";
import type { Program } from "./data";
import { el } from "./dom";
import { STAGES, forwards, nameOf, timeline, type Effect, type Row } from "./timeline";

const ROW = 27;
const CELL = 18;
const HEAD = 24;
const FLAGS = 22;

export const motionless = matchMedia("(prefers-reduced-motion: reduce)");
const themes = matchMedia("(prefers-color-scheme: dark)");

/** Call draw now and whenever the theme or the fonts change. Gives it a context in CSS pixels, and the theme's colors. */
export function painter(canvas: HTMLCanvasElement, draw: (g: CanvasRenderingContext2D, width: number, height: number, color: (name: string) => string) => void) {
  const paint = () => {
    const { clientWidth: width, clientHeight: height } = canvas;
    const scale = devicePixelRatio || 1;
    canvas.width = Math.round(width * scale); // setting the size also clears the canvas
    canvas.height = Math.round(height * scale);
    const g = canvas.getContext("2d")!;
    const style = getComputedStyle(document.documentElement);
    g.scale(scale, scale);
    g.font = "12px 'Martian Mono', monospace";
    g.textBaseline = "middle";
    draw(g, width, height, (name) => style.getPropertyValue(`--${name}`).trim());
  };
  themes.addEventListener("change", paint);
  document.fonts.ready.then(paint);
  new ResizeObserver(paint).observe(canvas);
  return paint;
}

export interface Marks {
  effect: Effect | null; // where the broken core first goes wrong
  caught: { cycle: number; text: string } | null; // where the comparison fails
}

export const flagOf = (effect: Effect) => (effect.signal === "stall_if_id" ? (effect.expected ? "stall missing" : "extra stall") : "goes wrong");

export function diagram(select: (cycle: number) => void) {
  const canvas = el("canvas");
  canvas.setAttribute("role", "img");
  const sheet = el("div", {}, canvas); // as large as the whole diagram; the canvas stays in view and shows a part of it
  const box = el("div", { className: "diagram", tabIndex: 0 }, sheet);
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", "Timing diagram");

  let run: { cycles: Cycle[]; count: number; program: Program; marks: Marks } | null = null;
  let rows: Row[] = [];
  let names = 0;
  let column = 48;
  let cursor = 0;
  let at = 0; // where the cursor is drawn, on its way to the real one
  let frame = 0;

  const top = () => HEAD + (run?.marks.effect || run?.marks.caught ? FLAGS : 0);
  const lastOf = (row: Row) => row.cells[row.cells.length - 1].cycle;

  const paint = painter(canvas, (g, width, height, color) => {
    if (!run) return;
    const { cycles, count, program, marks } = run;
    const [ink, paper, muted, stall, forward, flush, wrong] = ["ink", "paper", "muted", "stall", "forward", "flush", "wrong"].map(color);
    const above = top();
    const X = (cycle: number) => names + cycle * column - box.scrollLeft;
    const Y = (row: number) => above + row * ROW - box.scrollTop + (ROW - CELL) / 2;
    const [firstRow, endRow] = [Math.max(0, Math.floor(box.scrollTop / ROW)), Math.min(rows.length, Math.ceil((box.scrollTop + height - above) / ROW))];
    const [first, end] = [Math.floor(box.scrollLeft / column), Math.min(count, Math.ceil((box.scrollLeft + width - names) / column))];
    const seen = (cycle: number) => cycle <= at + 0.5;
    const place = new Map<string, number>();
    rows.forEach((row, r) => row.cells.forEach((cell) => cell.cycle >= first && cell.cycle < end && place.set(`${cell.cycle} ${cell.stage}`, r)));

    g.fillStyle = color("cursor");
    g.fillRect(X(at), 0, column, height);
    g.fillStyle = color("cursor-edge");
    g.fillRect(X(at), 0, 2, height);
    g.fillRect(X(at) + column - 2, 0, 2, height);

    // Forwarding: an arrow inside one cycle, from the stage that has the value to EX. It passes behind other instructions.
    for (let cycle = first; cycle < end; cycle++) {
      if (!seen(cycle)) break;
      const to = place.get(`${cycle} 2`);
      for (const stage of new Set(forwards(cycles[cycle], program).map((f) => f.stage))) {
        const from = place.get(`${cycle} ${stage}`);
        if (from === undefined || to === undefined) continue;
        const x = X(cycle) + column * (stage === 3 ? 0.7 : 0.3);
        const [y1, y2] = [Y(from) + CELL, Y(to)];
        const line = (style: string, extra: number) => {
          g.strokeStyle = g.fillStyle = style;
          g.lineWidth = 3 + extra;
          g.beginPath();
          g.moveTo(x, y1);
          g.lineTo(x, y2 - 4);
          g.stroke();
          g.beginPath();
          g.moveTo(x - 6 - extra / 2, y2 - 7 - extra / 2);
          g.lineTo(x + 6 + extra / 2, y2 - 7 - extra / 2);
          g.lineTo(x, y2 + 1);
          g.fill();
        };
        line(paper, 3);
        line(forward, 0);
      }
    }

    g.textAlign = "center";
    for (let r = firstRow; r < endRow; r++) {
      const y = Y(r);
      for (const { cycle, stage, held } of rows[r].cells) {
        if (cycle < first || cycle >= end) continue;
        const x = X(cycle) + 4;
        const solid = stage === 2 && seen(cycle);
        g.fillStyle = solid ? ink : paper;
        g.fillRect(x, y, column - 8, CELL);
        g.strokeStyle = !seen(cycle) ? muted : held ? stall : ink;
        g.lineWidth = held && seen(cycle) ? 2 : 1;
        g.strokeRect(x + 0.5, y + 0.5, column - 9, CELL - 1);
        g.fillStyle = !seen(cycle) ? muted : solid ? paper : held ? stall : ink;
        if (held && seen(cycle)) {
          g.fillRect(x + 6, y + 5, 3, CELL - 10);
          g.fillRect(x + 11, y + 5, 3, CELL - 10);
        }
        g.fillText(STAGES[stage], x + (held && seen(cycle) ? (column + 6) / 2 : column / 2 - 4), y + CELL / 2 + 0.5);
      }
      const gone = lastOf(rows[r]) + 1;
      if (rows[r].dropped && gone < end && seen(gone)) {
        const [x, middle] = [X(gone) + 14, y + CELL / 2];
        g.fillStyle = paper;
        g.fillRect(x - 9, middle - 9, 18, 18);
        g.strokeStyle = flush;
        g.lineWidth = 3;
        g.beginPath();
        g.moveTo(x - 6, middle - 6);
        g.lineTo(x + 6, middle + 6);
        g.moveTo(x + 6, middle - 6);
        g.lineTo(x - 6, middle + 6);
        g.stroke();
      }
    }

    // The two moments of a caught bug.
    g.lineWidth = 3;
    g.strokeStyle = g.fillStyle = wrong;
    const { effect, caught } = marks;
    const missing = effect?.signal === "stall_if_id" ? place.get(`${effect.cycle} 1`) : undefined;
    if (effect && missing !== undefined && seen(effect.cycle)) {
      g.setLineDash([5, 3]);
      g.strokeRect(X(effect.cycle) + 3.5, Y(missing) - 0.5, column - 7, CELL + 1);
      g.setLineDash([]);
    }
    const last = caught ? place.get(`${caught.cycle} 4`) : undefined;
    if (caught && last !== undefined && seen(caught.cycle)) {
      g.strokeRect(X(caught.cycle) + 3.5, Y(last) - 0.5, column - 7, CELL + 1);
      const [x, length] = [X(caught.cycle) + column + 4, g.measureText(caught.text).width + 16];
      if (x + length < width) {
        g.fillRect(x, Y(last) - 2, length, CELL + 4);
        g.fillStyle = paper;
        g.textAlign = "left";
        g.fillText(caught.text, x + 8, Y(last) + CELL / 2 + 0.5);
      }
    }

    // The head and the names stay in place while the rest scrolls under them.
    g.fillStyle = paper;
    g.fillRect(0, 0, width, above);
    g.fillStyle = color("cursor");
    g.fillRect(X(at), 0, column, above);
    g.fillStyle = color("cursor-edge");
    g.fillRect(X(at), 0, 2, above);
    g.fillRect(X(at) + column - 2, 0, 2, above);
    g.textAlign = "center";
    for (let cycle = first; cycle < end; cycle++) {
      g.fillStyle = Math.round(at) === cycle ? color("on-cursor") : ink;
      g.fillText(String(cycle + 1), X(cycle) + column / 2, HEAD / 2 + 1);
    }
    const flag = (text: string, cycle: number, leftward: boolean) => {
      if (!seen(cycle) || X(cycle) + column / 2 < names || X(cycle) > width) return; // its own column is out of view
      const length = g.measureText(text).width + 14;
      const x = leftward ? Math.max(names, X(cycle) + column - length) : Math.min(X(cycle), width - length);
      g.fillStyle = wrong;
      g.fillRect(x, HEAD - 1, length, FLAGS - 4);
      g.beginPath();
      g.moveTo(X(cycle) + column / 2 - 5, above - 6);
      g.lineTo(X(cycle) + column / 2 + 5, above - 6);
      g.lineTo(X(cycle) + column / 2, above);
      g.fill();
      g.fillStyle = paper;
      g.textAlign = "left";
      g.fillText(text, x + 7, HEAD + FLAGS / 2 - 2);
    };
    if (effect && effect.cycle !== caught?.cycle) flag(flagOf(effect), effect.cycle, true);
    if (caught) flag("caught", caught.cycle, false);

    g.fillStyle = paper;
    g.fillRect(0, 0, names, height);
    g.textAlign = "left";
    g.save();
    g.beginPath();
    g.rect(0, above, names - 6, height);
    g.clip();
    for (let r = firstRow; r < endRow; r++) {
      const { cells, pc } = rows[r];
      g.fillStyle = cells[0].cycle <= cursor && lastOf(rows[r]) >= cursor ? ink : muted;
      g.fillText(nameOf(pc, program), 2, Y(r) + CELL / 2 + 0.5);
    }
    g.restore();
    g.fillStyle = paper;
    g.fillRect(0, 0, names, above);
    g.fillStyle = muted;
    g.fillText("cycle", 2, HEAD / 2 + 1);
    g.fillStyle = ink;
    g.fillRect(names - 1, 0, 1, height);
    g.fillRect(0, above - 1, width, 1);
  });

  /** Scroll so that the cursor and the instructions in flight are in view. */
  function follow(share: number) {
    if (!run) return;
    const room = box.clientWidth - names;
    const { effect, caught } = run.marks;
    const both = caught && effect && at > caught.cycle - 1 && at <= caught.cycle; // keep the first moment in view next to the second
    const right = (Math.min(both ? caught.cycle : at + 1, run.count - 1) + 1) * column - room;
    const left = Math.max(0, both ? Math.min(at - 1, effect.cycle) : at - 1) * column;
    box.scrollLeft = Math.max(right, Math.min(box.scrollLeft, left));
    const busy = rows.flatMap((row, r) => (row.cells[0].cycle <= cursor && lastOf(row) >= cursor ? [r] : []));
    if (!busy.length) return;
    const bottom = (busy[busy.length - 1] + 1) * ROW - (box.clientHeight - top());
    const target = Math.min(busy[0] * ROW, Math.max(bottom, box.scrollTop));
    box.scrollTop += (target - box.scrollTop) * share;
  }

  function fit() {
    if (!run) return;
    const g = canvas.getContext("2d")!;
    g.font = "12px 'Martian Mono', monospace";
    const longest = Math.max(...rows.map((row) => g.measureText(nameOf(row.pc, run!.program)).width));
    column = box.clientWidth < 500 ? 40 : 48;
    names = Math.round(Math.min(longest + 14, box.clientWidth * 0.42));
    sheet.style.width = `${names + run.count * column}px`;
    sheet.style.height = `${top() + rows.length * ROW + 4}px`;
    canvas.style.width = `${box.clientWidth}px`;
    canvas.style.height = `${box.clientHeight}px`;
    follow(1);
    paint();
  }

  box.addEventListener("scroll", paint, { passive: true });
  new ResizeObserver(fit).observe(box);
  document.fonts.ready.then(fit);
  canvas.onclick = (event) => {
    const cycle = Math.floor((event.offsetX - names + box.scrollLeft) / column);
    if (run && event.offsetX > names && cycle < run.count) select(cycle);
  };

  return {
    box,
    show(cycles: Cycle[], count: number, program: Program, marks: Marks) {
      run = { cycles, count, program, marks };
      rows = timeline(cycles.slice(0, count));
      box.scrollLeft = box.scrollTop = 0;
      fit();
    },
    move(to: number) {
      const from = at;
      cancelAnimationFrame(frame);
      cursor = to;
      const began = performance.now();
      const step = (now: number) => {
        const share = motionless.matches || Math.abs(to - from) !== 1 ? 1 : Math.min(1, Math.max(0, now - began) / 180);
        at = from + (to - from) * share;
        follow(share);
        paint();
        if (share < 1) frame = requestAnimationFrame(step);
      };
      step(began);
      canvas.setAttribute("aria-label", `Timing diagram of ${rows.length} instructions over ${run?.count} cycles, with the cursor at cycle ${to + 1}. The line of text above it says what happens in that cycle.`);
    },
  };
}
