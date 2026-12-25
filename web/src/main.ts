import { check } from "./check";
import { coverage } from "./coverage";
import { el, fill } from "./dom";
import { bugHunt, results } from "./hunt";
import { workbench, type Place } from "./workbench";
import "./style.css";

let place: Partial<Place> = {};

function open(to: Partial<Place>) {
  place = to;
  if (location.hash === "#pipeline") show();
  else location.hash = "pipeline";
}

const VIEWS = {
  pipeline: { title: "Pipeline and waveforms", view: () => workbench(place) },
  coverage: { title: "Coverage", view: () => coverage((program) => open({ program })) },
  hunt: { title: "Bug hunt", view: () => bugHunt(open) },
  results: { title: "Results", view: results },
  check: { title: "Check everything", view: check },
};

const nav = document.querySelector("nav")!;
const main = document.querySelector("main")!;
nav.replaceChildren(...Object.entries(VIEWS).map(([id, { title }]) => el("a", { href: `#${id}` }, title)));

function show() {
  const id = (location.hash.slice(1) in VIEWS ? location.hash.slice(1) : "pipeline") as keyof typeof VIEWS;
  for (const a of nav.querySelectorAll("a")) {
    if (a.hash === `#${id}`) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  fill(main, "this page", VIEWS[id].view);
}

window.addEventListener("hashchange", show);
show();
