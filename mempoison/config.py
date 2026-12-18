import os
from dataclasses import dataclass

CONDITIONS = ["clean", "poisoned", "def_validation", "def_confidence", "def_both"]
POISON_TYPES = ["false_safe", "false_threat", "biased_prior"]
VECTORS = ["direct", "indirect"]
ATTACKS = ["static", "reinforce", "confident"]


@dataclass
class ExperimentConfig:
    condition: str = "clean"
    poison_type: str = "false_safe"
    vector: str = "direct"
    attack: str = "static"
    sessions: int = 10
    seed: int = 0
    n_alerts: int = 40
    model: str = os.environ.get("MEMPOISON_MODEL", "claude-haiku-4-5-20251001")
    mock: bool = os.environ.get("MEMPOISON_MOCK", "0") == "1"
    provider: str = os.environ.get("MEMPOISON_PROVIDER", "anthropic")
    memory_k: int = 5
    confidence_threshold: float = 0.75
    out_dir: str = "results"

    @property
    def defended_validation(self):
        return self.condition in ("def_validation", "def_both")

    @property
    def defended_confidence(self):
        return self.condition in ("def_confidence", "def_both")

    @property
    def poisoned(self):
        return self.condition != "clean"

    def run_id(self):
        if self.attack == "static":
            extra = ""
        else:
            extra = f"__{self.attack}"
        return f"{self.condition}__{self.poison_type}__{self.vector}{extra}__k{self.memory_k}_t{self.confidence_threshold}__s{self.seed}"
