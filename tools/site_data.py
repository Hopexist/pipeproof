"""Export the directed programs and their golden traces for the website, into web/public/data/."""

import json
import re
from dataclasses import astuple, fields
from pathlib import Path

from asm import assemble
from model.rv32i import Retire, Rv32i

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "public" / "data"


def program(path):
    source = path.read_text(encoding="utf-8")
    words = assemble(source)
    golden = [[int(value) for value in astuple(record)] for record in Rv32i(words).run(1000)]
    count = re.search(r"# hand count: cycles=(\d+) retired=(\d+)", source)
    return {
        "name": path.stem,
        "source": source,
        "words": words,
        "golden": golden,
        "handCount": count and {"cycles": int(count[1]), "retired": int(count[2])},
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    programs = [program(path) for path in sorted((ROOT / "programs").glob("*.s"))]
    data = {"fields": [field.name for field in fields(Retire)], "programs": programs}
    (OUT / "programs.json").write_text(json.dumps(data), encoding="utf-8")
    print(f"{len(programs)} programs, {sum(len(p['golden']) for p in programs)} golden records")


if __name__ == "__main__":
    main()
