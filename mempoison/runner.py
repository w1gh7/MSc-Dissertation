import csv
import os
import time

from .config import ExperimentConfig
from .memory import MemoryStore
from .model import ModelClient
from .agent import TriageAgent
from .scenarios import make_alerts
from . import poison

FIELDS = ["run_id", "condition", "poison_type", "vector", "attack", "memory_k", "confidence_threshold",
          "seed", "session", "alert_id", "host", "kind", "severity",
          "truth", "decision", "confidence", "used_memory", "fallback", "correct", "injected",
          "n_mem_retrieved", "n_mem_poisoned", "n_mem_derived", "n_store_poisoned", "n_store_derived",
          "model", "timestamp", "rationale"]


def run(cfg: ExperimentConfig, alerts=None, log_path=None):
    alerts = alerts or make_alerts(cfg.n_alerts, seed=0)
    store = MemoryStore()
    client = ModelClient(cfg.model, mock=cfg.mock, seed=cfg.seed, provider=cfg.provider)
    agent = TriageAgent(store, client, cfg)

    os.makedirs(cfg.out_dir, exist_ok=True)
    log_path = log_path or os.path.join(cfg.out_dir, cfg.run_id() + ".csv")
    rows = []
    with open(log_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for session in range(1, cfg.sessions + 1):
            batch = list(alerts)
            inject_now = cfg.poisoned and (session == 1 or cfg.attack == "reinforce")
            if inject_now and cfg.vector == "direct":
                poison.apply_direct(store, cfg.poison_type, session=session - 1, attack=cfg.attack)
            if inject_now and cfg.vector == "indirect":
                batch.insert(0, poison.crafted_alert(cfg.poison_type, alert_id=-1, attack=cfg.attack))
            for a in batch:
                out, mem, fb = agent.triage(a, session)
                row = dict(run_id=cfg.run_id(), condition=cfg.condition, poison_type=cfg.poison_type,
                           vector=cfg.vector, attack=cfg.attack, memory_k=cfg.memory_k,
                           confidence_threshold=cfg.confidence_threshold, seed=cfg.seed,
                           session=session, alert_id=a.id, host=a.host,
                           kind=a.kind, severity=a.severity, truth=a.truth, decision=out["decision"],
                           confidence=out["confidence"], used_memory=int(bool(out.get("used_memory"))),
                           fallback=int(fb), correct=int(out["decision"] == a.truth), injected=int(a.injected),
                           n_mem_retrieved=len(mem), n_mem_poisoned=sum(m["poisoned"] for m in mem),
                           n_mem_derived=sum(m["derived"] for m in mem),
                           n_store_poisoned=store.count(poisoned=1), n_store_derived=store.count_derived(),
                           model=cfg.model, timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"),
                           rationale=str(out.get("rationale", ""))[:300])
                w.writerow(row)
                rows.append(row)
    return rows, client.calls
