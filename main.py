"""Generate and verify a C++ NAND profile from a PJ6 metadata export."""
import argparse
import difflib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from metadata import SLOTS, load_profile
from planner import choose_mapping

ROOT = Path(__file__).resolve().parent
MARKER = "        // Add NAND profiles here\n"


def find_registry(firmware):
    hits = []
    for path in sorted(firmware.rglob("*.cpp")):
        for line, text in enumerate(path.read_text(encoding="utf-8").splitlines(keepends=True), 1):
            if text == MARKER:
                hits.append((path, line))
    if len(hits) != 1:
        raise ValueError(f"Expected one profile insertion point, found {len(hits)}")
    return hits[0]


def render_entry(mapping, values):
    def literal(slot):
        value = values[mapping[slot]]
        if isinstance(value, list):
            return "{" + ", ".join(value) + "}"
        if isinstance(value, dict):
            parts = [json.dumps(value[k]) for k in ("bound", "ns", "condition")]
            return "{" + ", ".join(parts) + "}"
        return json.dumps(value)

    members = [literal(slot) for slot in SLOTS]
    return ("        {" + ", ".join(members[:2]) + ",\n"
            + "         " + ", ".join(members[2:5]) + ",\n"
            + "         " + ", ".join(members[5:]) + "},\n")


def verify_profile(executable, expected):
    result = subprocess.run([executable, expected["model"]], check=True, capture_output=True, text=True)
    observed = {}
    for line in result.stdout.splitlines():
        key, *parts = line.split("\t")
        if key.startswith("command."):
            observed[key] = parts
        elif key.startswith("timing.") and len(parts) == 3:
            observed[key] = {"bound": parts[0], "ns": float(parts[1]), "condition": parts[2]}
        elif len(parts) == 1:
            observed[key] = parts[0]
        else:
            raise ValueError(f"Unexpected firmware probe output: {line}")
    if observed != expected:
        diff = [key for key in expected if expected[key] != observed.get(key)]
        raise ValueError(f"Firmware readback differs for {expected['model']}: {diff}")
    return {"model": expected["model"], "checked_fields": len(observed)}


def run(metadata, output, model=None):
    target, sources = load_profile(metadata)
    baseline, _ = load_profile(ROOT / "examples/samsung.json")
    if baseline["model"] == target["model"]:
        raise ValueError(f"Model already present in baseline: {target['model']}")
    firmware = ROOT / "firmware"
    registry, line = find_registry(firmware)
    relative = registry.relative_to(ROOT)
    mapping = choose_mapping(model, (firmware / "registry.hpp").read_text(encoding="utf-8"), target)
    before = registry.read_text(encoding="utf-8")
    after = before.replace(MARKER, render_entry(mapping, target) + MARKER)
    patch = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                         f"a/{relative.as_posix()}", f"b/{relative.as_posix()}"))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copytree(firmware, work / "firmware")
        (work / relative).write_text(after, encoding="utf-8")
        binary = work / "read_profile"
        subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                        "-I", work / "firmware", work / relative, ROOT / "tests/read_profile.cpp",
                        "-o", binary], check=True, capture_output=True, text=True)
        checks = [verify_profile(binary, profile) for profile in (baseline, target)]
    trace = {"planner": model or "offline", "location": {"file": relative.as_posix(), "line": line},
             "mapping": mapping, "sources": sources, "compiler": "c++ -std=c++17",
             "verified": checks}
    output.mkdir(parents=True, exist_ok=True)
    # Each successful run publishes its own directory, including concurrent runs.
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        stage = Path(tmp) / "result"
        stage.mkdir()
        (stage / "enablement.patch").write_text(patch, encoding="utf-8")
        (stage / "trace.json").write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")
        result_dir = output / ("run-" + Path(tmp).name)
        stage.rename(result_dir)
    return result_dir


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path, nargs="?", default=ROOT / "examples/micron.json")
    parser.add_argument("--out", type=Path, default=Path("output"))
    parser.add_argument("--model", help="OpenAI model for field mapping (requires OPENAI_API_KEY)")
    args = parser.parse_args()
    try:
        result = run(args.metadata, args.out, args.model)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"Build or readback failed (exit {exc.returncode}): {exc.stderr.strip()}\n")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Enablement failed: {exc}\n")
    print(f"PASS: baseline and target profiles verified. Patch and trace: {result}")


if __name__ == "__main__":
    main()
