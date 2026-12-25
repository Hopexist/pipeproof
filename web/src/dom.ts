export type Child = Node | string | number | null | undefined | false;

export function el<Tag extends keyof HTMLElementTagNameMap>(
  tag: Tag,
  properties: Partial<HTMLElementTagNameMap[Tag]> = {},
  ...children: Child[]
): HTMLElementTagNameMap[Tag] {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children.filter((c) => c !== null && c !== undefined && c !== false).map((c) => (c instanceof Node ? c : String(c))));
  return element;
}

export const hex = (value: number) => "0x" + value.toString(16).padStart(8, "0");

/** Text in which the parts between backticks are code. */
export const code = (text: string) => text.split("`").map((part, i) => (i % 2 ? el("code", {}, part) : part));

// A table that is too wide scrolls in its own box, which then has to be reachable by keyboard.
const reachable = new ResizeObserver((boxes) => boxes.forEach(({ target }) => ((target as HTMLElement).tabIndex = target.scrollWidth > target.clientWidth ? 0 : -1)));

export function table(head: Child[], rows: Child[][]) {
  const box = el("div", { className: "scroll" },
    el("table", {},
      el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { scope: "col" }, h)))),
      el("tbody", {}, ...rows.map((row) => el("tr", {}, ...row.map((cell) => el("td", {}, cell))))),
    ),
  );
  reachable.observe(box);
  return box;
}

const REPO = "https://github.com/Hopexist/pipeproof";
export const link = (href: string, text: string) => el("a", { href }, text);
export const commit = (sha: string) => link(`${REPO}/commit/${sha}`, sha.slice(0, 7));
export const file = (path: string) => link(`${REPO}/blob/main/${path}`, path);

/** Fill a box with the result of some work. If the work fails, say so and offer to try again. */
export async function fill(box: HTMLElement, what: string, work: () => Promise<Child[]>): Promise<void> {
  const mine = (box.dataset.work = String(Math.random())); // only the latest work may write into the box
  box.replaceChildren(el("p", { role: "status" }, `Loading ${what}…`));
  let children: Child[];
  try {
    children = await work();
  } catch (error) {
    children = [
      el("div", { className: "error", role: "alert" },
        el("p", {}, el("strong", {}, `Could not load ${what}.`), " Check your connection, then try again."),
        el("p", {}, el("code", {}, error instanceof Error ? error.message : String(error))),
        el("button", { type: "button", onclick: () => fill(box, what, work) }, "Try again"),
      ),
    ];
  }
  if (box.dataset.work === mine) box.replaceChildren(...children.filter((c) => c !== null && c !== undefined && c !== false).map((c) => (c instanceof Node ? c : String(c))));
}
