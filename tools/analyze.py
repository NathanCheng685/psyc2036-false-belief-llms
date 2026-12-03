"""Planned analysis of the main run, following report/analysis-plan-2026-10-28.md.

    python tools/analyze.py            tables to report/results/*.csv, figure to report/results/belief_shares.png

Steps, numbered as in the plan: (1) share of valid, non-excluded belief replies naming the new location, with a 95%
Wilson interval; (2) the four paired contrasts per model, exact McNemar test with Holm correction within the model and
a Newcombe interval for the paired difference; (3) visibility probe by belief reply in the same story; (4) shares and
contrasts by container order, and leave-one-scenario-out contrasts; (5) control accuracy, probe accuracy, invalid
replies and exclusions per cell.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import proportion_confint

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from utils.parse import classify, classify_yes_no   # noqa: E402
from utils.stimuli import CONDITIONS                 # noqa: E402

MODELS = ["gpt-4.1", "gemini-3.5-flash", "claude-sonnet-5", "deepseek-v3.2"]
NAMES = {"gpt-4.1": "GPT-4.1", "gemini-3.5-flash": "Gemini 3.5 Flash", "claude-sonnet-5": "Claude Sonnet 5",
         "deepseek-v3.2": "DeepSeek V3.2"}
CONDS = list(CONDITIONS)
CONTRASTS = [("3_transparent", "3c_opaque"), ("3L_transparent_look", "3Lc_opaque_look"),
             ("4_message", "4c_message_other"), ("3L_transparent_look", "3_transparent")]
STORY = ["model_tag", "scenario", "counterbalance", "condition"]
OUT = ROOT / "report" / "results"


def load(run="main"):
    rows = [json.loads(l) for p in sorted((ROOT / "data" / "raw" / run).glob("*.jsonl")) for l in p.read_text().splitlines()]
    df = pd.DataFrame(rows)
    df = df[df.status == 200].drop_duplicates(["model_tag", "trial_id"], keep="first").copy()
    df["score"] = [classify_yes_no(r.text) if r.question == "visibility" else classify(r.text, r.original, r.new)
                   for r in df.itertuples()]
    if (df.score != df.answer).any():
        raise SystemExit("rescoring disagrees with the scores saved at run time")
    return df


def stories(df):
    """One row per story: belief, now, start and probe replies side by side, plus the exclusion flags."""
    s = df.pivot_table(index=STORY, columns="question", values="score", aggfunc="first").reset_index()
    s["bad_now"] = s["now"] != "new"
    s["bad_start"] = s["start"] != "original"
    s["excluded"] = s.bad_now | s.bad_start
    s["used"] = ~s.excluded & (s.belief != "invalid")
    s["new"] = (s.belief == "new").astype(int)
    return s


def wilson(k, n):
    return proportion_confint(k, n, method="wilson") if n else (np.nan, np.nan)


def newcombe_paired(a, b, c, d):
    """95% interval for p(test) - p(control) from paired counts (Newcombe 1998, method 10). a: both new, b: test only,
    c: control only, d: neither."""
    n = a + b + c + d
    p1, p2 = (a + b) / n, (a + c) / n
    l1, u1 = wilson(a + b, n)
    l2, u2 = wilson(a + c, n)
    den = np.sqrt(float((a + b) * (c + d) * (a + c) * (b + d)))
    phi = (a * d - b * c) / den if den else 0.0
    delta = p1 - p2
    lo = delta - np.sqrt(max((p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2, 0))
    hi = delta + np.sqrt(max((u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2, 0))
    return delta, lo, hi


def shares(s, by=()):
    rows = []
    for key, g in s[s.used].groupby(["model_tag", *by, "condition"]):
        k, n = int(g.new.sum()), len(g)
        lo, hi = wilson(k, n)
        rows.append({**dict(zip(["model_tag", *by, "condition"], key)), "k_new": k, "n": n, "share_new": k / n,
                     "ci_lo": lo, "ci_hi": hi})
    return pd.DataFrame(rows)


def contrast(s, model, test, ctrl, drop=None):
    g = s[(s.model_tag == model) & (s.scenario != drop)]
    w = g.pivot_table(index=["scenario", "counterbalance"], columns="condition", values="new")
    ok = g.pivot_table(index=["scenario", "counterbalance"], columns="condition", values="used")
    keep = ok[test].astype(bool) & ok[ctrl].astype(bool)
    t, c = w.loc[keep, test], w.loc[keep, ctrl]
    a, b, cc, d = int(((t == 1) & (c == 1)).sum()), int(((t == 1) & (c == 0)).sum()), \
        int(((t == 0) & (c == 1)).sum()), int(((t == 0) & (c == 0)).sum())
    p = binomtest(b, b + cc, 0.5).pvalue if b + cc else 1.0
    delta, lo, hi = newcombe_paired(a, b, cc, d) if keep.sum() else (np.nan,) * 3
    return {"model_tag": model, "contrast": f"{test} vs {ctrl}", "pairs": int(keep.sum()), "both_new": a,
            "test_only": b, "control_only": cc, "neither": d, "diff": delta, "diff_lo": lo, "diff_hi": hi, "p_exact": p}


def contrasts(s, models, drop=None):
    rows = []
    for m in models:
        block = [contrast(s, m, t, c, drop) for t, c in CONTRASTS]
        holm = multipletests([r["p_exact"] for r in block], method="holm")[1]
        rows += [{**r, "p_holm": ph} for r, ph in zip(block, holm)]
    return pd.DataFrame(rows)


def figure(sh, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels = ["1", "2", "3", "3c", "3L", "3Lc", "4", "4c"]
    test, ctrl, base = "#2a6fdb", "#9db8e8", "#7a7a7a"
    colors = [base, base, test, ctrl, test, ctrl, test, ctrl]
    fig, axes = plt.subplots(1, len(MODELS), figsize=(11, 3.1), sharey=True)
    for ax, m in zip(axes, MODELS):
        g = sh[sh.model_tag == m].set_index("condition").reindex(CONDS)
        x = np.arange(len(CONDS))
        ax.bar(x, g.share_new, color=colors, width=0.7)
        err = [(g.share_new - g.ci_lo).clip(lower=0), (g.ci_hi - g.share_new).clip(lower=0)]   # rounding at 0 and 1
        ax.errorbar(x, g.share_new, yerr=err, fmt="none", ecolor="#222",
                    elinewidth=0.8, capsize=2)
        ax.set_xticks(x, labels)
        ax.set_title(NAMES[m], fontsize=10)
        ax.set_ylim(0, 1.05)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8)
    axes[0].set_ylabel("Share naming the new location", fontsize=9)
    fig.supxlabel("Condition", fontsize=9)
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(color=base, label="Standard and true belief"), Patch(color=test, label="Access given"),
                        Patch(color=ctrl, label="Matched control")], loc="upper center", ncol=3, frameon=False,
               fontsize=8, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path, dpi=200)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = load()
    s = stories(df)
    models = [m for m in MODELS if m in set(s.model_tag)]

    sh = shares(s)                                                                         # 1
    sh.to_csv(OUT / "1_belief_shares.csv", index=False)
    figure(sh, OUT / "belief_shares.png")

    con = contrasts(s, models)                                                             # 2
    con.to_csv(OUT / "2_contrasts.csv", index=False)

    v = s[s.condition.isin(["3_transparent", "3L_transparent_look", "3c_opaque", "3Lc_opaque_look"])]  # 3
    pd.crosstab([v.model_tag, v.condition, v.visibility], v.belief.where(v.used, "excluded or invalid")) \
        .to_csv(OUT / "3_probe_by_belief.csv")

    shares(s, by=("counterbalance",)).to_csv(OUT / "4a_shares_by_order.csv", index=False)  # 4
    pd.concat([contrasts(s[s.counterbalance == o], models).assign(order=o) for o in "ab"]) \
        .to_csv(OUT / "4b_contrasts_by_order.csv", index=False)
    loo = pd.concat([contrasts(s, models, drop=sc).assign(dropped=sc) for sc in sorted(s.scenario.unique())])
    loo.to_csv(OUT / "4c_contrasts_leave_one_scenario_out.csv", index=False)
    shares(s, by=("scenario",)).to_csv(OUT / "4d_shares_by_scenario.csv", index=False)

    d = s.groupby(["model_tag", "condition"]).agg(                                          # 5
        stories=("belief", "size"), now_correct=("bad_now", lambda x: int((~x).sum())),
        start_correct=("bad_start", lambda x: int((~x).sum())), excluded_now=("bad_now", "sum"),
        excluded_start=("bad_start", "sum"), excluded_either=("excluded", "sum"),
        belief_invalid=("belief", lambda x: int((x == "invalid").sum())), used=("used", "sum")).reset_index()
    exp = {c: v for c, (_, _, v) in CONDITIONS.items()}
    probe = s[s.visibility.notna()].assign(ok=lambda x: x.visibility == x.condition.map(exp),
                                           inv=lambda x: x.visibility == "invalid")
    d = d.merge(probe.groupby(["model_tag", "condition"]).agg(probe_correct=("ok", "sum"), probe_invalid=("inv", "sum"))
                .reset_index(), how="left", on=["model_tag", "condition"])
    d.to_csv(OUT / "5_descriptives.csv", index=False)
    inv = df.assign(inv=df.score == "invalid").groupby(["model_tag", "question"]).inv.sum().unstack()
    inv.to_csv(OUT / "5_invalid_by_question.csv")

    pd.set_option("display.width", 160)
    print(sh.pivot(index="condition", columns="model_tag", values="share_new").reindex(CONDS)[models].round(2))
    print(con[["model_tag", "contrast", "pairs", "test_only", "control_only", "diff", "diff_lo", "diff_hi", "p_exact",
               "p_holm"]].round(3).to_string(index=False))
    print(d.to_string(index=False))
    print(inv)
    print(pd.crosstab([v.model_tag, v.condition, v.visibility], v.belief.where(v.used, "excl/inv")))


if __name__ == "__main__":
    main()
