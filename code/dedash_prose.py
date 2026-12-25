"""Rewrite en-dash (--) expressions in prose as dash-free wording (final RP check, 2026-11-21).
Each replacement must match exactly the expected number of times; otherwise abort."""
import sys, pathlib
R = pathlib.Path(__file__).resolve().parents[1]
MAIN = [
 ("(2022--2025; \\NFirms{} firms)", "(2022 to 2025; \\NFirms{} firms)", 1),
 ("The frontier--laggard slope difference is", "The difference between the frontier and laggard slopes is", 1),
 ("before any unpermuted outcome--treatment statistic had been computed", "before any statistic relating an unpermuted outcome to the treatment had been computed", 2),
 ("before the outcome--treatment statistics were computed", "before the statistics relating outcomes to the treatment were computed", 1),
 ("For H1 and H3--H5 the outcome", "For H1 and for H3 to H5 the outcome", 1),
 ("H1--H5", "H1 to H5", None),
 ("H1--H4", "H1 to H4", None),
 ("(reference period 2018--2020)", "(reference period 2018 to 2020)", 1),
 ("IA1--IA6", "IA1 to IA6", None),
 ("the raw 0--5 item row of Table~\\ref{tab:robust} (\\RobRawHOnePp{} percentage points) checks", "the row of Table~\\ref{tab:robust} that uses the raw item, scored 0 to 5 (\\RobRawHOnePp{} percentage points), checks", 1),
 ("The raw 0--5 item is a", "The raw item, scored 0 to 5, is a", 1),
 ("survives the raw 0--5 threat item,", "survives the raw threat item scored 0 to 5,", 1),
 ("The raw 0--5 row places", "The raw-item row places", 1),
 ("the residual--index overlap", "the overlap between the residual and the index", 1),
 ("\\ShareZeroRDManuMinPct--\\ShareZeroRDManuMaxPct\\%", "\\ShareZeroRDManuMinPct\\% to \\ShareZeroRDManuMaxPct\\%", 1),
 ("\\ShareZeroRDServMinPct--\\ShareZeroRDServMaxPct\\%", "\\ShareZeroRDServMinPct\\% to \\ShareZeroRDServMaxPct\\%", 1),
 ("all in the Claude--Korean arm", "all in the Korean-language Claude arm", 1),
 ("the Claude--English arm's H1 interval", "the H1 interval of the English-language Claude arm", 1),
 ("the Claude--Korean placebo contrast", "the placebo contrast of the Korean-language Claude arm", 1),
 ("$a_0 - a_2$ the laggard--frontier difference in adjusted abandonment rates", "$a_0 - a_2$ the difference between laggard and frontier firms in adjusted abandonment rates", 1),
 ("H4, the frontier--laggard difference, is", "H4, the difference between the frontier and laggard slopes, is", 1),
 ("and the frontier--laggard difference falls to", "and the difference between the frontier and laggard slopes falls to", 1),
 ("H3's laggard--frontier difference has the wrong sign", "H3's difference between laggard and frontier firms has the wrong sign", 1),
 ("on the escape margin and laggard--frontier baseline difference", "on the escape margin and on the baseline difference between laggard and frontier firms", 1),
 ("reverses the sign of the frontier--laggard difference", "reverses the sign of the difference between the frontier and laggard slopes", 1),
 ("and the frontier--laggard difference is `directional'", "and the difference between the frontier and laggard slopes is `directional'", 1),
 ("Equations~(\\ref{eq:tech})--(\\ref{eq:stage})", "Equations~(\\ref{eq:tech}) to (\\ref{eq:stage})", 1),
 ("the 0--5 scales are stored as 1--6,", "the scales from 0 to 5 are stored as 1 to 6,", 1),
 ("the funding-source scale 0--3 as 1--4,", "the funding-source scale from 0 to 3 as 1 to 4,", 1),
 ("after the text--code discrepancy was found", "after the discrepancy between the registration text and the code was found", 1),
 ("the controls the laggard--frontier difference is", "the controls the difference between laggard and frontier firms is", 1),
]
SUPP = [
 ("S1--S9 and Tables S.1--S.3", "S1 to S9 and Tables S.1 to S.3", 1),
 ("\\VOneAccelMinPct--\\VOneAccelMaxPct\\%", "\\VOneAccelMinPct\\% to \\VOneAccelMaxPct\\%", 1),
 ("\\VTwoGapZeroQuitMin--\\VTwoGapZeroQuitMax{}", "\\VTwoGapZeroQuitMin{} to \\VTwoGapZeroQuitMax{}", 1),
 ("in the Claude--English arm", "in the English-language Claude arm", 1),
 ("all in the Claude--Korean arm", "all in the Korean-language Claude arm", 1),
 ("episode--period--model keys", "keys formed by episode, period and model", 1),
 ("explicit cost--benefit or expected-value arithmetic", "explicit comparison of costs and benefits, or expected-value arithmetic", 1),
 ("(10--49, 50--299 and 300+ regular employees", "(10 to 49, 50 to 299, and 300 or more regular employees", 1),
 ("(0--9, 10--19, 20--29 and 30+ years)", "(0 to 9, 10 to 19, 20 to 29, and 30 or more years)", 1),
]
def run(path, reps):
    p = R / path; s = p.read_text()
    for old, new, n in reps:
        k = s.count(old)
        if k == 0 or (n is not None and k != n):
            sys.exit(f"{path}: '{old[:50]}' found {k}, expected {n}")
        s = s.replace(old, new)
    p.write_text(s)
    left = [l for l in s.splitlines() if '--' in l and not l.lstrip().startswith('%')]
    print(path, "remaining lines with --:", len(left))
    for l in left: 
        i = l.find('--'); print("   ", l[max(0,i-60):i+40])
run("paper/main.tex", MAIN); run("paper/supplementary.tex", SUPP)
