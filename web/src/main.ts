import { check } from "./check";
import { coverage } from "./coverage";
import { fill } from "./dom";
import { results } from "./hunt";
import { workbench } from "./workbench";
import "./style.css";

const at = <Type extends HTMLElement>(id: string) => document.getElementById(id) as Type;
const { open } = workbench(at("pipeline"), at("waveforms"), at<HTMLButtonElement>("break"), at("hint"));

// The rest of the page loads after the CPU is on screen.
open().then(async () => {
  await Promise.all([
    fill(at("coverage"), "the coverage", () => coverage((program) => open(program, true))),
    fill(at("results"), "the results", results),
    fill(at("check"), "the checks", check),
  ]);
  if (location.hash.length > 1) document.getElementById(location.hash.slice(1))?.scrollIntoView();
});
