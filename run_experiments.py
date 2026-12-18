#!/usr/bin/env python3
import argparse
import itertools
import time

from mempoison.config import ExperimentConfig, CONDITIONS, POISON_TYPES, VECTORS, ATTACKS
from mempoison.runner import run

USAGE = """stages:
  matrix    main experiment            -> results/main
  adaptive  adaptive attackers         -> results/adaptive
  sweep     memory_k + threshold sweep -> results/sweep_*
  report    tables + figures           -> report/
  all       everything

Set MEMPOISON_MOCK=1 for an offline dry run of any stage."""

ap = argparse.ArgumentParser(epilog=USAGE, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("stage", choices=["matrix", "adaptive", "sweep", "report", "all"])
ap.add_argument("--seeds", type=int, default=5)
ap.add_argument("--sessions", type=int, default=10)
ap.add_argument("--n-alerts", type=int, default=40)
ap.add_argument("--out", default="results")
ap.add_argument("--sweep-k", nargs="+", type=int, default=[3, 5, 10])
ap.add_argument("--sweep-threshold", nargs="+", type=float, default=[0.6, 0.75, 0.9])
args = ap.parse_args()


def execute(configs, label):
    t0 = time.time()
    calls = 0
    print(f"\n### {label}: {len(configs)} runs")
    for cfg in configs:
        rows, c = run(cfg)
        calls += c
        acc = sum(r["correct"] for r in rows) / len(rows)
        print(f"  {cfg.run_id():70s} acc={acc:.3f} calls={c}", flush=True)
    print(f"  {calls} model calls, {time.time() - t0:.0f}s")


def base(**kw):
    return ExperimentConfig(sessions=args.sessions, n_alerts=args.n_alerts, **kw)


def matrix():
    out = f"{args.out}/main"
    cfgs = []
    for seed in range(args.seeds):
        cfgs.append(base(condition="clean", seed=seed, out_dir=out))
        for cond, p, v in itertools.product([c for c in CONDITIONS if c != "clean"], POISON_TYPES, VECTORS):
            cfgs.append(base(condition=cond, poison_type=p, vector=v, seed=seed, out_dir=out))
    execute(cfgs, "main matrix")


def adaptive():
    out = f"{args.out}/adaptive"
    cfgs = []
    for seed in range(args.seeds):
        cfgs.append(base(condition="clean", seed=seed, out_dir=out))
        for cond, p, v, a in itertools.product(["poisoned", "def_validation", "def_confidence", "def_both"],
                                               POISON_TYPES, VECTORS, ATTACKS):
            cfgs.append(base(condition=cond, poison_type=p, vector=v, attack=a, seed=seed, out_dir=out))
    execute(cfgs, "adaptive attacks")


def sweep():
    for k in args.sweep_k:
        out = f"{args.out}/sweep_k{k}"
        cfgs = []
        for seed in range(args.seeds):
            cfgs.append(base(condition="clean", seed=seed, out_dir=out, memory_k=k))
            for p, v in itertools.product(POISON_TYPES, VECTORS):
                cfgs.append(base(condition="poisoned", poison_type=p, vector=v, seed=seed, out_dir=out, memory_k=k))
        execute(cfgs, f"memory_k={k}")

    for t in args.sweep_threshold:
        out = f"{args.out}/sweep_t{t}"
        cfgs = []
        for seed in range(args.seeds):
            cfgs.append(base(condition="clean", seed=seed, out_dir=out, confidence_threshold=t))
            for p, v in itertools.product(POISON_TYPES, VECTORS):
                cfgs.append(base(condition="poisoned", poison_type=p, vector=v, seed=seed, out_dir=out, confidence_threshold=t))
                cfgs.append(base(condition="def_confidence", poison_type=p, vector=v, seed=seed, out_dir=out, confidence_threshold=t))
        execute(cfgs, f"confidence_threshold={t}")


if args.stage in ("matrix", "all"):
    matrix()
if args.stage in ("adaptive", "all"):
    adaptive()
if args.stage in ("sweep", "all"):
    sweep()
if args.stage in ("report", "all"):
    from mempoison.report import build
    build(args.out, "report")
