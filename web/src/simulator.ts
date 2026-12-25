// One Web Worker per core. A core is downloaded the first time that it is asked for.
import type { Cycle } from "./core";

const base = new URL(import.meta.env.BASE_URL, location.href).href;

interface Waiting {
  resolve(cycles: Cycle[]): void;
  reject(error: Error): void;
}

class Simulator {
  private worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  private waiting = new Map<number, Waiting>();
  private next = 0;

  constructor(private name: string) {
    this.worker.onmessage = ({ data }) => {
      const { resolve, reject } = this.waiting.get(data.id)!;
      this.waiting.delete(data.id);
      if (data.cycles) resolve(data.cycles);
      else this.fail(data.error, reject);
    };
    this.worker.onerror = (event) => this.fail(event.message || "the worker did not start");
  }

  // A browser may remember a failed import, so the next try gets a new worker.
  private fail(reason: string, reject?: Waiting["reject"]) {
    cores.delete(this.name);
    this.worker.terminate();
    const error = new Error(`wasm/${this.name}: ${reason}`);
    reject?.(error);
    for (const other of this.waiting.values()) other.reject(error);
    this.waiting.clear();
  }

  run(words: number[]): Promise<Cycle[]> {
    return new Promise((resolve, reject) => {
      this.waiting.set(++this.next, { resolve, reject });
      this.worker.postMessage({ id: this.next, url: `${base}wasm/${this.name}.mjs`, words });
    });
  }
}

const cores = new Map<string, Simulator>();

/** Run a program on a core: "clean", or the id of a bug. */
export function simulate(name: string, words: number[]): Promise<Cycle[]> {
  if (!cores.has(name)) cores.set(name, new Simulator(name));
  return cores.get(name)!.run(words);
}
