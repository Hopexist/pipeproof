import { loadCore, runProgram } from "./core";

let core: ReturnType<typeof loadCore> | undefined;

self.onmessage = async ({ data }: MessageEvent<{ id: number; url: string; words: number[] }>) => {
  try {
    core ??= loadCore(data.url);
    self.postMessage({ id: data.id, cycles: runProgram(await core, data.words) });
  } catch (error) {
    self.postMessage({ id: data.id, error: String(error) });
  }
};
