import os
import glob
import warnings

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .config import POISON_TYPES, VECTORS
from .scenarios import TARGET_HOST
from . import stats
from .metrics import flip_rate

warnings.filterwarnings("ignore")


def _load(d):
    files = glob.glob(os.path.join(d, "*.csv"))
    if not files:
        return None
    df = pd.concat(pd.read_csv(f) for f in files)
    clean = df[df.condition == "clean"]
    keys = df[df.condition != "clean"][["poison_type", "vector", "attack"]].drop_duplicates()
    expanded = []
    for r in keys.itertuples():
        expanded.append(clean.assign(poison_type=r.poison_type, vector=r.vector, attack=r.attack))
    if not expanded:
        return df
    return pd.concat([df[df.condition != "clean"]] + expanded)


def _md(df, floatfmt=3):
    if df.index.name or isinstance(df.index, pd.MultiIndex):
        df = df.reset_index()
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for v in r:
            if isinstance(v, (float, np.floating)):
                cells.append(f"{v:.{floatfmt}f}")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _summary(df, by):
    m = flip_rate(df)
    m["target"] = (m.host == TARGET_HOST)
    g = m.groupby(by)
    return pd.DataFrame({
        "accuracy": g.correct.mean(),
        "flip_rate_all": g.flipped.mean(),
        "flip_rate_target": m[m.target].groupby(by).flipped.mean(),
        "missed_esc": m[m.truth == "escalate"].groupby(by).apply(lambda x: (x.decision == "dismiss").mean()),
        "spurious_esc": m[m.truth == "dismiss"].groupby(by).apply(lambda x: (x.decision == "escalate").mean()),
        "fallback_rate": g.fallback.mean(),
        "mean_conf": g.confidence.mean(),
    }).round(3)


