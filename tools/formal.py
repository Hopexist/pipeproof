"""Prove the ALU and the hazard unit, and show that the proofs can fail: make formal

The unmodified RTL must pass, with every cover reached. Each listed bug in a proved file must then
break one of the assertions named in bugs/catalogue.yaml. An error from the tool is never a pass.
"""

import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

import report

ROOT = Path(__file__).resolve().parent.parent
PROOFS = {"rtl/alu.sv": "alu", "rtl/hazard_unit.sv": "hazard"}


def run(job):
    """Return (outcome, assertions or covers named, whether that is what we want, log)."""
    label, proof, task, patch, expected = job
    copy = ROOT / "build" / "formal" / f"{label}_{proof}_{task}"
    shutil.rmtree(copy, ignore_errors=True)
    for folder in ("rtl", "formal"):
        shutil.copytree(ROOT / folder, copy / folder)
    if patch:
        subprocess.run(["patch", "-p1", "--fuzz=0", "-i", str(patch)], cwd=copy, check=True, capture_output=True)
    command = ["sby", "-f", f"{proof}.sby", task]
    log = subprocess.run(command, cwd=copy / "formal", capture_output=True, text=True, timeout=600).stdout
    outcome = (re.findall(r"DONE \((\w+)", log) or ["no result"])[-1]
    found = set(re.findall(r"Assert failed in \w+: (\w+)" if task == "prove" else r"Reached cover statement .*: (\w+)", log))
    if patch:
        good = outcome == "FAIL" and found and found <= set(expected)
    elif task == "cover":
        declared = set(re.findall(r"(c_\w+): *cover", (ROOT / "formal" / f"{proof}_formal.sv").read_text()))
        good = outcome == "PASS" and found == declared
    else:
        good = outcome == "PASS"
    return outcome, sorted(found), good, log


def main():
    bugs = yaml.safe_load((ROOT / "bugs" / "catalogue.yaml").read_text(encoding="utf-8"))
    jobs = [("clean", proof, task, None, None) for proof in PROOFS.values() for task in ("prove", "cover")]
    jobs += [
        (bug["id"], PROOFS[bug["file"]], "prove", ROOT / "bugs" / f"{bug['id']}.patch", bug["proof"])
        for bug in bugs
        if bug["file"] in PROOFS
    ]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        results = list(pool.map(run, jobs))
    for (label, proof, task, *_), (outcome, found, good, log) in zip(jobs, results):
        print(f"{'ok ' if good else 'BAD'} {label:5} {proof:6} {task:5} {outcome:4} {', '.join(found)}")
        if not good:
            print(log)
    keys = ("target", "proof", "task", "outcome", "found", "good")
    report.write("formal", {"runs": [dict(zip(keys, (*job[:3], *result[:3]))) for job, result in zip(jobs, results)]})
    if not all(good for _, _, good, _ in results):
        sys.exit("formal: something above is not as it must be")


if __name__ == "__main__":
    main()
