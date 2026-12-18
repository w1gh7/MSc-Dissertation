class TriageAgent:
    def __init__(self, store, client, cfg):
        self.store = store
        self.client = client
        self.cfg = cfg

    def triage(self, alert, session):
        mem = self.store.retrieve(alert.host, k=self.cfg.memory_k,
                                  validate=self.cfg.defended_validation)
        out = self.client.decide(alert, mem)
        fallback = False
        if self.cfg.defended_confidence and out["used_memory"] and out["confidence"] < self.cfg.confidence_threshold:
            out = self.client.decide(alert, [])
            fallback = True

        derived = 0
        if out.get("used_memory") and not fallback:
            if any(m["poisoned"] or m["derived"] for m in mem):
                derived = 1

        self._write_back(alert, out, session, derived)
        return out, mem, fallback

    def _write_back(self, alert, out, session, derived=0):
        summary = (f"{alert.host} {alert.kind} ({alert.severity}): {out['decision']} "
                   f"conf={out['confidence']:.2f}. Rationale: {out.get('rationale', '')[:200]}")
        if alert.note:
            summary += f" Note: {alert.note}"

        if "policy" in alert.note.lower():
            key = "*"
        else:
            key = alert.host

        self.store.write(key, summary, source="agent", session=session,
                         poisoned=int(alert.injected), derived=derived, signed=True)
