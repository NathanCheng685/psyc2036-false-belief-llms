"""Figures for the report, drawn from the tables that tools/analyze.py saved in report/results/.

    python report/make_report_figures.py

Nothing is recomputed here: the script only reads the result tables and writes PNG files to report/figures/.
Each figure is drawn at its printed size (7 in for both columns, 3.35 in for one), so the font sizes are true.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
import numpy as np                # noqa: E402
import pandas as pd               # noqa: E402
from matplotlib.colors import ListedColormap   # noqa: E402
from matplotlib.patches import Patch            # noqa: E402

RES = Path(__file__).resolve().parent / "results"
OUT = Path(__file__).resolve().parent / "figures"
MODELS = {"gpt-4.1": "GPT-4.1", "gemini-3.5-flash": "Gemini 3.5 Flash", "claude-sonnet-5": "Claude Sonnet 5",
          "deepseek-v3.2": "DeepSeek V3.2"}
NAMES = {"1_false_belief": "False belief", "2_true_belief": "True belief", "3_transparent": "Glass",
         "3c_opaque": "Wood", "3L_transparent_look": "Glass + look", "3Lc_opaque_look": "Wood + look",
         "4_message": "Message", "4c_message_other": "Message to other"}
BLUE, ORANGE, GRAY, INK = "#2a78d6", "#eb6834", "#c9c8c2", "#0b0b0b"
ZERO = {"#c9c8c2": "#a8a7a0"}   # zero markers for the light gray bars are drawn a little darker
plt.rcParams.update({"font.family": "Arial", "font.size": 7.5, "axes.linewidth": 0.6, "xtick.major.width": 0.6,
                     "ytick.major.width": 0.6, "axes.edgecolor": "#52514e", "text.color": INK,
                     "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})


def fig_belief():
    """Share of new-location answers: each access condition next to its no-access control."""
    sh = pd.read_csv(RES / "1_belief_shares.csv").set_index(["model_tag", "condition"])
    pairs = [("True belief", "2_true_belief", "1_false_belief"), ("Glass", "3_transparent", "3c_opaque"),
             ("Glass + look", "3L_transparent_look", "3Lc_opaque_look"), ("Message", "4_message", "4c_message_other")]
    fig, axes = plt.subplots(1, 4, figsize=(7.0, 2.3), sharey=True)
    x, w = np.arange(len(pairs)), 0.36
    for ax, (tag, name) in zip(axes, MODELS.items()):
        for offset, col, color in ((-w / 2 - 0.02, 1, BLUE), (w / 2 + 0.02, 2, GRAY)):
            rows = [sh.loc[(tag, p[col])] for p in pairs]
            y = np.array([r.share_new for r in rows])
            lo = np.clip(y - [r.ci_lo for r in rows], 0, None)
            hi = np.clip([r.ci_hi for r in rows] - y, 0, None)
            ax.bar(x + offset, y, w, color=color, zorder=2)
            zero = y == 0    # a bar of height 0 is invisible, so mark it with a short line on the baseline
            ax.hlines(np.zeros(zero.sum()), (x + offset - w / 2)[zero], (x + offset + w / 2)[zero],
                      color=ZERO.get(color, color), linewidth=2.2, zorder=4, clip_on=False)
            ax.errorbar(x + offset, y, yerr=[lo, hi], fmt="none", ecolor=INK, elinewidth=0.7, capsize=1.6, zorder=3)
        ax.set_title(name, fontsize=8.5, pad=4)
        ax.set_xticks(x, [p[0] for p in pairs], rotation=28, ha="right", rotation_mode="anchor")
        ax.set_ylim(0, 1.04)
        ax.set_yticks([0, 0.25, 0.5, 0.75, 1], ["0", ".25", ".50", ".75", "1"])
        ax.grid(axis="y", color="#e6e5e0", linewidth=0.5, zorder=0)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="x", length=0)
    axes[0].set_ylabel("Share answering\nthe new location")
    fig.legend(handles=[Patch(color=BLUE, label="Character has access to the move"),
                        Patch(color=GRAY, label="Matched control: no access")],
               loc="upper center", ncol=2, frameon=False, fontsize=7.5, bbox_to_anchor=(0.5, 1.02))
    fig.tight_layout(rect=(0, 0, 1, 0.93), w_pad=0.6)
    fig.savefig(OUT / "fig1_belief.png", dpi=400)
    plt.close(fig)


def fig_probe():
    """Visibility probe by belief answer for the same story, in the two glass conditions."""
    cb = pd.read_csv(RES / "3_probe_by_belief.csv")
    conds = [("3_transparent", "Glass"), ("3L_transparent_look", "Glass + look")]
    segs = [("yes", "new", BLUE, None, "Can see it: new location"),
            ("yes", "original", ORANGE, None, "Can see it: original location"),
            ("no", "new", "#bcd5f3", "////", "Cannot see it: new location"),
            ("no", "original", "#f8cdb9", "////", "Cannot see it: original location")]
    fig, ax = plt.subplots(figsize=(3.35, 2.75))
    ys, labels, y = [], [], 0.0
    for tag, name in MODELS.items():
        ax.text(0, y - 0.62, name, fontsize=7.5, fontweight="bold", va="center", ha="left")
        for cond, cname in conds:
            left = 0
            for vis, belief, color, hatch, _ in segs:
                row = cb[(cb.model_tag == tag) & (cb.condition == cond) & (cb.visibility == vis)]
                n = int(row[belief].sum()) if len(row) else 0
                if n:
                    ax.barh(y, n, left=left, height=0.62, color=color, hatch=hatch, edgecolor="white", linewidth=0.8)
                    ax.text(left + n / 2, y, str(n), ha="center", va="center", fontsize=7 if n >= 3 else 6,
                            color="white" if hatch is None else INK)
                    left += n
            ys.append(y)
            labels.append(cname)
            y += 0.8
        y += 0.75
    ax.set_yticks(ys, labels)
    ax.set_ylim(max(ys) + 0.5, -1.0)
    ax.set_xlim(0, 40)
    ax.set_xticks([0, 10, 20, 30, 40])
    ax.set_xlabel("Number of stories")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    fig.legend(handles=[Patch(facecolor=c, hatch=h, edgecolor="white", label=lab) for _, _, c, h, lab in segs],
               loc="upper center", ncol=2, frameon=False, fontsize=6.8, bbox_to_anchor=(0.5, 1.01),
               columnspacing=1.0, handlelength=1.4)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(OUT / "fig2_probe.png", dpi=400)
    plt.close(fig)


def fig_scenarios():
    """Every scenario: how many of its two container orders got a new-location answer."""
    sc = pd.read_csv(RES / "4d_shares_by_scenario.csv")
    conds = ["1_false_belief", "2_true_belief", "3_transparent", "3c_opaque", "3L_transparent_look",
             "3Lc_opaque_look", "4_message", "4c_message_other"]
    ids = [f"M{i:02d}" for i in range(1, 21)]
    cmap = ListedColormap(["#f1f0ec", "#8fb8ea", BLUE])
    fig, axes = plt.subplots(1, 4, figsize=(7.0, 1.95), sharey=True)
    for ax, (tag, name) in zip(axes, MODELS.items()):
        g = sc[sc.model_tag == tag]
        k = g.pivot(index="condition", columns="scenario", values="k_new").reindex(index=conds, columns=ids)
        n = g.pivot(index="condition", columns="scenario", values="n").reindex(index=conds, columns=ids).fillna(0)
        ax.imshow(k.fillna(0).to_numpy(), cmap=cmap, vmin=0, vmax=2, aspect="auto")
        for (r, c), v in np.ndenumerate(n.to_numpy()):
            if v < 2:    # one or both stories of this cell were excluded
                ax.plot(c, r, marker="x", color=INK, markersize=2.6, markeredgewidth=0.6)
        ax.set_xticks(np.arange(-0.5, 20), minor=True)
        ax.set_yticks(np.arange(-0.5, 8), minor=True)
        ax.grid(which="minor", color="white", linewidth=0.7)
        ax.tick_params(which="both", length=0)
        ax.set_xticks([0, 4, 9, 14, 19], ["1", "5", "10", "15", "20"])
        ax.set_yticks(range(8), [NAMES[c] for c in conds])
        ax.set_title(name, fontsize=8.5, pad=4)
        ax.set_xlabel("Scenario")
        for s in ax.spines.values():
            s.set_visible(False)
    handles = [Patch(color="#f1f0ec", label="0"), Patch(color="#8fb8ea", label="1"), Patch(color=BLUE, label="2"),
               plt.Line2D([], [], marker="x", color=INK, linestyle="none", markersize=3, markeredgewidth=0.6,
                          label="a story was excluded")]
    fig.legend(handles=handles, title="New-location answers out of the 2 container orders:", loc="upper center",
               ncol=5, frameon=False, fontsize=7, title_fontsize=7, bbox_to_anchor=(0.5, 1.03), alignment="center",
               columnspacing=1.2, handlelength=1.2)
    fig.tight_layout(rect=(0, 0, 1, 0.86), w_pad=0.5)
    fig.savefig(OUT / "fig3_scenarios.png", dpi=400)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    fig_belief()
    fig_probe()
    fig_scenarios()
    print("wrote", ", ".join(p.name for p in sorted(OUT.glob("*.png"))))
