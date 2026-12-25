// The text after a catch, for readers who are not engineers. The sentences say what each bug broke; the values come from the run.
import type { Difference } from "./core";
import type { Program } from "./data";

export const BROKE: Record<string, string> = {
  B01: "We broke the rule that one register always reads as zero, so an instruction can see another number there.",
  B02: "We removed a shortcut that hands over fresh results, so an instruction can use an old value.",
  B03: "When two recent results are available, the CPU now uses the older one instead of the newer one.",
  B04: "We removed a safety pause, so one instruction reads a value before it's ready.",
  B05: "Halving a negative number by shifting its bits now loses the minus sign.",
  B06: "After a jump, the CPU should throw away two instructions that it fetched too early. Now it throws away only one.",
  B07: "One comparison now mistakes very large numbers for negative ones, so a jump can go the wrong way.",
  B08: "Loading a small negative number from memory now loses its minus sign.",
  B09: "One comparison now misreads negative numbers, so it can give the wrong answer.",
  B10: "The CPU should round an odd jump address down to an even one. Now it doesn't, so the jump fails.",
  B11: "We removed a shortcut that hands fresh results to memory, so an old value can be stored.",
  B12: "Reading a register at the moment it is updated now gives the old value.",
  X01: "The CPU now misreads the distance of very long jumps, so it carries on in the wrong place.",
  X04: "The CPU now stops because of a bad jump address, even when it doesn't take that jump.",
  X06: "The CPU now runs an invalid instruction that it should reject.",
};

/** What a caught instruction did, and what it should have done: a sentence, and a few words for the diagram. */
export function inWords({ expected, actual }: Difference, fields: string[], program: Program): { text: string; short: string } {
  if (!actual) return { text: "The CPU got stuck. The correct CPU carries on.", short: "stuck, should carry on" };
  if (!expected) return { text: "The CPU ran one more instruction. The correct CPU has stopped by now.", short: "should have stopped" };
  const [was, is] = [actual, expected].map((values) => (field: string) => values[fields.indexOf(field)]);
  const differs = (field: string) => was(field) !== is(field);
  const signed = (value: number) => String(value | 0).replace("-", "\u2212");
  if (differs("pc")) return { text: `It ran the instruction at address ${was("pc")}. The correct one is at address ${is("pc")}.`, short: `ran address ${was("pc")}, correct is ${is("pc")}` };
  if (was("trap") && !is("trap")) return { text: `It stopped the program. The correct CPU carries on at address ${is("next_pc")}.`, short: "stopped, should carry on" };
  if (is("trap") && !was("trap")) return { text: "It ran as if nothing was wrong. The correct CPU stops here.", short: "ran, should stop" };
  if (differs("next_pc")) return { text: `It carried on at address ${was("next_pc")}. The correct address is ${is("next_pc")}.`, short: `went to ${was("next_pc")}, correct is ${is("next_pc")}` };
  const value = ["mem_wdata", "rd_wdata"].find(differs);
  if (!value) return { text: "It used the wrong place for its result. The details are below.", short: "wrong place" };
  const load = (program.words[is("pc") / 4] & 0x7f) === 0x03;
  const did = value === "mem_wdata" ? "stored" : load ? "loaded" : "calculated";
  return { text: `It ${did} ${signed(was(value))}. The correct value is ${signed(is(value))}.`, short: `${did} ${signed(was(value))}, correct is ${signed(is(value))}` };
}
