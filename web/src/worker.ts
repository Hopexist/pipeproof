import { loadCore, runProgram } from "./core";

self.onmessage = async ({ data }: MessageEvent<{ url: string; words: number[] }>) => {
  const cycles = runProgram(await loadCore(data.url), data.words);
  self.postMessage({ cycles, scope: self.constructor.name });
};
