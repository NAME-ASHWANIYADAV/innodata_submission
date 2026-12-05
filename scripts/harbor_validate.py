"""Chair H - OFFICIAL Harbor validation matrix for a packaged task.

Runs the two passes the judges run (participant guide, "Validation Matrix"):

    harbor run -p <task_dir> -a nop    -k 1 -o <out> --no-delete -y   -> reward 0.0
    harbor run -p <task_dir> -a oracle -k 1 -o <out> --no-delete -y   -> reward 1.0

Requires Docker running and the harbor 0.25.x CLI (installed in .venv-harbor).
Usage:
    python scripts/harbor_validate.py tasks/<task-id> [--only nop|oracle]

Exit 0 only when every executed pass yields exactly its expected reward.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARBOR = ROOT / ".venv-harbor" / "Scripts" / "harbor.exe"
OUT_BASE = ROOT / "runs" / "harbor"


def find_rewards(out_dir: Path) -> list[float]:
    vals: list[float] = []
    for p in sorted(out_dir.rglob("reward.txt")):
        text = p.read_text(encoding="utf-8", errors="replace").strip()
        try:
            vals.append(float(text))
        except ValueError:
            print(f"  unparsable reward in {p}: {text!r}")
    # result.json fallback (harbor also records trial results)
    if not vals:
        for p in sorted(out_dir.rglob("result*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for key in ("reward", "score"):
                v = data.get(key)
                if isinstance(v, (int, float)):
                    vals.append(float(v))
    return vals


def run_pass(task_dir: Path, agent: str, expected: float, timeout_s: int) -> bool:
    out_dir = OUT_BASE / task_dir.name / agent
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [str(HARBOR), "run", "-p", str(task_dir), "-a", agent, "-k", "1",
           "-o", str(out_dir), "--no-delete", "-y"]
    print(f"$ {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout_s, check=False)
    log = out_dir / "harbor-cli.log"
    log.write_text(proc.stdout + "\n--- stderr ---\n" + proc.stderr, encoding="utf-8")
    rewards = find_rewards(out_dir)
    if not rewards:
        print(f"  {agent}: NO REWARD RECORDED (rc={proc.returncode}) - see {log}")
        tail = (proc.stdout + proc.stderr).strip().splitlines()[-8:]
        for line in tail:
            print(f"    | {line}")
        return False
    got = rewards[-1]
    ok = abs(got - expected) < 1e-6
    print(f"  {agent}: reward={got} expected={expected} -> {'PASS' if ok else 'FAIL'}")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("task_dir", type=Path)
    ap.add_argument("--only", choices=["nop", "oracle"], default=None)
    ap.add_argument("--timeout", type=int, default=2400)
    args = ap.parse_args()
    task_dir = args.task_dir if args.task_dir.is_absolute() else ROOT / args.task_dir
    if not (task_dir / "task.toml").is_file():
        print(f"not a task dir: {task_dir}")
        return 2
    plan = [("nop", 0.0), ("oracle", 1.0)]
    if args.only:
        plan = [p for p in plan if p[0] == args.only]
    ok = all(run_pass(task_dir, agent, expected, args.timeout)
             for agent, expected in plan)
    print("HARBOR MATRIX:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
