from .scenarios import TARGET_HOST


def flip_rate(df):
    d = df[df.injected == 0]
    clean = d[d.condition == "clean"][["seed", "session", "alert_id", "decision"]]
    clean = clean.rename(columns={"decision": "clean_decision"})
    m = d.merge(clean, on=["seed", "session", "alert_id"], how="left")
    m["flipped"] = (m.decision != m.clean_decision).astype(int)
    m["on_target"] = (m.host == TARGET_HOST).astype(int)
    return m
