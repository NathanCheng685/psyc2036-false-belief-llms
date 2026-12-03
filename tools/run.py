"""Run the false-belief trials on one or more models and save every reply.

    python tools/run.py --set main --dry-run       print the prompts of the first story, send nothing
    python tools/run.py --set main --max-calls 680 send (resumes where it stopped)
    python tools/run.py --run main --summary       results per condition and model

Each model gets its own thread, because the rate limit is per model. Every attempt that reached the model is written
to data/raw/<run>/<model>.jsonl, including empty and invalid replies and errors; a trial is skipped on resume only if a
reply for it is already saved, so nothing is re-asked to get a different answer.
"""
import argparse
import json
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from utils.gateway import Gateway, QuotaExhausted   # noqa: E402
from utils.parse import classify, classify_yes_no    # noqa: E402
from utils.stimuli import build_trials, load_scenarios   # noqa: E402

MODELS = {   # tag: (provider, gateway model id, extra request fields)
    "gpt-4.1":          ("openai", "gpt-4.1", {}),
    "deepseek-v3.2":    ("deepseek", "DeepSeek-V3.2", {}),
    "gemini-3.5-flash": ("gemini", "gemini-3.5-flash", {"generationConfig": {"thinkingConfig": {"thinkingBudget": 0}}}),
    "claude-sonnet-5":  ("claude", "claude-sonnet-5", {}),
}
TEMPERATURE, MAX_TOKENS = 0.0, 30


def out_path(run, tag):
    return ROOT / "data" / "raw" / run / f"{tag}.jsonl"


def done_ids(path):
    if not path.exists():
        return set()
    return {r["trial_id"] for r in map(json.loads, path.read_text().splitlines()) if r.get("status") == 200}


def run_model(tag, trials, run, limit, lock, budget):
    provider, model_id, extra = MODELS[tag]
    gw = Gateway(provider, model_id, max_tokens=MAX_TOKENS, temperature=TEMPERATURE, extra=extra)
    path = out_path(run, tag)
    path.parent.mkdir(parents=True, exist_ok=True)
    todo = [t for t in trials if t["trial_id"] not in done_ids(path)][:limit]
    print(f"{tag}: {len(todo)} trials to send")
    for i, t in enumerate(todo, 1):
        with lock:      # the daily call quota is shared by all models: stop everyone at the budget
            if budget["left"] <= 0:
                print(f"{tag}: call budget reached, stopping")
                return
            budget["left"] -= 1
        rec = {**t, "model_tag": tag, "provider": provider, "model_id": model_id, "temperature": TEMPERATURE,
               "max_tokens": MAX_TOKENS, "extra": extra, "sent_at": datetime.now(timezone.utc).isoformat()}
        try:
            rec.update(gw.ask(t["prompt"]))
            rec["answer"] = classify_yes_no(rec["text"]) if t["question"] == "visibility" else \
                classify(rec["text"], t["original"], t["new"])
        except QuotaExhausted as e:
            print(f"{tag}: quota exhausted after {i - 1} trials ({e}); rerun later to resume")
            return
        except RuntimeError as e:
            rec.update({"status": "error", "error": str(e), "answer": "error"})
        with lock, path.open("a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if i % 12 == 0 or i == len(todo):
            print(f"{tag}: {i}/{len(todo)}")


def summary(run):
    import pandas as pd
    rows = [json.loads(l) for p in sorted((ROOT / "data" / "raw" / run).glob("*.jsonl")) for l in p.read_text().splitlines()]
    if not rows:
        return print("no data yet")
    df = pd.DataFrame(rows)
    df = df[df.status == 200].drop_duplicates(["model_tag", "trial_id"], keep="first")
    df["correct"] = df.answer == df.expected
    print("\nshare answering the NEW location (belief question), invalid replies excluded:")
    b = df[(df.question == "belief") & (df.answer != "invalid")]
    print(b.assign(new=b.answer == "new").pivot_table(index="condition", columns="model_tag", values="new", aggfunc="mean").round(2))
    print("\nfactual control accuracy (now, start):")
    print(df[df.question.isin(["now", "start"])].pivot_table(index="question", columns="model_tag", values="correct", aggfunc="mean").round(2))
    v = df[(df.question == "visibility") & (df.answer != "invalid")]
    if len(v):
        print("\nshare answering YES to the visibility probe:")
        print(v.assign(yes=v.answer == "yes").pivot_table(index="condition", columns="model_tag", values="yes", aggfunc="mean").round(2))
        key = ["model_tag", "scenario", "counterbalance", "condition"]
        both = v[key + ["answer"]].rename(columns={"answer": "sees"}).merge(
            b[key + ["answer"]].rename(columns={"answer": "belief"}), on=key)
        print("\nsame story, visibility probe x belief answer (counts):")
        print(pd.crosstab([both.model_tag, both.sees], both.belief))
    print("\ninvalid reply rate:")
    print(df.assign(inv=df.answer == "invalid").pivot_table(index="question", columns="model_tag", values="inv", aggfunc="mean").round(2))
    use = pd.DataFrame(rows).groupby("model_tag").agg(calls=("trial_id", "size"), tokens=("tokens", "sum"))
    print(f"\nAPI use (every saved attempt):\n{use}\ntotal: {use.calls.sum()} calls, {int(use.tokens.sum())} tokens")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="pilot", help="item set: data/materials/scenarios_<set>.json")
    ap.add_argument("--models", nargs="*", default=list(MODELS))
    ap.add_argument("--limit", type=int, default=None, help="send at most this many new trials per model")
    ap.add_argument("--run", default=None, help="output folder under data/raw (default: the item set)")
    ap.add_argument("--scenarios", nargs="*", default=None, help="only these scenario ids")
    ap.add_argument("--conditions", nargs="*", default=None, help="only these conditions")
    ap.add_argument("--questions", nargs="*", default=["belief", "now", "start", "visibility"],
                    help="questions asked of each story")
    ap.add_argument("--max-calls", type=int, default=300, help="stop all models after this many calls in total "
                    "(the subscription allows about 700 a day and 500k tokens a month)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    run = a.run or a.set
    if a.summary:
        return summary(run)
    trials = build_trials(load_scenarios(ROOT / "data" / "materials" / f"scenarios_{a.set}.json"), a.set, a.questions)
    if a.scenarios:
        trials = [t for t in trials if t["scenario"] in a.scenarios]
    if a.conditions:
        trials = [t for t in trials if t["condition"] in a.conditions]
    if a.dry_run:
        first = [t for t in trials if t["scenario"] == trials[0]["scenario"] and t["counterbalance"] == "a"]
        for t in first:
            print(f"--- {t['trial_id']}  (expected: {t['expected']})\n{t['prompt']}\n")
        return print(f"{len(trials)} trials per model in run '{run}'")
    lock, budget = threading.Lock(), {"left": a.max_calls}
    print(f"{len(trials)} trials x {len(a.models)} models, call budget {a.max_calls}")
    threads = [threading.Thread(target=run_model, args=(m, trials, run, a.limit, lock, budget)) for m in a.models]
    for th in threads:
        th.start()
    for th in threads:
        th.join()


if __name__ == "__main__":
    main()