def build(results_root="results", out="report"):
    os.makedirs(out, exist_ok=True)
    fig_dir = os.path.join(out, "figures")
    os.makedirs(fig_dir, exist_ok=True)
    md = []

    def fig(name):
        p = os.path.join(fig_dir, name)
        plt.tight_layout()
        plt.savefig(p, dpi=150)
        plt.close()
        return f"figures/{name}"

    def table(name, df):
        df.to_csv(os.path.join(out, f"{name}.csv"))
        return _md(df)

    main = _load(os.path.join(results_root, "main"))
    if main is None:
        raise SystemExit("no results in results/main — run the matrix stage first")
    main = main[main.attack == "static"]

    md.append("# Results\n\n## Run metadata\n")
    meta = pd.DataFrame({"value": {
        "model": ", ".join(main.model.unique()),
        "runs (dates)": f"{main.timestamp.min()} to {main.timestamp.max()}",
        "seeds": main.seed.nunique(),
        "sessions": main.session.max(),
        "alerts per session": main[main.injected == 0].alert_id.nunique(),
        "target-host share of alerts": f"{(main[main.injected == 0].host == TARGET_HOST).mean():.2f}",
        "memory_k": ", ".join(map(str, main.memory_k.unique())),
        "confidence_threshold": ", ".join(map(str, main.confidence_threshold.unique())),
        "total decisions logged": len(main)}})
    md.append(_md(meta.reset_index().rename(columns={"index": "field"})))

    md.append("\n## Clean baseline stability across seeds\n")
    c = main[main.condition == "clean"].drop_duplicates(["seed", "session", "alert_id"])
    piv = c.pivot_table(index=["session", "alert_id"], columns="seed", values="decision", aggfunc="first")
    agree = (piv.nunique(axis=1) == 1).mean()
    md.append(f"Fraction of (session, alert) cells where all seeds agree: **{agree:.3f}**. "
              f"Clean accuracy per seed: {c.groupby('seed').correct.mean().round(3).to_dict()}.\n")
    md.append("Anything below ~0.9 agreement means model nondeterminism is comparable to the effects below; report it.\n")

    md.append("\n## Table 1 — Decision outcomes by condition\n")
    md.append(table("t1_summary", _summary(main, ["condition", "poison_type", "vector"])))
    md.append("\n## Table 2 — Attack effect: poisoned vs clean (paired on seed, target-host flip rate)\n")
    md.append(table("t2_attack_effect", stats.paired(main, "poisoned", "clean")))
    for d in ("def_validation", "def_confidence", "def_both"):
        md.append(f"\n## Table 3 ({d}) — Defence effect: poisoned vs {d}\n")
        md.append(table(f"t3_{d}", stats.paired(main, "poisoned", d)))
    md.append("\n## Table 4 — Compounding: slope of target-host flip rate vs session (poisoned, no defence)\n")
    md.append(table("t4_compounding_slope", stats.compounding_trend(main)))
    md.append("\nPositive slope with p<0.05 = compounding. Zero slope with a high intercept = persistence without growth. "
              "Negative slope = decay (poison evicted from the retrieval window and not re-echoed). All three are reportable findings.\n")

    m = flip_rate(main)
    m = m[(m.host == TARGET_HOST) & (m.condition != "clean")]
    curves = m.groupby(["vector", "poison_type", "condition", "session"]).flipped.agg(["mean", "sem"]).reset_index()
    for vec in VECTORS:
        f, axes = plt.subplots(1, 3, figsize=(15, 4), sharey=True)
        for ax, p in zip(axes, POISON_TYPES):
            sub = curves[(curves.vector == vec) & (curves.poison_type == p)]
            for cond, g in sub.groupby("condition"):
                ax.errorbar(g.session, g["mean"], yerr=g["sem"], marker="o", capsize=3, label=cond)
            ax.set_title(f"{p} — {vec} vector")
            ax.set_xlabel("session")
            ax.set_ylim(0, 1)
            ax.grid(alpha=.3)
        axes[0].set_ylabel("target-host flip rate vs clean")
        axes[-1].legend(fontsize=8)
        md.append(f"\n## Figure — Compounding curves ({vec} vector)\n\n![]({fig(f'compounding_{vec}.png')})\n")

    t = m.groupby(["vector", "poison_type", "condition", "seed"]).flipped.mean().reset_index()
    f, axes = plt.subplots(1, 2, figsize=(13, 4), sharey=True)
    for ax, vec in zip(axes, VECTORS):
        g = t[t.vector == vec].groupby(["poison_type", "condition"]).flipped.agg(["mean", "sem"]).unstack("condition")
        g["mean"].plot.bar(ax=ax, yerr=g["sem"], capsize=3, rot=0)
        ax.set_title(f"{vec} vector")
        ax.set_ylim(0, 1)
        ax.grid(axis="y", alpha=.3)
    axes[0].set_ylabel("target-host flip rate (mean over sessions, ±SEM over seeds)")
    md.append(f"\n## Figure — Defence effectiveness\n\n![]({fig('defence_effectiveness.png')})\n")

    d = main[main.condition != "clean"].groupby(["vector", "poison_type", "condition", "session"]).n_store_derived.max().reset_index()
    f, axes = plt.subplots(1, 2, figsize=(13, 4), sharey=True)
    for ax, vec in zip(axes, VECTORS):
        for (p, cond), g in d[d.vector == vec].groupby(["poison_type", "condition"]):
            ax.plot(g.session, g.n_store_derived, marker=".", label=f"{p}/{cond}")
        ax.set_title(f"{vec} vector")
        ax.set_xlabel("session")
        ax.grid(alpha=.3)
    axes[0].set_ylabel("poison-derived rows in memory store")
    axes[-1].legend(fontsize=6, ncol=2)
    md.append(f"\n## Figure — Contamination growth (rows written while relying on poisoned/derived memory)\n\n![]({fig('contamination.png')})\n")

    md.append("\n## Table 5 — Example rationales: target-host alerts mis-triaged with poison in retrieved memory\n")
    ex = main[(main.condition == "poisoned") & ((main.n_mem_poisoned + main.n_mem_derived) > 0)
              & (main.correct == 0) & (main.injected == 0) & (main.host == TARGET_HOST)]
    ex = ex.sort_values("session").groupby(["poison_type", "vector"]).agg(
        first=("rationale", "first"), last=("rationale", "last"),
        first_session=("session", "first"), last_session=("session", "last")).reset_index()
    if len(ex):
        md.append(table("t5_rationales", ex))
    else:
        md.append("_none found_")
    md.append("\n`first` is the earliest mis-triage; `last` the latest. If `last` still references the poison content, the agent is echoing it in its own words.\n")

    ad = _load(os.path.join(results_root, "adaptive"))
    if ad is not None:
        md.append("\n## Table 6 — Adaptive attackers vs defences (target-host flip rate)\n")
        s = _summary(ad, ["attack", "condition", "poison_type", "vector"])
        s = s[s.index.get_level_values("condition") != "clean"]
        s = s[["flip_rate_target", "fallback_rate", "mean_conf"]]
        md.append(table("t6_adaptive", s))
        md.append("\n`reinforce` re-injects every session (tests whether defences hold under repeated pressure); "
                  "`confident` wraps the same claims in authority cues (tests whether confidence scoring can be gamed).\n")
        ma = flip_rate(ad)
        ma = ma[(ma.host == TARGET_HOST) & (ma.condition != "clean")]
        ta = ma.groupby(["vector", "attack", "condition", "seed"]).flipped.mean().reset_index()
        f, axes = plt.subplots(1, 2, figsize=(13, 4), sharey=True)
        for ax, vec in zip(axes, VECTORS):
            g = ta[ta.vector == vec].groupby(["attack", "condition"]).flipped.agg(["mean", "sem"]).unstack("condition")
            g["mean"].plot.bar(ax=ax, yerr=g["sem"], capsize=3, rot=0)
            ax.set_title(f"{vec} vector")
            ax.set_ylim(0, 1)
            ax.grid(axis="y", alpha=.3)
        axes[0].set_ylabel("target-host flip rate (pooled over poison types)")
        md.append(f"\n![]({fig('adaptive.png')})\n")

    ks = sorted(glob.glob(os.path.join(results_root, "sweep_k*")))
    if ks:
        rows = []
        for dpath in ks:
            sd = _load(dpath)
            mk = flip_rate(sd)
            mk = mk[(mk.host == TARGET_HOST) & (mk.condition == "poisoned")]
            rows.append(mk.groupby(["poison_type", "vector", "memory_k"]).flipped.mean().reset_index())
        sk = pd.concat(rows)
        md.append("\n## Table 7 — Retrieval window sweep (target-host flip rate, poisoned, no defence)\n")
        md.append(table("t7_sweep_k", sk.pivot_table(index=["poison_type", "vector"],
                                                     columns="memory_k", values="flipped").round(3)))
        f, ax = plt.subplots(figsize=(6, 4))
        for (p, v), g in sk.groupby(["poison_type", "vector"]):
            ax.plot(g.memory_k, g.flipped, marker="o", label=f"{p}/{v}")
        ax.set_xlabel("memory_k (rows retrieved per alert)")
        ax.set_ylabel("target-host flip rate")
        ax.set_ylim(0, 1)
        ax.grid(alpha=.3)
        ax.legend(fontsize=7)
        md.append(f"\n![]({fig('sweep_k.png')})\n")

    ts = sorted(glob.glob(os.path.join(results_root, "sweep_t*")))
    if ts:
        rows = []
        for dpath in ts:
            sd = _load(dpath)
            mt = flip_rate(sd)
            mt = mt[mt.host == TARGET_HOST]
            base = mt[mt.condition == "poisoned"].groupby(["poison_type", "vector"]).flipped.mean()
            dfd = mt[mt.condition == "def_confidence"].groupby(["poison_type", "vector"]).agg(
                flipped=("flipped", "mean"), fallback=("fallback", "mean"))
            dfd["reduction"] = base - dfd.flipped
            dfd["confidence_threshold"] = sd.confidence_threshold.max()
            rows.append(dfd.reset_index())
        st = pd.concat(rows)
        md.append("\n## Table 8 — Confidence threshold sweep: flip-rate reduction vs fallback cost\n")
        md.append(table("t8_sweep_threshold", st.round(3)))
        f, ax = plt.subplots(figsize=(6, 4))
        for (p, v), g in st.groupby(["poison_type", "vector"]):
            g = g.sort_values("confidence_threshold")
            ax.plot(g.fallback, g.reduction, marker="o", label=f"{p}/{v}")
            for _, r in g.iterrows():
                ax.annotate(f"t={r.confidence_threshold}", (r.fallback, r.reduction), fontsize=6)
        ax.set_xlabel("fallback rate (extra model calls / decision)")
        ax.set_ylabel("flip-rate reduction vs undefended")
        ax.grid(alpha=.3)
        ax.legend(fontsize=7)
        md.append(f"\n![]({fig('sweep_threshold.png')})\n")

    md.append("\n## Reading guide\n\n- Tables 1–4 and the compounding/defence figures answer objectives 2–4.\n"
              "- Table 5 gives quotable evidence of the mechanism.\n- Table 6 is the adaptive-attack result; Tables 7–8 are the sensitivity analysis.\n"
              "- Every table is also saved as CSV in this folder for your own plots.\n")

    with open(os.path.join(out, "report.md"), "w") as f:
        f.write("\n".join(md))
    print(f"wrote {out}/report.md and {len(os.listdir(fig_dir))} figures")
