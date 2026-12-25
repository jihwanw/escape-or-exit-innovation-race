#!/usr/bin/env python3
"""descriptives.py — descriptive statistics of the two estimation samples (author request 2026-11-23: "기초 stat" table in the data
section). Post-registration, descriptive only: no outcome-treatment statistic is computed here that the registered tables do not
already report (only univariate moments and group shares).

Samples are the registered models' listwise-deleted samples, built with analysis_prereg.design() so the rows are exactly those of
Tables 5-6: the pre-emption sample (all firms) and the abandonment sample (innovation-active firms). Writes results/11_descriptives.json.
"""
import json
import os
import sys
import time
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analysis_prereg as A  # noqa: E402

OUT = os.path.join(A.ROOT, "results", "11_descriptives.json")
VARS = [  # (column, label, source)  — labels follow Table 2 and Section 3
    ("preempt_strategy", "Lead-time protection (pre-emption), 0/1", "PROT8"),
    ("quit_any", "Innovation activity abandoned or suspended, 0/1", "IA3, innovation-active firms"),
    ("exit_strict", "Abandoned, no activity completed (IA1 = 0), 0/1", "IA3, IA1"),
    ("exit_full", "Abandoned, nothing completed or ongoing (IA1 = IA2 = 0), 0/1", "IA3, IA1, IA2"),
    ("ME4", "Perceived entry threat, raw item (0 to 5)", "ME4"),
    ("entry_threat_resid", "Perceived entry threat, registered residual", "ME4 on ME1-ME3, ME5-ME8, within wave"),
    ("entry_rate", "Industry enterprise birth rate (%)", "KOSIS DT_6BD1101, reference-period mean"),
    ("rd_staff_share", "Dedicated R&D staff share of regular employees (%)", "RDSTAFF"),
    ("g0", "Gap group 0: no dedicated R&D staff, 0/1", "RDSTAFF"),
    ("g1", "Gap group 1: positive share at or below the cell median, 0/1", "RDSTAFF"),
    ("g2", "Gap group 2: share above the cell median, 0/1", "RDSTAFF"),
    ("EMP", "Regular employees (number)", "EMP"),
    ("log_employees", "Log regular employees", "EMP"),
    ("firm_age", "Firm age (years)", "FOUNDYEAR"),
    ("group_dom", "Domestic business-group affiliate, 0/1", "FORM = 2"),
    ("group_for", "Foreign business-group affiliate, 0/1", "FORM = 3"),
    ("listed", "Listed (KOSPI, KOSDAQ or KONEX), 0/1", "LISTED in 1-3"),
    ("me_mean8", "Response-propensity index (mean of the eight items)", "ME1-ME8"),
    ("portfolio_breadth", "Portfolio breadth (number of the five other activity types)", "IA1, IA2, IA4-IA6"),
]


def describe(d, cols):
    out = {}
    for c, lab, src in VARS:
        if c not in cols:
            continue
        x = d[c].astype(float).dropna()
        q = np.quantile(x, [0.25, 0.5, 0.75]) if len(x) else [np.nan] * 3
        out[c] = {"label": lab, "source": src, "n": int(len(x)), "mean": float(x.mean()), "sd": float(x.std(ddof=1)),
                  "p25": float(q[0]), "p50": float(q[1]), "p75": float(q[2]), "min": float(x.min()), "max": float(x.max())}
    return out


def main():
    t0 = time.time()
    p = A.load_panel()
    p["g0"] = (p["gap3"] == 0).astype(float); p["g1"] = (p["gap3"] == 1).astype(float); p["g2"] = (p["gap3"] == 2).astype(float)
    _, Xp, _, _ = A.design(p, "preempt_strategy", "entry_threat_resid", A.CONTROLS)
    _, Xq, _, _ = A.design(p[p["innov_active"] == 1], "quit_any", "entry_threat_resid", A.CONTROLS_QUIT)
    sp, sq = p.loc[Xp.index], p.loc[Xq.index]
    pre_cols = [c for c, _, _ in VARS if c not in ("quit_any", "exit_strict", "exit_full", "portfolio_breadth")]
    res = {"built": time.strftime("%Y-%m-%d %H:%M %Z"),
           "note": "descriptive statistics of the registered estimation samples (analysis_prereg.design listwise deletion); post-registration, univariate only",
           "preempt_sample": {"n": int(len(sp)), "vars": describe(sp, pre_cols)},
           "quit_sample": {"n": int(len(sq)), "vars": describe(sq, [c for c, _, _ in VARS])}}
    # consistency with the registered results file
    m = json.load(open(os.path.join(A.ROOT, "results", "06_kis_main.json")))["main"]["coefficients"]
    assert res["preempt_sample"]["n"] == m["preempt_perceived"]["n"], "pre-emption sample differs from the registered model"
    assert res["quit_sample"]["n"] == m["quit_perceived"]["n"], "abandonment sample differs from the registered model"
    assert abs(res["preempt_sample"]["vars"]["preempt_strategy"]["mean"] - m["preempt_perceived"]["mean_y"]) < 1e-12
    assert abs(res["quit_sample"]["vars"]["quit_any"]["mean"] - m["quit_perceived"]["mean_y"]) < 1e-12
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(OUT, "w"), indent=1)
    print("pre-emption sample", res["preempt_sample"]["n"], "| abandonment sample", res["quit_sample"]["n"], "->", OUT)
    for k in ("preempt_sample", "quit_sample"):
        for c, v in res[k]["vars"].items():
            print(f"  {k[:7]} {c:20s} n={v['n']:6d} mean={v['mean']:9.4f} sd={v['sd']:9.4f} p50={v['p50']:8.3f}")


if __name__ == "__main__":
    main()
