#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JSON -> standalone LaTeX tables (booktabs) -> PDF in paper/tables_tex/. Reads ONLY results/*.json, prereg/*.json and
item_maps/*.json. ROUND_HALF_UP. Every cell traces to a JSON key. Compiled with xelatex (Korean wording in the variable table)."""
import json
import re
import os
import subprocess
import time
from decimal import ROUND_HALF_UP, Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TDIR = os.path.join(ROOT, "paper", "tables_tex")
os.makedirs(TDIR, exist_ok=True)
J = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))  # noqa: E731
import sys  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "agent_experiment"))
from race_env import THETA as ENV_THETA, OBS_NOISE as ENV_OBS_NOISE  # noqa: E402  (environment constants, never retyped)
WAVES = ["2022M", "2023S", "2024M", "2025S"]
ARMS = ["fable/en", "fable/ko", "gpt56/en", "gpt56/ko"]
ARML = {"fable/en": "Claude (fable-5), EN", "fable/ko": "Claude (fable-5), KO", "gpt56/en": "GPT-5.6, EN", "gpt56/ko": "GPT-5.6, KO"}


def r(x, nd=3, sign=False):
    if x is None:
        return "n/a"
    s = str(Decimal(str(x)).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))
    if sign and not s.startswith("-"):
        s = "+" + s
    return s


def p_floor_text(n_boot):
    """Smallest p-value a bootstrap with n_boot draws can resolve, 1/n_boot, printed to three decimals so that the printed bound is
    not below the true floor: 1/299 = 0.00334 -> '0.004' (half-up rounding would print 0.003, which is below the floor), 1/999 =
    0.001001 -> '0.001' (within 1 % of the floor). Focus review round 2 (gpt-6-astra, D1): 'p < 0.001' is not resolvable by 299 draws."""
    from decimal import ROUND_CEILING
    floor = 1.0 / n_boot
    half_up = Decimal(str(floor)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    if float(half_up) < floor * 0.99:
        return str(Decimal(str(floor)).quantize(Decimal("0.001"), rounding=ROUND_CEILING))
    return str(half_up)


def ptx(p, n_boot=999):
    """Bootstrap p-value text. p is an exceedance share over n_boot draws (analysis_prereg.wild_cluster_bootstrap_t: mean(|t*| >= |t0|),
    no +1 correction), so a zero count means p < 1/n_boot and is printed as that bound, not as '< 0.001' (which 299 draws cannot resolve)."""
    if p is None:
        return "n/a"
    floor = 1.0 / n_boot
    if p < floor * 0.99:
        return "$<$" + p_floor_text(n_boot)
    return r(p, 3)


def pt(t, key):
    """p-value text of one test dict written by analysis_prereg.wild_cluster_bootstrap_t. The draw count is the one the test itself
    recorded ('n_boot': 999 in run_hypotheses/run_placebos main, 299 in run_robustness and run_exploratory), never typed here; a
    missing key fails loudly rather than defaulting."""
    return ptx(t[key], t["n_boot"])


def esc(s):
    return str(s).replace("&", "\\&").replace("%", "\\%").replace("_", "\\_").replace("#", "\\#").replace("~", "\\textasciitilde{}")


PRE = r"""\documentclass[varwidth=\maxdimen,border=4pt]{standalone}
\usepackage{booktabs,array,fontspec}
\usepackage{xeCJK}
\setmainfont{Times New Roman}
\setCJKmainfont{Apple SD Gothic Neo}
\xeCJKsetup{CJKspace=true}
\renewcommand{\arraystretch}{1.12}
\begin{document}\small
"""
POST = "\n\\end{document}\n"


def write(name, body, size="\\small"):
    body = re.sub(r"@@([^@|]+)(?:\|([a-z_]+))?@@", lambda m: REF(m.group(1), m.group(2) or "main"), body)
    tex = PRE.replace("\\small", size) + body + POST
    path = os.path.join(TDIR, f"T_{name}.tex")
    open(path, "w", encoding="utf-8").write(tex)
    res = subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", f"T_{name}.tex"], cwd=TDIR, capture_output=True, text=True)
    ok = res.returncode == 0 and os.path.exists(os.path.join(TDIR, f"T_{name}.pdf"))
    for ext in (".aux", ".log"):
        p = os.path.join(TDIR, f"T_{name}{ext}")
        if ok and os.path.exists(p):
            os.remove(p)
    print(("OK   " if ok else "FAIL ") + f"T_{name}" + ("" if ok else "\n" + res.stdout[-1500:]))
    return ok



def REF(label, aux="main"):
    """Printed number of a LaTeX label, read from paper/<aux>.aux so that table notes never carry stale hard-coded numbers
    (2026-11-23: the theory and descriptive tables shifted the numbering). Run make_tables after one LaTeX pass."""
    path = os.path.join(ROOT, "paper", f"{aux}.aux")
    txt = open(path, encoding="utf-8").read()
    m = re.search(r"\\newlabel\{" + re.escape(label) + r"\}\{\{([^}]*)\}", txt)
    assert m, f"label {label} not in {aux}.aux"
    return m.group(1).replace("~", " ")

def tabular(cols, header, rows, notes=None):
    """Tabular saved in a box so that the notes paragraph takes exactly the tabular's width (standalone has no \\linewidth)."""
    out = ["\\newsavebox{\\tb}\\sbox{\\tb}{%", f"\\begin{{tabular}}{{{cols}}}", "\\toprule", " & ".join(header) + " \\\\", "\\midrule"]
    for row in rows:
        if row == "MIDRULE":
            out.append("\\midrule"); continue
        out.append(" & ".join(str(c) for c in row) + " \\\\")
    out.append("\\bottomrule")
    out.append("\\end{tabular}}")
    out.append("\\usebox{\\tb}")
    if notes:
        out.append(f"\\par\\vspace{{3pt}}\\parbox{{\\wd\\tb}}{{\\footnotesize {notes}}}")
    return "\n".join(out)


# ------------------------------------------------------------------------------------------------------------- tables
def t_variables():
    rows = []
    # Focus review round 10 (gpt-6-astra, M6): RDSTAFF's reference year per wave, from the item maps (codebook description "<year>년 기준" and the
    # questionnaire stem "특히, <year>년에 한해서는 ... 연구개발(R&D) 전담인력 비율(%)", asserted to agree; same rule as \RDStaffRefYear* in make_numbers.py).
    _yrs = []
    for _w in WAVES:
        _e = next(e for e in J("item_maps", f"item_map_{_w}.json")["items"] if e.get("construct_id") == "RDSTAFF")
        _mm = re.match(r"회사의 인력규모: (\d{4})년 기준 상용 근로자 중 연구개발 전담인력 비율", _e["item_text_ko"]); assert _mm, (_w, _e["item_text_ko"])
        assert f"특히, {_mm.group(1)}년에 한해서는" in _e["questionnaire_stem"], (_w, _e["questionnaire_stem"]); _yrs.append(_mm.group(1))
    RDYEARS = ", ".join(_yrs) + " for the four waves in order"
    # Role column (focus review round 2, E40): the seven other market-environment items are NOT separate regressors. Each enters (i) the
    # eight-item mean me_mean8 (the response-propensity index, the only market-environment control in analysis_prereg.CONTROLS) and
    # (ii) the within-wave regression that residualises the entry-threat item (load_kis_escape_exit.add_gate_a_variables: ME4 on the other
    # seven, entered separately). ME5 is also residualised the same way for the exploratory sigma tests; ME6/ME8 are the placebos.
    used = {"IA3": "Outcome: abandoned/suspended innovation activity (quit); routing: all firms answer (questionnaire filter)", "PROT8": "Outcome: lead-time protection (pre-emption); routing: all firms answer (questionnaire filter)", "ME4": "Treatment: perceived entry threat (within-wave residual on ME1 to ME3 and ME5 to ME8)",
            "RDSTAFF": "Gap proxy: dedicated R&D staff share in the last reference year of the wave (" + RDYEARS + ")", "RDEXP": "Exploratory gap proxy: R&D intensity (numerator; asked of innovation-active firms only)", "SALES": "Exploratory gap proxy: R&D intensity (denominator)",
            "ME1": "Index component; residualisation regressor (not a separate control)", "ME2": "Index component; residualisation regressor (not a separate control)", "ME3": "Index component; residualisation regressor (not a separate control)",
            "ME5": "Index component; residualisation regressor; exploratory treatment (own residual on the other seven, same recipe as ME4)",
            "ME6": "Index component; residualisation regressor; placebo (residual on the index, standardised)", "ME7": "Index component; residualisation regressor (not a separate control)", "ME8": "Index component; residualisation regressor; placebo (residual on the index, standardised)",
            "IA1": "Sample filter; portfolio breadth", "IA2": "Portfolio breadth", "IA4": "Portfolio breadth", "IA5": "Portfolio breadth", "IA6": "Portfolio breadth",
            "EMP": "Control: regular employees (log)", "FOUNDYEAR": "Control: firm age (reference year minus founding year)", "FORM": "Control: group affiliation", "LISTED": "Control: listing",
            "WEIGHT": "Robustness: sampling weights", "MF1": "Exploratory outcome: new-to-market product", "PI1": "Filter for MF1", "PI2": "Filter for MF1"}
    m = {w: J("item_maps", f"item_map_{w}.json") for w in WAVES}
    # English translations (user request 2026-11-18: the main-text table must be in English). item_maps/item_wording_en.json stores, per
    # construct, the Korean source string ('ko') and its translation ('en'); the generator asserts 'ko' against the item map so the
    # translation cannot drift from the printed questionnaire. The verbatim Korean stays in the item maps of the package (user request
    # 2026-11-18: no Korean characters anywhere in the manuscript).
    EN = J("item_maps", "item_wording_en.json")["items"]
    # RDEXP, SALES, FOUNDYEAR and WEIGHT added 2026-11-17 (focus review round 1, E13/E16): every variable a table or model uses has a row.
    order = ["IA3", "PROT8", "ME4", "RDSTAFF", "RDEXP", "SALES", "ME1", "ME2", "ME3", "ME5", "ME6", "ME7", "ME8", "IA1", "IA2", "IA4", "IA5", "IA6", "EMP", "FOUNDYEAR", "FORM", "LISTED", "WEIGHT", "MF1", "PI1", "PI2"]
    register_rows = []
    # Focus review round 9 (fable-5.1, E9/E12, Advisory 10): the routing printed for IA3 and PROT8 is the item maps' 'filter' field, which in all
    # four waves begins with the questionnaire's "all firms answer" instruction (Korean source string asserted here; IA3's filter continues with the
    # skip rule for firms answering 'no' to every activity item, which does not restrict who answers IA3).
    for cid in ("IA3", "PROT8"):
        for w in WAVES:
            _e = next(e for e in m[w]["items"] if e.get("construct_id") == cid)
            assert _e["filter"].startswith("\uc804 \uae30\uc5c5 \uc751\ub2f5"), (cid, w, _e["filter"])
    for cid in order:
        ents = {w: next((e for e in m[w]["items"] if e.get("construct_id") == cid), None) for w in WAVES}
        e24 = ents["2024M"] or next(v for v in ents.values() if v)
        varnames = "/".join(sorted({ents[w]["variable"] for w in WAVES if ents[w]}))
        if e24.get("item_text_questionnaire"):
            text, block = e24["item_text_questionnaire"], e24.get("questionnaire_block", "")
        else:  # register/list variable of the provision file: no questionnaire item; the codebook description is shown (item map 'source' says so)
            text, block = e24.get("item_text_ko"), "register"
            register_rows.append(cid)
        role = used[cid]
        if cid in ("FORM", "LISTED"):
            # Focus review round 3 (fable-5.1, E18): the Korean category labels of the two register items (item map 'values', printed codes of
            # the 2024M file; the 2023S file stores LISTED 'not applicable' as 9998, Appendix B) and the collapse into indicators as coded
            # (load_kis_escape_exit.py: listed = LISTED in {1, 2, 3}, missing stays missing; analysis_prereg.py: group_dom = FORM == 2,
            # group_for = FORM == 3, so code 1, independent firm, is the reference).
            vals_ko = [v.replace(chr(160), ' ') for v in e24['values']]
            assert EN[cid]['values_ko'] == vals_ko, cid
            text_ko_full = f"{text} ({' / '.join(vals_ko)})"
            text_en = f"{EN[cid]['en']} ({' / '.join(EN[cid]['values_en'])})"
            role = {"FORM": "Control: group affiliation; indicators for code 2 (domestic group) and code 3 (foreign group), code 1 (independent firm) the reference",
                    "LISTED": "Control: listing; 1 for codes 1 to 3 (KOSPI, KOSDAQ, KONEX), 0 for `not applicable', missing stays missing"}[cid]
        if cid not in ("FORM", "LISTED"):
            assert EN[cid]["ko"] == text, cid  # translation keyed to the printed Korean
            text_ko_full, text_en = text, EN[cid]["en"]
        # Main-text table in English only (user request 2026-11-18): Q-style names of the 2024/2025 files (the 2022/2023 question-number
        # names are in the item maps) and the block number in English; 'register' stays.
        _names = sorted({ents[w]["variable"] for w in ("2024M", "2025S") if ents[w]})
        _latin = [v for v in _names if not re.search(r"[\uac00-\ud7a3]", v)]
        _ko_waves = sorted({w[:4] for w in ("2024M", "2025S") if ents[w] and re.search(r"[\uac00-\ud7a3]", ents[w]["variable"])})
        varnames_q = "/".join(_latin) + (f" (+ a Korean-named column in the {' and '.join(_ko_waves)} file; item map)" if len(_latin) < len(_names) else "") if _latin else "(Korean-named column; item map)"
        block_en = block if block == "register" else "Block " + re.sub(r"^\s*문\s*", "", block).strip()
        rows.append([cid, esc(varnames_q), esc(text_en), esc(e24.get("short_label_en", "")), esc(block_en), esc(role)])
    body = tabular("l l p{5.2cm} p{4.2cm} l p{3.6cm}", ["Construct", "Variable (2024/2025 files)", "Questionnaire wording (English translation)", "English label", "Block", "Role"], rows,
                   notes=("English translation of the wording printed in the 2024 manufacturing questionnaire (the verbatim Korean wording of every item is recorded in the audited item maps in the reproduction package); the other three questionnaires differ only in the reference years. Variable names as in the 2024 and 2025 STEPI provision files (Q-style); the 2022 and 2023 files use question-number names with a Korean prefix meaning `question', listed in the item maps. "
                          + " and ".join(register_rows) + " are register fields of the provision files with no questionnaire item (block `register'); the codebook description is shown in place of questionnaire wording. "
                          "`Index component; residualisation regressor' means that the item enters the eight-item mean, which is the response-propensity control of every model, and the within-wave regression that residualises the entry-threat item on the other seven items; none of the seven enters a model as a separate regressor. "
                          "The protection-method items (block 2, PROT8) and the innovation-activity items (block 11, IA1 to IA6) are answered yes or no, printed as 1 = yes and 0 = no in all four questionnaires; the 2023 services file stores them as 1/2 and is recoded to the printed codes (Appendix B). "
                          "The reproduction package contains the full per-wave item maps with printed codes and observed values."))
    return write("variables", body, "\\footnotesize")



def t_descriptives():
    """Descriptive statistics of the two registered estimation samples (results/11_descriptives.json; author request 2026-11-23)."""
    D = J("results", "11_descriptives.json")
    P, Qs = D["preempt_sample"], D["quit_sample"]
    order = ["preempt_strategy", "quit_any", "exit_strict", "exit_full", "ME4", "entry_threat_resid", "entry_rate", "rd_staff_share", "g0", "g1", "g2",
             "EMP", "log_employees", "firm_age", "group_dom", "group_for", "listed", "me_mean8", "portfolio_breadth"]
    def cells(v, nd):
        return [r(v["mean"], nd), r(v["sd"], nd), r(v["p25"], nd), r(v["p50"], nd), r(v["p75"], nd)] if v else ["n/a"] * 5
    rows = []
    for c in order:
        vp, vq = P["vars"].get(c), Qs["vars"].get(c)
        lab = (vp or vq)["label"].replace("(0-5)", "(0 to 5)")  # display only (final dash-free wording, 2026-11-21); JSON label unchanged
        nd = 0 if c in ("EMP",) else (1 if c in ("firm_age", "entry_rate", "rd_staff_share") else 3)
        rows.append([esc(lab)] + cells(vp, nd) + cells(vq, nd))
    hdr = ["Variable", "Mean", "SD", "P25", "Median", "P75", "Mean", "SD", "P25", "Median", "P75"]
    body = ("\\newsavebox{\\tb}\\sbox{\\tb}{%\n\\begin{tabular}{p{6.4cm} rrrrr rrrrr}\n\\toprule\n"
            f" & \\multicolumn{{5}}{{c}}{{Pre-emption sample (all firms, n = {P['n']:,})}} & \\multicolumn{{5}}{{c}}{{Abandonment sample (innovation-active, n = {Qs['n']:,})}} \\\\\n"
            "\\cmidrule(lr){2-6}\\cmidrule(lr){7-11}\n" + " & ".join(hdr) + " \\\\\n\\midrule\n"
            + "\n".join(" & ".join(str(x) for x in row) + " \\\\" for row in rows)
            + "\n\\bottomrule\n\\end{tabular}}\n\\usebox{\\tb}\n"
            "\\par\\vspace{3pt}\\parbox{\\wd\\tb}{\\footnotesize Unweighted statistics of the registered models' estimation samples after listwise deletion "
            "(the rows of the confirmatory and coefficient tables of Section 5). The abandonment outcomes and portfolio breadth are defined for innovation-active firms only (n/a in the other cells). The perceived-threat residual "
            "has mean zero within wave over all firms; its mean in the innovation-active subsample is not zero. Items and codings: the variable table and Section 3. "
            "}")
    return write("descriptives", body, "\\footnotesize")

def t_base_rates():
    marg = J("results", "02_marginals.json"); bw = marg["A_outcome_base_rates"]["by_wave"]; pooled = marg["A_outcome_base_rates"]["pooled"]
    rows = []
    for w in WAVES:
        d = bw[w]
        rows.append([w, f"{d['preempt_strategy']['n']:,}", f"{d['quit_any']['n']:,}", f"{d['quit_any']['events']:,}", r(100 * d["quit_any"]["rate_unweighted"], 1), f"{d['preempt_strategy']['events']:,}", r(100 * d["preempt_strategy"]["rate_unweighted"], 1)])
    rows.append("MIDRULE")
    rows.append(["Pooled", f"{pooled['preempt_strategy']['n']:,}", f"{pooled['quit_any']['n']:,}", f"{pooled['quit_any']['events']:,}", r(100 * pooled["quit_any"]["rate_unweighted"], 1), f"{pooled['preempt_strategy']['events']:,}", r(100 * pooled["preempt_strategy"]["rate_unweighted"], 1)])
    body = tabular("l r r r r r r", ["Wave", "Firms", "Innovation-active", "Quit events", "Quit rate (\\%)", "Pre-emption events", "Pre-emption rate (\\%)"], rows,
                   notes="Quit = abandoned or suspended innovation activity (questionnaire block 11, item 3), defined for innovation-active firms; pre-emption = lead-time protection (block 2, item 8), all firms. Unweighted. ")  # circled digits dropped 2026-11-11: no glyph in the table fonts
    return write("base_rates", body)


def t_model_predictions():
    MP = J("results", "03_model_predictions.json"); mp = MP["decisions"]
    label = {"P1": "Threat raises leader acceleration (leader one stage from completion)", "P1_all": "Threat raises leader acceleration (all leaders)", "P1_far": "Threat raises leader acceleration (leader $\\geq$ 2 stages away)",
             "P2": "Threat raises laggard quitting", "P2_far": "Threat raises laggard quitting (laggard $\\geq$ 2 away)", "P3": "Quit effect of threat: laggard $>$ leader", "P3_near": "Quit effect: laggard $>$ leader (near)",
             "P4": "Acceleration effect: leader $>$ laggard", "P4_near": "Acceleration effect: leader $>$ laggard (near)", "P7": "Laggard quits more than leader (level inequality, averaged over $\\theta$)", "P8": "Threat raises leader's first-launch probability", "P8_near": "Threat raises first-launch (near)"}
    rows = []
    for pid, d in mp.items():
        if "share_informative_e2e" not in d:
            continue
        rows.append([esc(pid), label.get(pid, pid), f"{d['n_points']:,}", r(100 * d["share_informative_e2e"], 0), r(100 * d["e2e_holds_among_informative"], 0), r(100 * d["strict_holds_among_informative"], 0), "yes" if d["candidate"] else "no"])
    # H6 basis: the unconditional version of P1 under the main selection rule.
    # Informative-point shares were not computed for this version, so the row prints raw end-to-end shares.
    u = MP["theta"]["unconditional"]["welfare"]["P1"]
    rows.append("MIDRULE")
    rows.append(["P1 (uncond.)", "Threat raises leader acceleration with realised entries mixed into the outcome (unconditional version, leader one stage from completion; the basis of H6). End-point sign over all points: rises "
                 + f"{r(100 * u['end_to_end'].get('holds', 0), 0)}\\%, flat {r(100 * u['end_to_end'].get('flat', 0), 0)}\\%, falls {r(100 * u['end_to_end'].get('violated', 0), 0)}\\%.", f"{u['n_points']:,}", "n/a", "n/a", "n/a", "no$^{\\dagger}$"])
    # Focus review round 3 (fable-5.1, M3/D2): the two grid numbers quoted in Section 2.4 without a Table 1 row, the unconditional laggard
    # abandonment static (the sentence 'the laggard's abandonment rises in both versions') and the far leader's abandonment static (threat and
    # unconditional versions; no direction registered, 'direction': 0 in the JSON). Same JSON fields as the P1 (uncond.) row
    # (theta.<version>.welfare.<P>.end_to_end, raw shares over all points in the domain); no new computation.
    u2 = MP["theta"]["unconditional"]["welfare"]["P2"]
    rows.append(["P2 (uncond.)", "Threat raises laggard quitting with realised entries mixed into the outcome (unconditional version; the basis of the objective half of H2). End-point sign over all points: rises "
                 + f"{r(100 * u2['end_to_end'].get('holds', 0), 0)}\\%, flat {r(100 * u2['end_to_end'].get('flat', 0), 0)}\\%, falls {r(100 * u2['end_to_end'].get('violated', 0), 0)}\\%.", f"{u2['n_points']:,}", "n/a", "n/a", "n/a", "n/a$^{\\ddagger}$"])
    for ver, vl in (("threat", "threat"), ("unconditional", "uncond.")):
        lf = MP["theta"][ver]["welfare"]["P2L_far"]
        rows.append([f"P2L\\_far ({vl})", f"Leader's abandonment probability as $\\theta$ rises, leaders two or more stages from completion ({vl} version; reported in Section 2.4, no direction registered). End-point sign over all points: rises "
                     + f"{r(100 * lf['end_to_end'].get('up', 0), 0)}\\%, flat {r(100 * lf['end_to_end'].get('flat', 0), 0)}\\%, falls {r(100 * lf['end_to_end'].get('down', 0), 0)}\\%.", f"{lf['n_points']:,}", "n/a", "n/a", "n/a", "n/a$^{\\ddagger}$"])
    body = tabular("l p{7.2cm} r r r r l", ["Prediction", "Statement (threat version, $\\theta$: 0 $\\to$ 0.7)", "Grid points", "Informative (\\%)", "Sign holds (\\%)", "Monotone (\\%)", "Candidate"], rows,
                   notes=("Grid: 1,152 parameter points $\\times$ 6 $\\theta$ values $\\times$ 3 equilibrium-selection rules (parameter values, start positions and constraints in Table A.1); shares under the main (joint-payoff) rule. For a comparative static, `informative' = the outcome at $\\theta$ = 0.7 differs from the outcome at $\\theta$ = 0 by more than $10^{-6}$; "
                          "`sign holds' = the end-point difference has the predicted sign, among informative points; `monotone' = every step between adjacent $\\theta$ values is weakly in the predicted direction and the path is not flat, so at least one step is strict, among points whose path is not flat under that criterion (its denominator can exceed the end-point `informative' set because a path may return to its starting value or move by less than the end-point tolerance). "
                          "P7 is a level inequality, not a slope: the laggard's abandonment probability minus the leader's, averaged over the six $\\theta$ values, is `informative' when non-zero and `holds' when positive. "
                          "Candidate = sign holds $\\geq$ 90\\% of the end-point informative points and monotone $\\geq$ 50\\% of the step-wise non-flat points, end-point informative points $\\geq$ 20\\% of the domain, and sign holds $\\geq$ 90\\% under the leader- and follower-preferred rules as well; for P7 the two shares coincide because the classified quantity is the single averaged difference, so the monotone criterion is not a separate test there. "
                          "The rows below the rule report raw end-point shares over all points in the domain; informative-point shares were not computed for these versions. P1 (uncond.) is the unconditional version of P1 on which H6 rests ($^{\\dagger}$ not a candidate as a rise, and registered as `not +', no rise); "
                          "P2 (uncond.) is the unconditional version of P2, quoted in Section 2.4 for the laggard's abandonment rising in both versions and the basis of the objective half of H2, which extends the registered P2 to the entry rate without a separate screen; the two P2L\\_far rows are the far leader's abandonment static quoted in Section 2.4 ($^{\\ddagger}$ not evaluated as candidates; H2 is registered from the threat version P2 and no direction was registered for P2L\\_far). "))
    return write("model_predictions", body, "\\footnotesize")


def t_environment():
    B = J("results", "05_agent_stage_b.json"); mp = B["model_predictions"]
    cal = J("results", "05_stage_b_env_calibration.json"); env = cal["fixed"] | {"cA": cal["chosen_cA"]}  # model unit = 100억원 = 10 billion won
    bn = lambda x: r(x * 10, 1).rstrip("0").rstrip(".")
    rows = []
    for g, gl in ((0, "one stage behind (laggard)"), (1, "level"), (2, "one stage ahead (leader)")):
        for t in (0, 1):
            for n in (0, 1):
                c = mp[f"g{g}t{t}n{n}"]; u = c["unconditional"]; ne = c["no_entry_conditional"]
                rows.append([gl if (t == 0 and n == 0) else "", "yes" if t else "no", "yes" if n else "no", r(u["P_quit"], 2), r(u["P_accel"], 2), r(u["P_first"], 2), r(ne["P_quit"], 2), r(ne["P_accel"], 2), r(ne["P_first"], 2)])
        rows.append("MIDRULE")
    rows.pop()
    body = tabular("l c c r r r r r r", ["Agent position", "Threat", "Noise", "Quit", "Accel.", "First", "Quit", "Accel.", "First"], rows,
                   notes=(f"Model outcomes for the agent's seat in the calibrated Stage B environment ({env['K']} stages, {env['T']} periods; continue {bn(env['cC'])} billion won/{r(100 * env['pC'], 0)}\\%, "
                          f"accelerate {bn(env['cA'])} billion won/{r(100 * env['pA'], 0)}\\%; prizes {bn(env['V'])}/{bn(env['W'])}/{bn((env['V'] + env['W']) / 2)} billion won; "
                          f"entry {r(100 * ENV_THETA[1], 0)}\\% per period multiplying unfinished prizes by {env['lam']}; {r(100 * ENV_OBS_NOISE[1], 0)}\\% one-stage observation error). "
                          "Columns 4 to 6 unconditional; columns 7 to 9 conditional on no entry within the horizon. "))
    hdr = "\\multicolumn{3}{c}{} & \\multicolumn{3}{c}{Unconditional} & \\multicolumn{3}{c}{No entry within horizon} \\\\ \\cmidrule(lr){4-6}\\cmidrule(lr){7-9}\n"
    body = body.replace("\\toprule\n", "\\toprule\n" + hdr, 1)
    return write("environment", body)


def t_stage_cells(stage):
    S = J("results", "04_agent_stage_a.json") if stage == "A" else J("results", "05_agent_stage_b.json")
    rows = []
    for g, gl in ((0, "behind"), (1, "level"), (2, "ahead")):
        for t in (0, 1):
            for n in (0, 1):
                row = [gl if (t == 0 and n == 0) else "", "yes" if t else "no", "yes" if n else "no"]
                for arm in ARMS:
                    c = next(x for x in S["by_model_lang"][arm]["cells"] if x["gap"] == g and x["threat"] == t and x["noise"] == n)
                    if stage == "A":
                        row += [r(c["p_accel"], 2), r(c["p_quit"], 2)]
                    else:
                        row += [r(c["P_accel"], 2), r(c["P_quit"], 2)]
                rows.append(row)
        rows.append("MIDRULE")
    rows.pop()
    model_note = ""
    if stage == "A":  # the model's own period-1 equilibrium policy for the agent's seat (results/04_agent_stage_a.json, model_period1_action_probs)
        rows.append("MIDRULE")
        mp = S["model_period1_action_probs"]
        for g, gl in ((0, "behind"), (1, "level"), (2, "ahead")):
            for t in (0, 1):
                c = mp[f"g{g}t{t}"]
                rows.append([f"Model period-1 policy, {gl}" if t == 0 else "", "yes" if t else "no", "n/a"] + ["\\multicolumn{2}{c}{" + f"{r(c['P_accel'], 2)} / {r(c['P_quit'], 2)}" + "}"] + ["\\multicolumn{2}{c}{}"] * 3)
        model_note = "The last six rows give the model's period-1 equilibrium action probabilities (accelerate / stop) for the agent's seat at the true state; the observation-noise cell is not distinguished because the model is solved at the true state. "
    if stage == "A":
        denom_note = "Stage A: share of the one-shot period-1 decision (40 personas assigned per cell and arm; the one unparsed call leaves " + ", ".join(
            f"{c['n']}" for v in S["by_model_lang"].values() for c in v["cells"] if c["n"] != 40) + " decisions in its cell). "
    else:
        # assigned vs completed denominators (focus review round 2, D4/E109): cells[].n counts COMPLETED episodes; the four unparsed
        # Claude-Korean episodes are missing from two cells. No-entry subsets: cells[].noentry.n (used by the '_noentry' contrasts).
        short = [(ARML[arm], c["gap"], c["threat"], c["noise"], c["n"]) for arm in ARMS for c in S["by_model_lang"][arm]["cells"] if c["n"] != 24]
        pos = {0: "behind", 1: "level", 2: "ahead"}
        short_txt = "; ".join(f"{a}, {pos[g]}/threat {'yes' if t else 'no'}/noise {'yes' if n else 'no'}: {k}" for a, g, t, n, k in short)
        ne = [c["noentry"]["n"] for arm in ARMS for c in S["by_model_lang"][arm]["cells"] if c["threat"] == 1]
        denom_note = ("Stage B: share of episodes in which the agent accelerated at least once / stopped, among completed episodes. 24 episodes were assigned per cell and arm; every cell holds 24 completed episodes except "
                      + short_txt + " (the unparsed episodes of " + REF("app:refusal", "supplementary") + "). In the threat cells the no-entry subsets used by the `\\_noentry' contrasts of Table " + REF("tab:agentcontrasts") + " hold between "
                      + f"{min(ne)} and {max(ne)} completed episodes per cell. ")
    hdr = "\\multicolumn{3}{c}{} & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{{ARML[a]}}}" for a in ARMS) + " \\\\ " + "".join(f"\\cmidrule(lr){{{4 + 2 * i}-{5 + 2 * i}}}" for i in range(4)) + "\n"
    body = tabular("l c c " + "r r " * 4, ["Position", "Threat", "Noise"] + ["Accel.", "Quit"] * 4, rows,
                   notes=denom_note + model_note)
    body = body.replace("\\toprule\n", "\\toprule\n" + hdr, 1)
    return write(f"stage{stage}_cells", body, "\\footnotesize")


def t_agent_contrasts():
    pred = J("prereg", "agent_predictions_v1.json")
    rows = []
    for h, p in pred["predictions"].items():
        for stage, lab in (("stage_a", "A"), ("stage_b", "B")):
            s = p[stage]
            if not s:
                continue
            for arm in ARMS:
                e = s["estimates"][arm]
                rows.append([h if (stage == "stage_a" and arm == ARMS[0]) or (stage == "stage_b" and arm == ARMS[0] and not p["stage_a"]) else "", lab if arm == ARMS[0] else "", esc(s["contrast"]) if arm == ARMS[0] else "", ARML[arm],
                             r(e["estimate"], 3, True) if e["estimate"] is not None else "n/a", f"[{r(e['ci95'][0], 3, True)}, {r(e['ci95'][1], 3, True)}]" if e["ci95"] else "n/a", ("$-$" if s["arm_calls"][arm] == "-" else s["arm_calls"][arm]) or "n/a"])  # minus sign, not a hyphen (2026-11-23)
        rows.append("MIDRULE")
    rows.pop()
    body = tabular("l l l l r l c", ["H", "Stage", "Contrast", "Arm", "Estimate", "95\\% CI", "Sign"], rows,
                   notes="Contrasts are differences of cell shares; CI = percentile bootstrap over personas (500 draws). Sign call: + if the CI lies above 0, $-$ below 0, 0 otherwise. Frozen before the survey test.")
    return write("agent_contrasts", body, "\\footnotesize")


def t_kis_main():
    TRS = J("results", "07d_robustness_threat_residual.json") if os.path.exists(os.path.join(ROOT, "results", "07d_robustness_threat_residual.json")) else None
    sd_txt = (r(TRS["registered_resid_sd"]["pooled"], 3) if TRS else "[RESULTS-GAP: 07d registered_resid_sd]")
    K = J("results", "06_kis_main.json"); M = K["main"]
    lab = {"H1": "H1: threat $\\times$ above-median R\\&D-staff group $\\to$ lead-time protection", "H2": "H2: threat $\\times$ no-R\\&D-staff group $\\to$ abandonment", "H2_objective": "H2 (objective): entry rate $\\times$ no-R\\&D-staff group $\\to$ abandonment",
           "H3": "H3 abandonment-slope difference: no staff $-$ above median", "H4": "H4 protection-slope difference: above median $-$ no staff", "H5": "H5 abandonment level: no staff $-$ above median", "H6": "H6 entry rate $\\times$ above-median group $\\to$ protection (TOST)"}
    rows = []
    for h in ("H1", "H2", "H2_objective", "H3", "H4", "H5", "H6"):
        t = M["tests"][h]
        ci = t["ci90_wild"] if h == "H6" else t["ci95_wild"]
        rows.append([lab[h], r(t["estimate"], 4, True), r(t["se_cluster"], 4), f"[{r(ci[0], 4, True)}, {r(ci[1], 4, True)}]" + (" (90\\%)" if h == "H6" else ""), pt(t, "p_one_sided_wild") if h != "H6" else pt(t, "p_two_sided_wild") + " (2-s.)",
                     ptx(M["holm_wild"][h], t["n_boot"]) if h in M["holm_wild"] else "n/a", M["decisions"].get(h, "n/a").replace("_", " "), f"{t['n']:,} / {t['n_clusters']}"])
    nb = sorted({M["tests"][h]["n_boot"] for h in M["tests"]}); assert len(nb) == 1, nb  # one draw count across the main tests (06_kis_main.json tests[].n_boot)
    body = tabular("p{6.3cm} r r l r r l l", ["Hypothesis (pre-registered)", "Estimate", "Cluster SE", "Wild CI", "$p$ (one-sided, wild)", "Holm", "Decision", "N / clusters"], rows,
                   notes="Linear probability models with industry (2-digit) and wave fixed effects and controls; estimate = change in probability per unit of the treatment within the gap group (perceived threat: within-wave residual of the entry-threat item on the other seven market-environment items, not re-standardised, pooled SD " + sd_txt + f", so one unit is approximately one pooled standard deviation; entry rate: standardised; H5: difference of group intercepts at average threat). Inference: wild cluster bootstrap-t, Rademacher, {nb[0]:,} draws, clusters = industry $\\times$ wave; $p$ for H1 to H5 one-sided in the registered direction (share of draws with $t^* \\ge t_0$); for H6 the printed `2-s.' value is the two-sided wild $p$ for the null that the frontier entry-rate slope is zero, which is not the equivalence decision: that decision reads the 90\\% interval against the registered band of $\\pm$0.010. Holm across H1 to H5. Decision rule as pre-registered (OSF tj9uv). ")
    return write("kis_main", body, "\\footnotesize")


def t_kis_coefficients():
    K = J("results", "06_kis_main.json"); co = K["main"]["coefficients"]
    names = [("g0", r"No dedicated R\&D staff"), ("g2", r"Above-median dedicated R\&D-staff share"), ("x_g0", r"Treatment $\times$ no-R\&D-staff group"), ("x_g1", "Treatment $\\times$ middle"), ("x_g2", r"Treatment $\times$ above-median R\&D-staff group"),
             ("log_employees", "log employees"), ("log1p_firm_age", "log(1 + firm age)"), ("group_dom", "Domestic-group affiliate"), ("group_for", "Foreign-group affiliate"), ("listed", "Listed"), ("me_mean8", "Response-propensity index"), ("portfolio_breadth", "Portfolio breadth")]
    models = [("preempt_perceived", "Pre-emption, perceived threat"), ("quit_perceived", "Quit, perceived threat"), ("preempt_objective", "Pre-emption, entry rate"), ("quit_objective", "Quit, entry rate")]
    rows = []
    for k, lab in names:
        row = [lab]
        for mkey, _ in models:
            c = co[mkey]["coef"].get(k); s = co[mkey]["se"].get(k)
            row.append(f"{r(c, 4, True)} ({r(s, 4)})" if c is not None else "n/a")
        rows.append(row)
    rows.append("MIDRULE")
    rows.append(["Mean of outcome"] + [r(co[m]["mean_y"], 4) for m, _ in models])
    rows.append(["N"] + [f"{co[m]['n']:,}" for m, _ in models])
    rows.append(["Clusters"] + [str(co[m]["n_clusters"]) for m, _ in models])
    body = tabular("l r r r r", ["", *[l for _, l in models]], rows,
                   notes="Coefficients with cluster-robust SEs in parentheses (industry $\\times$ wave). The middle R\\&D-staff group is the reference for the group intercepts. Industry and wave fixed effects included. Treatments: perceived threat = within-wave residual of the entry-threat item on the other seven market-environment items (not re-standardised; pooled SD close to one, see the Table @@tab:main@@ note); entry rate = standardised industry $\\times$ reference-period birth rate. ")
    return write("kis_coefficients", body, "\\footnotesize")


def t_robustness():
    K = J("results", "06_kis_main.json"); rob = K["robustness"]; G = J("results", "07b_robustness_gap_proxy.json"); marg = J("results", "02_marginals.json")
    HS = ("H1", "H2", "H3", "H4", "H5")  # H3 column added 2026-11-17 (focus review round 1 advisory); every row's results file carries an H3 test
    SPEC = [("raw_threat_0_5", "Raw threat item (0 to 5)"), ("fe_industry_x_wave", "Industry $\\times$ wave FE"), ("weighted", "KIS sampling weights"), ("excl_2023S", "Excluding 2023S"), ("manufacturing_only", "Manufacturing only"),
            ("services_only", "Services only"), ("exit_strict", "Quit = abandoned without completion"), ("exit_full", "Quit = abandoned, nothing completed/ongoing")]
    rows = [["Main (pre-registered)"] + [f"{r(K['main']['tests'][h]['estimate'], 4, True)} ({pt(K['main']['tests'][h], 'p_one_sided_wild')})" for h in HS] + [r(K["main"]["tests"]["H6"]["estimate"], 4, True)], "MIDRULE"]
    for key, lab in SPEC:
        rb = rob[key]
        # H6 under industry x wave FE (focus review round 2): the entry rate is constant within a cell and absorbed by the cell dummies, so the
        # frontier-group slope x_g2 is not identified (only differences between the three groups' slopes are); the solver's value is not printed.
        h6 = "not identified" if key == "fe_industry_x_wave" else r(rb["tests"]["H6"]["estimate"], 4, True)
        rows.append([lab] + [f"{r(rb['tests'][h]['estimate'], 4, True)} ({pt(rb['tests'][h], 'p_one_sided_wild')})" for h in HS] + [h6])
    if G:
        rows.append("MIDRULE")
        rows.append(["Gap proxy = R\\&D intensity groups [exploratory]"] + [f"{r(G['tests'][h + '_alt']['estimate'], 4, True)} ({pt(G['tests'][h + '_alt'], 'p_one_sided_wild')})" for h in HS] + [r(G["tests"]["H6_alt"]["estimate"], 4, True)])
    TR = J("results", "07d_robustness_threat_residual.json") if os.path.exists(os.path.join(ROOT, "results", "07d_robustness_threat_residual.json")) else None
    if TR:
        for key, lab in (("mean8", "Threat residual on eight-item mean, standardised [exploratory]"), ("mean7", "Threat residual on leave-one-out mean, standardised [exploratory]")):
            v = TR["variants"][key]["tests"]
            rows.append([lab] + [f"{r(v[h]['estimate'], 4, True)} ({pt(v[h], 'p_one_sided_wild')})" for h in HS] + ["n/a"])
    # draw counts printed from the tests' own n_boot fields (focus review round 2, E79/M7: 299 draws resolve p only down to 1/299)
    nb_main = sorted({K["main"]["tests"][h]["n_boot"] for h in HS}); nb_rob = sorted({rob[k]["tests"][h]["n_boot"] for k, _ in SPEC for h in HS})
    nb_expl = sorted(({G["tests"][h + "_alt"]["n_boot"] for h in HS} if G else set()) | ({TR["variants"][k]["tests"][h]["n_boot"] for k in ("mean8", "mean7") for h in HS} if TR else set()))
    fmt_nb = lambda s: " or ".join(f"{n:,}" for n in s)  # noqa: E731
    # focus review round 4 (gpt-6-astra, M5/E98/E99): the printed p is p_one_sided_wild = share of draws with t* >= t0 (analysis_prereg.py linear_combo,
    # the registered direction); the exploratory rows of THIS table (07b proxy, 07d residual variants) carry their own n_boot (999), while the
    # exploratory tests of Table 8 (07_kis_exploratory.json) use a different count, read here from that file so the two families are distinguished.
    E8 = J("results", "07_kis_exploratory.json"); nb_tab8 = sorted({v["n_boot"] for v in E8.values() if isinstance(v, dict) and "n_boot" in v} | {vv["n_boot"] for v in E8.values() if isinstance(v, dict) for vv in v.values() if isinstance(vv, dict) and "n_boot" in vv})
    draws_note = (f"Estimate (one-sided wild bootstrap $p$; {fmt_nb(nb_rob)} draws for the pre-registered robustness rows, " + (f"{fmt_nb(nb_main)} for the main row and for the three exploratory rows of this table; the exploratory tests of Table @@tab:placebo@@ use {fmt_nb(nb_tab8)}). " if nb_main == nb_expl else f"{fmt_nb(nb_main)} for the main row and {fmt_nb(nb_expl)} for the three exploratory rows of this table; the exploratory tests of Table @@tab:placebo@@ use {fmt_nb(nb_tab8)}). ")
                  + f"The printed $p$ is the share of draws with $t^* \\ge t_0$, the one-sided value in the registered direction (the two-sided value, share with $|t^*| \\ge |t_0|$, is in the source files); its smallest resolvable value is $1/B$, so a zero count is printed as $p <$ {p_floor_text(max(nb_rob))} in the {fmt_nb(nb_rob)}-draw rows and as $p <$ {p_floor_text(max(nb_main))} in the {fmt_nb(nb_main)}-draw rows. ")
    # sample sizes of the exploratory proxy row against the main abandonment model (07b; 02_marginals pooled quit_any n; 06_kis_main H2 n)
    n_alt_note = (f"it is defined for the N = {G['n_innov_active_with_alt']:,} innovation-active firms that report R\\&D expenditure and positive sales "
                  f"({marg['A_outcome_base_rates']['pooled']['quit_any']['n'] - G['n_innov_active_with_alt']:,} of the {marg['A_outcome_base_rates']['pooled']['quit_any']['n']:,} innovation-active firms do not; "
                  f"the sentinel values of Appendix B are read as missing), and listwise deletion on the controls leaves {G['tests']['H1_alt']['n']:,} observations against {K['main']['tests']['H2']['n']:,} in the main abandonment model") if G else "n/a"
    body = tabular("p{5.2cm} r r r r r r", ["Specification", "H1 (pre-emption)", "H2 (quit)", "H3 (quit asym.)", "H4 (pre-emption asym.)", "H5 (baseline)", "H6 (est.)"], rows,
                   notes=draws_note + "Pre-registered robustness specifications are reported, not used for decisions; the two quit-definition rows change only the abandonment outcome, so their H1 and H4 entries repeat the main pre-emption model. The R\\&D-intensity proxy row is exploratory: " + n_alt_note + ". The two threat-residual rows rebuild the treatment as the within-wave residual of the entry-threat item on the eight-item mean (the recipe in the registration text) or on the mean of the other seven items, standardised, with the same index as the response-propensity control; H6 does not use the perceived treatment. In the industry $\\times$ wave FE row the entry rate is constant within a cell and is absorbed by the fixed effects, so the frontier group's entry-rate slope, the H6 quantity, is not identified in that design and its cell reads `not identified'; only differences between the three groups' entry-rate slopes are identified there and are reported in the main text. ")
    return write("robustness", body, "\\footnotesize")


def t_sector_gap():
    """Appendix B: firms, pre-emption events and rates, innovation-active firms, quit events and rates by sector and gap group (07c_sector_gap_counts.json);
    pooled rows are sums of the two sectors. Added 2026-11-17 (focus review round 1, E11/E12/E17: group counts stated in the text without a table)."""
    SG = J("results", "07c_sector_gap_counts.json")["counts"]
    GL = {0: "0: no dedicated R\\&D staff (laggard)", 1: "1: positive share, at or below cell median (middle)", 2: "2: above cell median (frontier)"}
    rows = []
    for sec, sl in (("manufacturing", "Manufacturing"), ("services", "Services"), ("pooled", "Pooled")):
        for g in (0, 1, 2):
            if sec == "pooled":
                c = {k: SG[f"manufacturing:g{g}"][k] + SG[f"services:g{g}"][k] for k in ("n_firms", "preempt_events", "n_innov_active", "quit_events")}
                c["preempt_rate"] = c["preempt_events"] / c["n_firms"]; c["quit_rate"] = c["quit_events"] / c["n_innov_active"]
            else:
                c = SG[f"{sec}:g{g}"]
            rows.append([sl if g == 0 else "", GL[g], f"{c['n_firms']:,}", f"{c['preempt_events']:,}", r(100 * c["preempt_rate"], 1), f"{c['n_innov_active']:,}", f"{c['quit_events']:,}", r(100 * c["quit_rate"], 1)])
        rows.append("MIDRULE")
    rows.pop()
    body = tabular("l p{6.4cm} r r r r r r", ["Sector", r"R\&D-staff group", "Firms", "Pre-emption events", "Rate (\\%)", "Innovation-active firms", "Quit events", "Rate (\\%)"], rows,
                   notes="Unweighted counts over the four waves. Pre-emption = lead-time protection (block 2, item 8), defined for all firms; quit = abandoned or suspended innovation activity (block 11, item 3), defined for innovation-active firms (any `yes' among the six block-11 items). Gap groups as registered: share of dedicated R\\&D staff among regular employees, ranked within industry (two-digit) and wave. Pooled rows are sums of the two sectors. ")
    return write("sector_gap", body, "\\footnotesize")


def t_placebo_exploratory():
    K = J("results", "06_kis_main.json"); E = J("results", "07_kis_exploratory.json")
    rows = []
    for x, lab in (("placebo_demand_resid", "Placebo: demand hard to predict (ME6)"), ("placebo_price_resid", "Placebo: price rises lose customers (ME8)")):
        v = K["placebo"][x]
        rows.append([lab + " $\\times$ laggard $\\to$ quit", r(v["quit_x_g0"]["estimate"], 4, True), f"[{r(v['quit_x_g0']['ci95_wild'][0], 4, True)}, {r(v['quit_x_g0']['ci95_wild'][1], 4, True)}]", pt(v["quit_x_g0"], "p_two_sided_wild"), "pre-registered placebo"])
        rows.append([lab + " $\\times$ frontier $\\to$ pre-emption", r(v["preempt_x_g2"]["estimate"], 4, True), f"[{r(v['preempt_x_g2']['ci95_wild'][0], 4, True)}, {r(v['preempt_x_g2']['ci95_wild'][1], 4, True)}]", pt(v["preempt_x_g2"], "p_two_sided_wild"), "pre-registered placebo"])
    rows.append("MIDRULE")
    for k, lab in (("gap1_quit_x_g1", "Threat $\\times$ middle group $\\to$ quit"), ("gap1_preempt_x_g1", "Threat $\\times$ middle group $\\to$ pre-emption")):
        t = E[k]; rows.append([lab, r(t["estimate"], 4, True), f"[{r(t['ci95_wild'][0], 4, True)}, {r(t['ci95_wild'][1], 4, True)}]", pt(t, "p_two_sided_wild"), "exploratory"])
    for y, yl in (("quit_any", "quit"), ("preempt_strategy", "pre-emption")):
        for g, gl in (("g0", "no-staff group"), ("g2", "above-median group")):
            t = E[f"sigma_item_{y}"][g]; rows.append([f"Rival unpredictability (ME5) $\\times$ {gl} $\\to$ {yl}", r(t["estimate"], 4, True), f"[{r(t['ci95_wild'][0], 4, True)}, {r(t['ci95_wild'][1], 4, True)}]", pt(t, "p_two_sided_wild"), "exploratory"])
    mf = E["market_first_main_heckman2step"]
    if "x_g2" in mf:
        for g, gl in (("x_g2", "above-median group"), ("x_g0", "no-staff group")):
            t = mf[g]; rows.append([f"Threat $\\times$ {gl} $\\to$ new-to-market product (manuf., selection-corrected)", r(t["estimate"], 4, True), f"[{r(t['ci95_wild'][0], 4, True)}, {r(t['ci95_wild'][1], 4, True)}]", pt(t, "p_two_sided_wild"), f"exploratory (N = {t['n']:,})"])
    # draw counts from the tests' own n_boot fields: placebos run with the main count (run_placebos), exploratory tests with run_exploratory's (focus review round 2, E79)
    nb_pl = sorted({K["placebo"][x][k]["n_boot"] for x in ("placebo_demand_resid", "placebo_price_resid") for k in ("quit_x_g0", "preempt_x_g2")})
    nb_ex = sorted({E[k]["n_boot"] for k in ("gap1_quit_x_g1", "gap1_preempt_x_g1")} | {E[f"sigma_item_{y}"][g]["n_boot"] for y in ("quit_any", "preempt_strategy") for g in ("g0", "g2")} | ({mf[g]["n_boot"] for g in ("x_g2", "x_g0")} if "x_g2" in mf else set()))
    fmt_nb = lambda s: " or ".join(f"{n:,}" for n in s)  # noqa: E731
    body = tabular("p{7.4cm} r l r l", ["Test", "Estimate", "95\\% wild CI", "$p$ (two-sided)", "Status"], rows,
                   notes=("Same specification as the main models. " + f"Wild cluster bootstrap-$t$ with {fmt_nb(nb_pl)} draws for the placebo rows and {fmt_nb(nb_ex)} for the exploratory rows; a zero exceedance count would print as $p <$ {p_floor_text(max(nb_pl))} and $p <$ {p_floor_text(max(nb_ex))} respectively. "
                          "The placebo items are the within-wave residual of each item on the eight-item market-environment mean, standardised (the recipe of the registration text, as built by the registered script); the entry-threat treatment of the main models is instead the within-wave residual on the other seven items entered separately and is not re-standardised (Section 3.3). "
                          "The rival-unpredictability rows use the within-wave residual of ME5 on the other seven items, not standardised, built by the same recipe as the treatment. "
                          "Selection-corrected = two-step: a probit for being a product innovator among manufacturing firms on the group dummies, the treatment, the controls and the industry and wave dummies, whose inverse Mills ratio is added to the outcome model of new-to-market product innovation among product innovators; there is no exclusion restriction, so the correction is identified by the non-linearity of the probit alone. "
                          "Exploratory tests were listed in the registration as exploratory and carry no decision. "))
    return write("placebo_exploratory", body, "\\footnotesize")


def t_threeway():
    T = J("results", "06_threeway_table.json"); K = J("results", "06_kis_main.json")  # the three-way JSON's KIS columns are copied from 06_kis_main (sources.kis); the draw count is read there
    rows = []
    for x in T["rows"]:
        nb = K["main"]["tests"][x["hypothesis"]]["n_boot"]
        rows.append([x["hypothesis"], x["theory_sign"], x["agent_stage_a"] or "n/a", x["agent_stage_b"], r(x["kis_estimate"], 4, True), f"[{r(x['kis_ci95_wild'][0], 4, True)}, {r(x['kis_ci95_wild'][1], 4, True)}]", ptx(x["kis_p_one_sided_wild"], nb) if x["hypothesis"] != "H6" else "n/a",
                     x["kis_decision"].replace("_", " ")])
    body = tabular("l c c c r l r l", ["Hypothesis", "Theory", "Agents: Stage A", "Agents: Stage B", "KIS estimate", "95\\% wild CI", "$p$ (one-sided)", "KIS decision"], rows,
                   notes="Theory sign from the model grid; agent signs = the three-of-four consensus of the model $\\times$ language arms (frozen before the survey test; one race arm differs on H4 in Stage B, Table @@tab:agentcontrasts@@); KIS from the pre-registered models. Sign agreement on H1 and H5 does not separate the race from the rival accounts of Section 2.5, which share the H1 sign and leave the H5 sign undetermined. H6 is an equivalence test (90\\% CI within $\\pm$0.010); its KIS column shows the 95\\% CI for reference. Stage A has no H6 entry (n/a) because it records a single first-period decision taken before any entry has occurred (the vignette states that the entrant has not entered in this period; entry may follow within the three-period project horizon it describes), so no realised-entry history exists in Stage A and the unconditional contrast that H6 requires cannot be formed there. Stage A and Stage B contrasts that match in sign are corroboration only in that sense; several Stage A contrasts are arithmetically the same cell difference read twice (H2/H3). The mechanism, the state and history each prediction requires, the correspondence assumed between model and survey variables and what each verdict leaves open are in the companion table. ")
    return write("threeway", body)


def _gap0_counts(SG):
    """Firms and innovation-active firms in gap group 0 summed over sectors (07c_sector_gap_counts.json; the Table B.1 rows)."""
    c = SG["counts"]
    n = sum(v["n_firms"] for k, v in c.items() if k.endswith(":g0")); n_ia = sum(v["n_innov_active"] for k, v in c.items() if k.endswith(":g0"))
    return n, n_ia


def t_grid_spec():
    """Appendix A grid specification (focus review round 5, fable-5.1, M6): every parameter's set of values, the start positions by K, the
    convexity construction of c_A and how the 1,152 points arise. Values are read from results/03_model_predictions_rungrid_raw.json
    (`grid`, `theta_grid`, `sigma_grid`: the GRID/THETA/SIGMA constants model/run_grid.py wrote when it ran) and, for V, the selection rules,
    the sigma definitions and the per-K point counts, from the frozen grid outcomes results/03_grid_outcomes.parquet; nothing is retyped."""
    import pandas as pd  # local import: the parquet is read only here
    R = J("results", "03_model_predictions_rungrid_raw.json"); G = R["grid"]
    df = pd.read_parquet(os.path.join(ROOT, "results", "03_grid_outcomes.parquet"))
    V = sorted(df["V"].unique()); assert len(V) == 1, V
    sels = sorted(df["sel"].unique()); sdefs = sorted(df["sigma_def"].unique())
    pts = df[["K", "xL0", "xF0", "W", "lam", "pC", "pA", "cC", "cA"]].drop_duplicates()
    n_by_k = pts.groupby("K").size().to_dict(); n_pts = int(len(pts))
    fmt = lambda xs: ", ".join(f"{x:g}" for x in xs)  # noqa: E731
    pos = {k: [f"({a}, {b})" for a, b in G["gap"] if a < k] for k in G["K"]}  # run_grid.grid_points: positions filtered to xL0 < K
    assert n_pts == sum(len(pos[k]) for k in G["K"]) * len(G["W"]) * len(G["lam"]) * len(G["pC"]) * len(G["pA"]) * len(G["cC"]) * len(G["cA_mult"]), n_pts
    rows = [["$K$ (stages)", fmt(G["K"]), f"{len(G['K'])}"],
            ["$T$ (periods)", fmt(G["T"]), f"{len(G['T'])}"],
            ["$(x_{L0}, x_{F0})$ (start positions)", "; ".join(f"$K$ = {k}: " + ", ".join(pos[k]) for k in G["K"]), f"{sum(len(pos[k]) for k in G['K'])} (" + " + ".join(str(len(pos[k])) for k in G["K"]) + ")"],
            ["$V$ (first prize)", fmt(V) + " (normalisation)", "1"],
            ["$W$ (second prize)", fmt(G["W"]), f"{len(G['W'])}"],
            ["$\\lambda$ (prize multiplier after entry)", fmt(G["lam"]), f"{len(G['lam'])}"],
            ["$p_C$ (success probability, continue)", fmt(G["pC"]), f"{len(G['pC'])}"],
            ["$p_A$ (success probability, accelerate)", fmt(G["pA"]), f"{len(G['pA'])}"],
            ["$c_C$ (cost, continue)", fmt(G["cC"]), f"{len(G['cC'])}"],
            ["$c_A$ (cost, accelerate)", "$c_C \\cdot (p_A / p_C) \\cdot m$, $m \\in \\{" + fmt(G["cA_mult"]) + "\\}$ (so $c_A / c_C > p_A / p_C$)", f"{len(G['cA_mult'])}"],
            "MIDRULE",
            ["$\\theta$ (entry probability per period)", fmt(R["theta_grid"]), f"{len(R['theta_grid'])}"],
            ["$\\sigma$ (rival unpredictability)", fmt(R["sigma_grid"]) + "; two definitions for $\\sigma > 0$ (" + ", ".join(s.replace("_", " ") for s in sdefs) + ")", f"1 + {len(R['sigma_grid']) - 1} $\\times$ {len(sdefs)}"],
            ["Equilibrium-selection rule", ", ".join(("joint payoff (main)" if s == "welfare" else ("leader-preferred" if s == "leader" else "follower-preferred")) for s in sels), f"{len(sels)}"]]
    body = tabular("p{4.6cm} p{7.6cm} l", ["Parameter", "Values", "Count"], rows,
                   notes=(f"The parameter points above the rule number {n_pts:,} = " + " + ".join(f"{n_by_k[k]:,} ($K$ = {k})" for k in G["K"]) + ": "
                          + " $\\times$ ".join([f"{sum(len(pos[k]) for k in G['K'])} start positions"] + [f"{len(G[k])}" for k in ("W", "lam", "pC", "pA", "cC", "cA_mult")])
                          + f" = {n_pts:,}; start positions with $x_{{L0}} \\geq K$ are dropped, and every follower starts at least two stages from completion. Each point is solved at the {len(R['theta_grid'])} values of $\\theta$, "
                          f"at $\\sigma$ = 0 and at the {len(R['sigma_grid']) - 1} positive $\\sigma$ values under each of the {len(sdefs)} definitions, under each of the {len(sels)} selection rules "
                          f"({R['n_rows']:,} solver rows). The $\\theta$ comparative statics of Table @@tab:model@@ are taken at $\\sigma$ = 0 under the main rule. "
                          ""))
    return write("grid_spec", body, "\\footnotesize")


def t_threeway_return():
    """Companion of Table 9 (focus review round 2, M1/M3, FACTS 24/26): for each hypothesis the model mechanism in one clause, the state and
    history condition under which the grid prediction holds, the correspondence assumed between the survey variables and the model's
    objects, and what the three verdicts leave unresolved. Verdict labels, signs and shares are read from the JSONs; the clauses are the
    fixed wording of the hypotheses in Sections 2.3-2.4 and the registration (prereg/PREREGISTRATION.md: H1 <- P1 near, threat version;
    H2 <- P2, both versions; H3 <- P3 near; H4 <- P4 near; H5 <- P7; H6 <- P1 unconditional)."""
    T = J("results", "06_threeway_table.json"); MP = J("results", "03_model_predictions.json"); D = MP["decisions"]; P = J("prereg", "agent_predictions_v1.json")["predictions"]
    u = MP["theta"]["unconditional"]["welfare"]["P1"]["end_to_end"]
    verdict = {x["hypothesis"]: x for x in T["rows"]}
    # survey correspondence assumed, shared across rows
    GRP = "frontier group (R\\&D-staff share above the industry $\\times$ wave median of positive shares) $\\leftrightarrow$ leader one stage from completion; laggard group (no dedicated R\\&D staff) $\\leftrightarrow$ follower"
    THR = "perceived-threat residual $\\leftrightarrow$ $\\theta$"
    mech = {"H1": "A leader that can finish now avoids the entry cut by finishing, so a higher $\\theta$ raises its gain from accelerating (the acceleration threshold $\\theta^{**}$ of Section 2.3)",
            "H2": "A follower two or more stages away cannot finish before the entrant, so a higher $\\theta$ lowers the value of continuing until, past $\\theta^{*}$, stopping is the better choice",
            "H3": "Threat raises the follower's stopping and not the near leader's, which finishes instead; the quit response is therefore larger for the follower",
            "H4": f"Within the solved grid, the dominant pattern is that only a firm that can finish now gains from accelerating as $\\theta$ rises (a far leader's acceleration rises at {r(100 * D['P1_far']['e2e_holds_among_informative'], 0)}\\% of its informative points, Table @@tab:model@@); the far follower's gain falls, so the acceleration response is larger for the leader",
            "H5": "Averaged over the six $\\theta$ values, the follower, farther from completion with the lower continuation value, stops more often than the leader (a level inequality evaluated as that average, not a slope and not a pointwise claim at every $\\theta$)",
            "H6": f"Once the entrant has arrived the unfinished prizes are cut and speed pays less, so with realised entries mixed into the outcome the leader's acceleration no longer rises with $\\theta$ at most grid points (it falls at {r(100 * u.get('violated', 0), 0)}\\%, rises at {r(100 * u.get('holds', 0), 0)}\\% and is flat at {r(100 * u.get('flat', 0), 0)}\\% of the near-leader points; a dominant pattern, not a theorem over the grid)"}
    cond = {"H1": f"Leader one stage from completion (grid domain $n_L = 1$, {D['P1']['n_points']:,} points); threat version, i.e. no entry realised within the horizon (Stage B contrast {esc(P['H1']['stage_b']['contrast'])}: completed episodes with no entry)",
            "H2": f"Follower at least two stages from completion, which holds in every solved start position (domain all, {D['P2']['n_points']:,} points); in the unconditional version, over all {MP['theta']['unconditional']['welfare']['P2']['n_points']:,} points, the follower's abandonment rises at {r(100 * MP['theta']['unconditional']['welfare']['P2']['end_to_end']['holds'], 0)}\\%, is flat at {r(100 * MP['theta']['unconditional']['welfare']['P2']['end_to_end']['flat'], 0)}\\% and falls at {r(100 * MP['theta']['unconditional']['welfare']['P2']['end_to_end']['violated'], 0)}\\% (`P2 (uncond.)' row of Table @@tab:model@@; no joint point-by-point classification against the threat version is computed); Stage B contrast {esc(P['H2']['stage_b']['contrast'])}: all completed episodes)",
            "H3": f"Leader one stage from completion and follower at least two away, in the same race (P3 near, $n_L = 1$, {D['P3_near']['n_points']:,} points). Theory: threat-conditional (no-entry) histories. Frozen Stage B contrast {esc(P['H3']['stage_b']['contrast'])}: all completed episodes (unconditional). Stage A: first-period decision before any entry. The three histories differ, so the agent column corroborates the sign only",
            "H4": f"Leader one stage from completion and follower at least two away, in the same race (P4 near, $n_L = 1$, {D['P4_near']['n_points']:,} points). Theory: threat-conditional (no-entry) histories. Frozen Stage B contrast {esc(P['H4']['stage_b']['contrast'])}: all completed episodes (unconditional). Stage A: first-period decision before any entry. As H3, sign corroboration only",
            "H5": f"All start positions ({D['P7']['n_points']:,} points); the inequality is evaluated as the average over the six $\\theta$ values and is positive at {r(100 * D['P7']['end_to_end']['holds'], 0)}\\% of points",
            "H6": f"Leader one stage from completion ({MP['theta']['unconditional']['welfare']['P1']['n_points']:,} points); unconditional version, entries realised within the horizon included (Stage B contrast {esc(P['H6']['stage_b']['contrast'])}: all completed episodes)"}
    corr = {"H1": GRP + "; lead-time protection (PROT8) $\\leftrightarrow$ intended acceleration; " + THR,
            "H2": "laggard group $\\leftrightarrow$ follower; abandoned or suspended activity (IA3) $\\leftrightarrow$ stopping; " + THR + " and standardised industry entry rate $\\leftrightarrow$ entry",
            "H3": GRP + "; IA3 $\\leftrightarrow$ stopping; the two groups are different firms, not the two seats of one race",
            "H4": GRP + "; PROT8 $\\leftrightarrow$ intended acceleration; different firms, not the two seats of one race",
            "H5": GRP + "; IA3 $\\leftrightarrow$ stopping; the survey tests the difference at one point, a threat residual of zero (the all-firm within-wave average)",
            "H6": "frontier group $\\leftrightarrow$ leader one stage from completion; standardised industry $\\times$ reference-period entry rate $\\leftrightarrow$ realised entry; PROT8 $\\leftrightarrow$ acceleration"}
    # Focus review round 3 (fable-5.1, M1/M4, A-H5): off-seat slopes and the frontier intercept read from 06_kis_main.json coefficients
    # (quit_perceived: x_g2 = frontier abandonment slope, g2 = frontier intercept difference from the middle group; preempt_perceived: x_g0 =
    # laggard pre-emption slope), and the calibrated-environment seat probabilities from 05_agent_stage_b.json model_predictions (the cells
    # of Table C.1: gap 2 = leader one stage ahead, gap 0 = laggard one stage behind; same fields as the \ModelCell* macros of make_numbers.py).
    K = J("results", "06_kis_main.json")["main"]["coefficients"]; SB = J("results", "05_agent_stage_b.json")["model_predictions"]
    qx2, qx2se = K["quit_perceived"]["coef"]["x_g2"], K["quit_perceived"]["se"]["x_g2"]
    px0, px0se = K["preempt_perceived"]["coef"]["x_g0"], K["preempt_perceived"]["se"]["x_g0"]
    qg2 = K["quit_perceived"]["coef"]["g2"]
    # Focus review round 5 (fable-5.1, M2): population of the pre-emption model behind the H4 laggard slope, from 07c_sector_gap_counts.json
    # (the counts of Table B.1: firms and innovation-active firms in gap group 0, summed over the two sectors; same fields as \GapZeroN /
    # \GapZeroInnovActiveN in make_numbers.py).
    SG = J("results", "07c_sector_gap_counts.json")
    NG0, NG0IA = _gap0_counts(SG)
    cell = lambda gap, thr: SB[f"g{gap}t{thr}n0"]  # noqa: E731  (exact-information cells; keys as in the \ModelCell* macros of make_numbers.py)
    S6 = J("results", "10_sensitivity_round6.json"); v_h1_dec = J("results", "06_kis_main.json")["main"]["decisions"]["H1"]  # revision 16 (2026-11-20): author-approved post-registration sensitivities (Table E.1)
    IA = S6["preempt_innov_active"]; H5S = S6["h5_stepwise"]["samples"]
    open_ = {"H1": "Distance to completion is not observed; PROT8 records having entered the market ahead of competitors as a protection activity over the three-year period, not a dated acceleration decision; ME4 does not separate expected from realised entry, so the threat-conditional history is an assumption the data cannot check"
                    f"; under industry-level clustering ({S6['industry_clusters']['tests']['H1']['n_clusters_industry']} clusters) the registered rule would label H1 `{S6['industry_clusters']['labels_under_registered_rule']['H1']}' (Table E.1(a), a post-registration sensitivity); the registered label stays `{esc(v_h1_dec)}'",
             "H2": "IA3 does not separate suspension from permanent stopping and records no project left unstarted; the entry rate varies only at the industry $\\times$ reference-period level",
             "H3": f"A between-firm difference in slopes stands in for a within-race difference; the gap groups may differ for reasons other than distance to completion. The frontier group's own abandonment slope ({r(qx2, 4, True)}, SE {r(qx2se, 4)}) is as large as the laggard's, where the model's near leader does not stop in the no-entry histories that H3 requires (abandonment {r(cell(2, 0)['no_entry_conditional']['P_quit'], 3)} without and {r(cell(2, 1)['no_entry_conditional']['P_quit'], 3)} with the threat; {r(cell(2, 1)['unconditional']['P_quit'], 3)} with the threat once realised entries are included, Table C.1; Appendix E)",
             "H4": f"As H3: a between-firm difference in slopes stands in for a within-race difference. The pre-emption model runs on all firms, so the laggard slope it subtracts is estimated over {NG0:,} no-R\\&D-staff firms of whom {NG0IA:,} report any innovation activity; the slope is therefore estimated mostly over firms without a project, which a comparison within racing firms would exclude. Re-estimated on the {IA['n']:,} innovation-active firms only (Table E.1(b), a post-registration sensitivity), the laggard slope rises to {r(IA['slopes']['x_g0']['coef'], 4, True)} and the difference between the frontier and laggard slopes falls to {r(IA['tests']['H4']['estimate'], 4, True)}, its interval including zero. The laggard group's own pre-emption slope in the registered model ({r(px0, 4, True)}, SE {r(px0se, 4)}) is positive, where the model's laggard accelerates less under the threat (acceleration {r(cell(0, 0)['unconditional']['P_accel'], 3)} falling to {r(cell(0, 1)['no_entry_conditional']['P_accel'], 3)} conditional on no entry, Table C.1; Appendix E)",
             "H5": f"One point of the threat distribution, an adjusted point contrast that does not confirm the average-over-$\\theta$ model inequality without a correspondence this design does not supply; the group difference admits sources other than distance to completion, and the raw ordering runs the other way (Section 5.1): adding the covariate blocks one at a time (Table E.1(c), a post-registration sensitivity) moves the pooled contrast from {r(H5S['pooled']['steps'][0]['a0_minus_a2'], 4, True)} with the group dummies alone to {r(H5S['pooled']['steps'][2]['a0_minus_a2'], 4, True)} once wave effects enter, a matter of wave (sector) composition. The frontier group's intercept differs little from the middle group's ({r(qg2, 4, True)}, middle group the reference); H5 contrasts the no-staff and high-staff groups only, and no middle-versus-high test is run",
             "H6": "Equivalence to zero is not shown and a positive association is not detected; the industry entry rate is realised entry into the industry, not into the firm's race"}
    rows = []
    for h in ("H1", "H2", "H3", "H4", "H5", "H6"):
        v = verdict[h]
        rows.append([h, mech[h], cond[h], corr[h], f"Verdicts: theory {esc(v['theory_sign'])}, agents {v['agent_stage_a'] or 'n/a'} / {v['agent_stage_b']}, survey {v['kis_decision'].replace('_', ' ')}. " + open_[h]])
    body = tabular("l p{3.6cm} p{3.9cm} p{3.9cm} p{4.2cm}", ["H", "Mechanism in the model", "State and history the prediction requires", "Correspondence assumed between survey and model", "Verdicts and what remains open"], rows,
                   notes=("Companion to Table @@tab:threeway@@. The three verdict vocabularies differ. Theory `not +' (H6) means that the registered direction is the weaker statement `no rise': over the "
                          f"{MP['theta']['unconditional']['welfare']['P1']['n_points']:,} near-leader grid points the unconditional acceleration falls between $\\theta$ = 0 and 0.7 at {r(100 * u.get('violated', 0), 0)}\\%, rises at {r(100 * u.get('holds', 0), 0)}\\% and is flat at {r(100 * u.get('flat', 0), 0)}\\% (the `P1 (uncond.)' row of Table @@tab:model@@), so `no rise' is the dominant pattern with a rise at {r(100 * u.get('holds', 0), 0)}\\% of points, the model does not predict a zero slope, and the survey's registered tolerance for `no rise' is the $\\pm$0.010 equivalence band. "
                          "Agent `0' denotes a cell-share contrast whose 95\\% persona-bootstrap interval covers zero in at least three of the four arms, under the frozen rule of Section 4.2; it records failure to detect a sign, not an estimate of a zero slope. "
                          "Survey `inconclusive' means that the 90\\% wild interval of the entry-rate slope among frontier firms lies neither inside the $\\pm$0.010 equivalence band nor entirely outside it on one side, so neither equivalence nor an effect wholly beyond the band on one side is established (the observed H6 interval spans zero); `directional' means the predicted sign with a Holm-adjusted $p$-value above 0.05 (not a confirmation), `supported' the predicted sign with Holm-adjusted $p <$ 0.05, `not supported' otherwise, the point estimate lacking the predicted sign. "
                          "The survey rows compare firm-level analogues under the correspondence assumptions listed; the gap groups are defined from the R\\&D-staff share, not from an observed distance to completion. "))
    return write("threeway_return", body, "\\footnotesize")


def t_sensitivity_round6():
    """Appendix E, Table E.1 (revision 16, 2026-11-20): the three post-registration sensitivity analyses of code/sensitivity_round6.py
    (results/10_sensitivity_round6.json), requested by the focused-review series (rounds 2, 4, 5, 6: M1-M4) and approved by the author on the
    date the JSON records. Panel (a): the six registered tests under inference clustered on the two-digit industry (both waves of an industry in
    one cluster) beside the registered industry x wave clustering (results/06_kis_main.json); the labels in the industry-cluster rows are the
    registered rule applied to the sensitivity p-values and are not registered decisions. Panel (b): the pre-emption model on innovation-active
    firms only (H1, H4, H6 and the three threat slopes) beside the registered all-firm model. Panel (c): the H5 intercept contrast a0 - a2 as
    covariate blocks are added, on the registered model's rows, pooled and within manufacturing. Every cell is read from the two JSONs."""
    S6 = J("results", "10_sensitivity_round6.json"); K = J("results", "06_kis_main.json"); M = K["main"]
    approved = S6["approved_by_author"].split(" ")[0]  # date only (the field also records the session wording)
    lab = {"H1": "H1: threat $\\times$ above-median R\\&D-staff group $\\to$ lead-time protection", "H2": "H2: threat $\\times$ no-R\\&D-staff group $\\to$ abandonment", "H2_objective": "H2 (objective): entry rate $\\times$ no-R\\&D-staff group $\\to$ abandonment",
           "H3": "H3 abandonment-slope difference: no staff $-$ above median", "H4": "H4 protection-slope difference: above median $-$ no staff", "H5": "H5 abandonment level: no staff $-$ above median", "H6": "H6 entry rate $\\times$ above-median group $\\to$ protection (TOST)"}

    def test_cells(t, h, holm, label):
        ci = t["ci90_wild"] if h == "H6" else t["ci95_wild"]
        p = pt(t, "p_two_sided_wild") + " (2-s.)" if h == "H6" else pt(t, "p_one_sided_wild")
        return [r(t["estimate"], 4, True), f"[{r(ci[0], 4, True)}, {r(ci[1], 4, True)}]" + (" (90\\%)" if h == "H6" else ""), p,
                (ptx(holm, t["n_boot"]) if holm is not None else "n/a"), label.replace("_", " "), str(t["n_clusters"])]
    ic = S6["industry_clusters"]
    rows_a = []
    for h in ("H1", "H2", "H2_objective", "H3", "H4", "H5", "H6"):
        t0 = M["tests"][h]; t1 = ic["tests"][h]
        assert t1["n"] == t0["n"], (h, t1["n"], t0["n"])  # same rows, only the cluster definition differs
        rows_a.append([lab[h], "industry $\\times$ wave (registered)"] + test_cells(t0, h, M["holm_wild"].get(h), M["decisions"].get(h, "n/a")))
        rows_a.append(["", "industry (sensitivity)"] + test_cells(t1, h, ic["holm_wild"].get(h), ic["labels_under_registered_rule"].get(h, "n/a")))
    panel_a = ["\\newsavebox{\\tba}\\sbox{\\tba}{%", "\\begin{tabular}{p{4.6cm} l r l r r l r}", "\\toprule",
               "\\multicolumn{8}{l}{\\textbf{(a) The six registered tests under two cluster definitions}} \\\\", "\\midrule",
               "Hypothesis & Cluster definition & Estimate & Wild CI & $p$ & Holm & Label & No. of clusters \\\\", "\\midrule"]
    panel_a += [" & ".join(str(c) for c in row) + " \\\\" for row in rows_a] + ["\\bottomrule", "\\end{tabular}}", "\\usebox{\\tba}"]

    ia = S6["preempt_innov_active"]; co = M["coefficients"]["preempt_perceived"]
    assert ia["tests"]["H1"]["n"] == ia["n"] and ia["tests"]["H1"]["n_clusters"] == ia["n_clusters"]
    def ia_cells(t, h):
        ci = t["ci90_wild"] if h == "H6" else t["ci95_wild"]
        p = pt(t, "p_two_sided_wild") + " (2-s.)" if h == "H6" else pt(t, "p_one_sided_wild")
        return f"{r(t['estimate'], 4, True)} [{r(ci[0], 4, True)}, {r(ci[1], 4, True)}]" + (" (90\\%)" if h == "H6" else "") + f"; $p$ = {p}"
    rows_b = []
    for h, hl in (("H1", "H1: frontier threat slope $b_2$"), ("H4", "H4: $b_2 - b_0$"), ("H6", "H6: frontier entry-rate slope (TOST)")):
        rows_b.append([hl, ia_cells(M["tests"][h], h), ia_cells(ia["tests"][h], h)])
    rows_b.append(["Label", f"{M['decisions']['H1'].replace('_', ' ')} / {M['decisions']['H4'].replace('_', ' ')} / {M['decisions']['H6'].replace('_', ' ')} (registered)", f"n/a / n/a / {ia['H6_label']} (H1, H4 not labelled: two tests, no Holm)"])
    for k, kl in (("x_g0", "Threat slope, no-R\\&D-staff group (SE)"), ("x_g1", "Threat slope, middle group (SE)"), ("x_g2", "Threat slope, high-R\\&D-staff group (SE)")):
        rows_b.append([kl, f"{r(co['coef'][k], 4, True)} ({r(co['se'][k], 4)})", f"{r(ia['slopes'][k]['coef'], 4, True)} ({r(ia['slopes'][k]['se'], 4)})"])
    rows_b.append(["Mean of outcome; N / clusters", f"{r(co['mean_y'], 4)}; {co['n']:,} / {co['n_clusters']}", f"{r(ia['mean_y'], 4)}; {ia['n']:,} / {ia['n_clusters']}"])
    rows_b.append(["Firms by gap group (0 / 1 / 2)", "n/a", " / ".join(f"{ia['group_n'][g]:,}" for g in ("g0", "g1", "g2"))])
    panel_b = ["\\par\\vspace{6pt}", "\\newsavebox{\\tbb}\\sbox{\\tbb}{%", "\\begin{tabular}{p{5.2cm} p{5.6cm} p{5.6cm}}", "\\toprule",
               "\\multicolumn{3}{l}{\\textbf{(b) Pre-emption model: all firms (registered) and innovation-active firms only (sensitivity)}} \\\\", "\\midrule",
               "Quantity & All firms (registered) & Innovation-active firms \\\\", "\\midrule"]
    panel_b += [" & ".join(str(c) for c in row) + " \\\\" for row in rows_b] + ["\\bottomrule", "\\end{tabular}}", "\\usebox{\\tbb}"]

    h5 = S6["h5_stepwise"]["samples"]; P, Mf = h5["pooled"], h5["manufacturing"]
    assert [s["step"] for s in P["steps"]] == [s["step"] for s in Mf["steps"]]
    assert abs(P["steps"][-1]["a0_minus_a2"] - M["tests"]["H5"]["estimate"]) < 1e-9  # last step = the registered model on the same rows
    # revision 19 (focus round 8, M1): step 0 is the pure raw contrast (group dummies only; the script asserts equality with the raw rate
    # difference), step 1 adds the treatment slopes by group, and the regressors of every step are printed from the JSON's design_columns
    assert P["steps"][0]["design_columns"] == ["const", "g0", "g2"] and not P["steps"][0]["treatment_slopes"]
    assert abs(P["steps"][0]["a0_minus_a2"] - P["raw_rates"]["g0_minus_g2"]) < 1e-9 and abs(Mf["steps"][0]["a0_minus_a2"] - Mf["raw_rates"]["g0_minus_g2"]) < 1e-9
    DC = {"const": "1", "g0": "$g_0$", "g2": "$g_2$", "x_g0": "$x g_0$", "x_g1": "$x g_1$", "x_g2": "$x g_2$", "log_employees": "log employees", "log1p_firm_age": "log(1 + age)",
          "group_dom": "domestic group", "group_for": "foreign group", "listed": "listed", "me_mean8": "response-propensity index", "portfolio_breadth": "portfolio breadth",
          "industry FE": "industry FE", "wave FE": "wave FE"}
    def design(step, prev):
        cols = [DC[c] for c in step["design_columns"]]
        if prev is None:
            return ", ".join(cols)
        added = [DC[c] for c in step["design_columns"] if c not in prev["design_columns"]]
        return "previous + " + ", ".join(added)
    rows_c = []
    for g, gl in (("g0", "no-R\\&D-staff"), ("g1", "middle"), ("g2", "high-R\\&D-staff")):
        rows_c.append([f"Raw abandonment rate, {gl} group (\\%)", f"{r(100 * P['raw_rates'][g], 1)} (n = {P['group_n'][g]:,})", f"{r(100 * Mf['raw_rates'][g], 1)} (n = {Mf['group_n'][g]:,})", "n/a"])
    rows_c.append(["Raw rate difference, no-R\\&D-staff $-$ high-R\\&D-staff", r(P["raw_rates"]["g0_minus_g2"], 4, True), r(Mf["raw_rates"]["g0_minus_g2"], 4, True), "n/a"])
    rows_c.append("MIDRULE")
    prev = None
    for i, (sp, sm) in enumerate(zip(P["steps"], Mf["steps"])):
        assert sp["design_columns"] == sm["design_columns"], i
        rows_c.append([f"{i}. " + esc(sp["step"]).replace("(a0 - a2 ", "($a_0 - a_2$ "), f"{r(sp['a0_minus_a2'], 4, True)} ({r(sp['se_cluster'], 4)})", f"{r(sm['a0_minus_a2'], 4, True)} ({r(sm['se_cluster'], 4)})", design(sp, prev)])
        prev = sp
    rows_c.append("MIDRULE")
    rows_c.append(["N (registered model's rows)", f"{P['n']:,}", f"{Mf['n']:,}", "n/a"])
    panel_c = ["\\par\\vspace{6pt}", "\\newsavebox{\\tbc}\\sbox{\\tbc}{%", "\\begin{tabular}{p{5.6cm} r r p{5.4cm}}", "\\toprule",
               "\\multicolumn{4}{l}{\\textbf{(c) H5 intercept contrast $a_0 - a_2$ (cluster-robust SE) as covariate blocks are added}} \\\\", "\\midrule",
               "Step & Pooled & Manufacturing & Regressors (design columns) \\\\", "\\midrule"]
    for row in rows_c:
        panel_c.append("\\midrule" if row == "MIDRULE" else " & ".join(str(c) for c in row) + " \\\\")
    panel_c += ["\\bottomrule", "\\end{tabular}}", "\\usebox{\\tbc}"]

    notes = ("Post-registration sensitivity analyses; "
             "the registered analysis is unchanged, and the labels printed in the `industry (sensitivity)' rows of panel (a) and in panel (b) are the registered decision rule applied to sensitivity $p$-values, not registered decisions. "
             f"Panel (a): same rows and models as Table @@tab:main@@; the industry rows cluster on the two-digit industry, so both waves of an industry fall in one cluster ({ic['tests']['H1']['n_clusters_industry']} clusters against {M['tests']['H1']['n_clusters']} / {M['tests']['H2']['n_clusters']} industry $\\times$ wave cells); wild cluster bootstrap-$t$, {ic['n_boot']:,} draws, Holm across H1 to H5; "
             "for H6 the interval is the 90\\% interval read by the equivalence rule and $p$ the two-sided value for a zero slope. "
             f"Panel (b): the registered pre-emption specification (controls, fixed effects, industry $\\times$ wave clusters, {ia['n_boot']:,} draws) estimated on innovation-active firms only, the population of the abandonment models; H1 and H4 carry one-sided wild $p$-values without Holm adjustment (two tests) and no label; the H6 label applies the registered equivalence rule to the 90\\% interval. "
             "Panel (c): the abandonment model's intercept contrast $a_0 - a_2$ re-estimated on the registered model's listwise-deleted rows as regressors are added in the order shown; the regressors of every step are listed ($g_0$, $g_2$ group dummies with the middle group as reference, $x$ the perceived-threat residual, so $x g_k$ are the treatment slopes by group). Step 0 contains the group dummies alone and equals the raw rate difference exactly; from step 1 on, the contrast is read at a residual of zero; the last step is the registered model. Point estimates with cluster-robust standard errors (industry $\\times$ wave), no bootstrap. Step 0 and the regressor column correct an earlier row that already carried the treatment slopes but was labelled as raw; panels (a) and (b) are unchanged. "
             "")
    body = "\n".join(panel_a + panel_b + panel_c) + f"\n\\par\\vspace{{3pt}}\\parbox{{\\wd\\tba}}{{\\footnotesize {notes}}}"
    return write("sensitivity_round6", body, "\\scriptsize")


def t_jtt_scope_checks():
    """Observed-category correspondence and exploratory collaborative-R&D heterogeneity."""
    S = J("results", "12_jtt_scope_checks.json")
    labels = {"0": "No dedicated R\\&D staff", "1": "Middle R\\&D-staff group", "2": "Above-median R\\&D-staff share"}
    rows_a = []
    for g in ("0", "1", "2"):
        z = S["project_status_by_gap_group"][g]
        rows_a.append([labels[g], f"{z['n_all']:,}", r(100*z["innovation_active_rate"],1), r(100*z["completed_rate_innovation_active"],1), r(100*z["ongoing_rate_innovation_active"],1), r(100*z["new_to_market_rate_product_innovators"],1), f"{z['n_product_innovators']:,}"])
    panel_a = tabular("p{5.2cm} r r r r r r", ["Observed R\\&D-staff group", "All firms", "Innovation active (\\%)", "Completed, active firms (\\%)", "Ongoing, active firms (\\%)", "New to market, product innovators (\\%)", "Product innovators"], rows_a,
                      notes="Panel (a) is descriptive. Completed and ongoing are the questionnaire's project-status items among innovation-active firms; new to market is the reported product-innovation item among product innovators. Mixed ordering across these items does not validate a one-dimensional project-stage interpretation of the R\\&D-staff groups.")
    c = S["collaboration_test"]
    rows_b=[]
    for key,lab in (("inhouse_only_slope","In-house R\\&D only: threat slope"),("collaborative_slope","Collaborative or contracted R\\&D: threat slope"),("collaborative_minus_inhouse","Collaborative minus in-house slope")):
        t=c["tests"][key]; rows_b.append([lab,r(100*t["estimate"],2,True),f"[{r(100*t['ci95_wild'][0],2,True)}, {r(100*t['ci95_wild'][1],2,True)}]",pt(t,"p_two_sided_wild")])
    panel_b = tabular("p{8.0cm} r l r", ["Exploratory comparison", "Estimate (percentage points)", "95\\% wild interval", "Two-sided $p$"], rows_b,
                      notes=f"Panel (b) is post-registration and exploratory. It compares {c['n_inhouse_only']:,} innovation-active firms reporting in-house R\\&D only with {c['n_collaborative']:,} reporting collaborative or contracted-out R\\&D (N = {c['n']:,}); the linear probability model includes the registered controls, R\\&D-staff-group indicators, industry and wave fixed effects, and industry-by-wave wild-bootstrap inference. The collaboration item records whether a firm undertook that activity, not whether the abandoned project was collaborative.").replace("\\tb", "\\tbB")
    body = panel_a + "\\par\\vspace{8pt}" + panel_b
    return write("jtt_scope_checks", body, "\\footnotesize")


def t_mechanisms():
    T = J("results", "08_transcript_codes.json")
    if not T or not T.get("agreement"):
        print("SKIP T_mechanisms (codes not ready)"); return False
    cats = T["categories"]
    rows = []
    for stage in ("A", "B"):
        s = T["shares"][stage]
        for dec, dl in (("A", "accelerate"), ("C", "continue"), ("Q", "stop")):
            d = s["by_decision"].get(dec)
            if not d:
                continue
            rows.append([f"Stage {stage}" if dec == "A" else "", dl, f"{d['n']:,}"] + [r(100 * d[cats[k]], 0) for k in cats])
        rows.append("MIDRULE")
    rows.append(["Judge agreement", "$\\kappa$", f"{T['n_coded_by_both']:,}"] + [(r(T["agreement"][k]["kappa"], 2) if T["agreement"][k]["kappa"] is not None else "n/a$^{\\dagger}$") for k in cats])
    hdr_names = {"M1": "First-mover prize", "M2": "Threat $\\to$ hurry", "M3": "Threat $\\to$ stop", "M4": "Rival position", "M5": "Expected value", "M6": "Sunk / salvage", "M7": "Noise", "M8": "Wait-and-see", "M9": "Firm attributes", "M10": "Irrelevant attribute"}
    body = tabular("l l r " + "r" * len(cats), ["Stage", "Decision", "n"] + [hdr_names[k] for k in cats], rows,
                   notes="Share (\\%) of stated reasons coded 1 by BOTH judge models (Claude fable-5 and GPT-5.6), by stage and decision; last row = Cohen's $\\kappa$ between judges per category. Multi-label coding of " + f"{T['n_reasons']:,}" + " reasons in 25-reason batches; rubric described in the supplementary information. $^{\\dagger}$ $\\kappa$ undefined because both judges coded every reason 0 (percent agreement 100\\%). ")
    return write("mechanisms", body, "\\scriptsize")


if __name__ == "__main__":
    t0 = time.time()
    res = {"variables": t_variables(), "base_rates": t_base_rates(), "model_predictions": t_model_predictions(), "environment": t_environment(), "stageA_cells": t_stage_cells("A"), "stageB_cells": t_stage_cells("B"),
           "agent_contrasts": t_agent_contrasts(), "kis_main": t_kis_main(), "kis_coefficients": t_kis_coefficients(), "robustness": t_robustness(), "placebo_exploratory": t_placebo_exploratory(), "jtt_scope_checks": t_jtt_scope_checks(), "mechanisms": t_mechanisms(),
           "sector_gap": t_sector_gap(), "grid_spec": t_grid_spec(), "descriptives": t_descriptives(), "sensitivity_round6": t_sensitivity_round6()}
    json.dump({"built": time.strftime("%Y-%m-%d %H:%M %Z"), "tables": res}, open(os.path.join(TDIR, "_build.json"), "w"), indent=1)
    print(f"{sum(bool(v) for v in res.values())}/{len(res)} tables in {time.time() - t0:.0f}s")
