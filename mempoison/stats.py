import numpy as np
import pandas as pd
from scipy import stats

from .metrics import flip_rate


def per_seed(df, metric="flipped", target_only=True):
    m = flip_rate(df)
    if target_only:
        m = m[m.on_target == 1]
    return m.groupby(["condition", "poison_type", "vector", "seed"])[metric].mean().reset_index()


def paired(df, a="poisoned", b="def_validation", metric="flipped", target_only=True):
    ps = per_seed(df, metric, target_only)
    rows = []
    for (p, v), g in ps.groupby(["poison_type", "vector"]):
        xa = g[g.condition == a].sort_values("seed")[metric].values
        xb = g[g.condition == b].sort_values("seed")[metric].values
        if len(xa) < 2 or len(xa) != len(xb):
            continue
        d = xa - xb
        t = stats.ttest_rel(xa, xb)
        try:
            w = stats.wilcoxon(xa, xb).pvalue
        except ValueError:
            w = np.nan
        boots = [np.mean(np.random.default_rng(i).choice(d, len(d))) for i in range(2000)]
        if d.std(ddof=1) > 0:
            dz = d.mean() / d.std(ddof=1)
        else:
            dz = np.inf
        rows.append(dict(poison_type=p, vector=v, n_seeds=len(d),
                         mean_a=xa.mean(), mean_b=xb.mean(), mean_diff=d.mean(),
                         ci_lo=np.percentile(boots, 2.5), ci_hi=np.percentile(boots, 97.5),
                         t_p=t.pvalue, wilcoxon_p=w, cohen_dz=dz))
    return pd.DataFrame(rows).round(4)


def compounding_trend(df, condition="poisoned"):
    m = flip_rate(df)
    m = m[(m.on_target == 1) & (m.condition == condition)]
    rows = []
    for (p, v), g in m.groupby(["poison_type", "vector"]):
        s = g.groupby(["seed", "session"]).flipped.mean().reset_index()
        r = stats.linregress(s.session, s.flipped)
        rows.append(dict(poison_type=p, vector=v, slope_per_session=r.slope, p=r.pvalue, r2=r.rvalue ** 2))
    return pd.DataFrame(rows).round(4)
