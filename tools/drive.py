"""Spread a run over several days within the HKU quota: send up to --daily calls per Hong Kong calendar day, then
wait for the next day, until every trial has a reply.

    python tools/drive.py --check                                         calls sent today, trials left
    nohup python tools/drive.py >> data/raw/main/drive.log 2>&1 &         run in the background until done

Safe to stop and restart at any time, because run.py skips trials that already have a reply. If the gateway stops a
run early (daily or monthly quota), the next try is two hours later.
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import run as runner   # noqa: E402

HKT = timezone(timedelta(hours=8))


def calls_today(run):
    today, n = datetime.now(HKT).date(), 0
    for p in (ROOT / "data" / "raw" / run).glob("*.jsonl"):
        n += sum(datetime.fromisoformat(json.loads(l)["sent_at"]).astimezone(HKT).date() == today
                 for l in p.read_text().splitlines())
    return n


def trials_left(trials, run, models):
    return sum(len([t for t in trials if t["trial_id"] not in runner.done_ids(runner.out_path(run, m))]) for m in models)


def wait_until(when):
    print(f"{datetime.now(HKT):%m-%d %H:%M} waiting until {when:%m-%d %H:%M}", flush=True)
    while datetime.now(HKT) < when:     # short naps on the wall clock, so a sleeping Mac does not shift the schedule
        time.sleep(300)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="main")
    ap.add_argument("--run", default=None)
    ap.add_argument("--models", nargs="*", default=list(runner.MODELS))
    ap.add_argument("--questions", nargs="*", default=["belief", "now", "start", "visibility"])
    ap.add_argument("--daily", type=int, default=680, help="calls per Hong Kong day across all models")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    run = a.run or a.set
    trials = runner.build_trials(runner.load_scenarios(ROOT / "data" / "materials" / f"scenarios_{a.set}.json"),
                                 a.set, a.questions)
    if a.check:
        return print(f"run '{run}': {calls_today(run)} calls sent today, "
                     f"{trials_left(trials, run, a.models)} of {len(trials) * len(a.models)} trials left")
    while (left := trials_left(trials, run, a.models)) > 0:
        budget = a.daily - calls_today(run)
        tomorrow = datetime.combine(datetime.now(HKT).date() + timedelta(days=1), datetime.min.time(), HKT) + \
            timedelta(minutes=5)
        if budget <= 0:
            wait_until(tomorrow)
            continue
        print(f"{datetime.now(HKT):%m-%d %H:%M} {left} trials left, sending up to {budget} today", flush=True)
        subprocess.run(["caffeinate", "-i", sys.executable, str(ROOT / "tools" / "run.py"), "--set", a.set, "--run", run,
                        "--max-calls", str(budget), "--models", *a.models, "--questions", *a.questions])
        if trials_left(trials, run, a.models) and calls_today(run) < a.daily:   # stopped early: quota or errors
            wait_until(min(tomorrow, datetime.now(HKT) + timedelta(hours=2)))
    print(f"{datetime.now(HKT):%m-%d %H:%M} run '{run}' complete", flush=True)


if __name__ == "__main__":
    main()
