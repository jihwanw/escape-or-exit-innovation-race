#!/usr/bin/env python3
"""restructure_gpt.py — structural rewrite of Sections 7.1, 7.2, 7.3 and 8 of paper/main.tex with gpt-6-astra (user request 2026-11-21).

Why: ten focused reviews and the style check after the sentence-level copy-edit all gave the same diagnosis: the discussion reads as
'result -> restriction -> further restriction -> cross-reference' in short corrective sentences. A sentence-level rewrite cannot fix
that; the section has to be re-argued. The model rewrites each section as a whole: claim first, evidence, and each limitation stated
ONCE where it governs the claim (a clause attached to it, or one closing sentence), not as a separate negative sentence after every claim.

Local acceptance checks (never trusted to the model), per section:
  * heading/label lines unchanged; braces balance;
  * multiset of control sequences (macros, \\cite*, \\ref, \\url, ...), digit strings, quoted verdict labels and $..$ segments unchanged;
  * every sentence of the old text that contains an institutional-fact trigger (Act, \\Law*, Restriction of Special Taxation) occurs
    verbatim in the new text;
  * the section is not longer (words) than before; no sentence over 45 words;
  * short corrective sentences (<= 14 words that open with a negation or 'neither/no') fall to at most 40 % of the old count.
A second model call audits dropped content (claims and qualifiers present before and absent after); the list is written to the report.

Usage: AWS_PROFILE=kiro OPENAI_EFFORT=high python code/restructure_gpt.py run | apply
"""
import collections
import concurrent.futures as cf
import json
import re
import sys
from pathlib import Path

sys.argv_backup = sys.argv
sys.argv = [sys.argv[0]]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import restyle_gpt as R  # noqa: E402  (client, invariants helpers, word counter)
sys.argv = sys.argv_backup

OUT = R.OUT
SECTIONS = {"7.1": r"\subsection{Agreement and disagreement between theory, agents and firms}",
            "7.2": r"\subsection{Implications for management}",
            "7.3": r"\subsection{Implications for policy}",
            "8": r"\section{Conclusions}"}
FACT = re.compile(r"\bAct\b|\\Law|Restriction of Special Taxation|Statistics Act")
NEG_SHORT = re.compile(r"^(?:\\?[A-Za-z`'\\]*\s*)?(?:Neither|No\b|Nor\b|It does not|This does not|These do not|The design does not|The data do not|That does not|Both do not|\S+ (?:is|are|does|do|was|were) not\b)", re.S)

SYSTEM = """You are a senior academic editor restructuring one section of a The Journal of Technology Transfer manuscript (LaTeX source; \\Macro tokens are numbers filled in later).
DIAGNOSIS (from ten referee-style reviews): the section reads as 'result -> restriction -> further restriction -> cross-reference', each restriction a short corrective sentence ('X does not ...', 'This is not ...', 'Neither ...'). The qualifications are correct and must stay, but they are accumulated as patches.
TASK: re-argue the section so that it reads as an argument.
 - Each paragraph opens with its claim and carries it through evidence (with the numbers already there) to what follows from it.
 - State each limitation ONCE, where it governs a claim: as a subordinate clause attached to that claim ('..., although ...', 'on the assumption that ...', 'given that ...') or as one closing sentence of the paragraph. If the same limitation appears several times in the section (for example that the R&D-staff proxy measures inputs and not project stage, that estimates are associations, that an interval admits both the predicted size and zero, that a comparison was not run), keep the one placement where it matters most and refer back to it in a few words elsewhere or drop the repeat.
 - Merge the short corrective sentences into the sentences they qualify. At most one sentence in five may open with a negation, and none of them may be shorter than 15 words.
 - Vary sentence length and openings; avoid 'not X but Y', stacked 'therefore', and repeated frames. Plain academic prose, first person where the original uses it, no flourish, no summary or epigram closer.
 - You may merge or split paragraphs and reorder them within the section if the argument reads better.
HARD RULES (checked by program; a violation discards your answer):
 1. Keep every LaTeX control sequence and macro token (\\KISHOnePp{}, \\citep{...}, \\ref{...}, \\%, \\ldots ...) exactly as many times as in the original, and every digit string, every math segment $...$, and every quoted verdict label (`directional', `supported', `not supported', `inconclusive') exactly as many times. You may move them with their sentences.
 2. Do not drop any claim, number, qualifier or caveat; do not add any claim, number, citation or hedge. Merging two statements of the same limitation into one is allowed; losing a distinct limitation is not.
 3. Any sentence of the original containing 'Act', '\\Law...' or 'Restriction of Special Taxation' must appear in your text word for word.
 4. The section must not be longer in words than the original, and no sentence may exceed 45 words.
 5. Do not output the section heading or any \\label line; output only the body paragraphs separated by blank lines.
Return ONLY the rewritten body (LaTeX), no commentary."""

AUDIT = """You compare an ORIGINAL and a REWRITTEN version of one section of a manuscript. List every distinct claim, qualifier, caveat, number-bearing statement or named limitation that is present in ORIGINAL and absent (or materially weakened/strengthened) in REWRITTEN. Ignore wording changes that keep the meaning, ignore merged duplicates of the same limitation, ignore the moving of macros. Return ONLY JSON: {"dropped":[{"original":"<short quote>","issue":"absent|weakened|strengthened|added","note":"<=20 words"}],"added":[{"rewritten":"<short quote>","note":"<=20 words"}]}. Use empty lists if nothing differs in substance."""


def sections(t):
    out = {}
    for k, head in SECTIONS.items():
        i = t.find(head)
        assert i >= 0, head
        j = i + len(head)
        m = re.search(r"\n\\(?:sub)?section\*?\{|\n\\appendix", t[j:])
        e = j + m.start()
        seg = t[j:e]
        lab = re.match(r"(\\label\{[^}]*\})?", seg.lstrip("\n"))
        head_full = head + (lab.group(1) or "") if lab else head
        body_start = j + seg.find(lab.group(1)) + len(lab.group(1)) if lab and lab.group(1) else j
        out[k] = {"start": body_start, "end": e, "body": t[body_start:e].strip("\n")}
    return out


def sents(s):
    return [x for x in re.split(r"(?<=[.?!])\s+(?=[A-Z\\`])", s.replace("\n", " ")) if x.strip()]


def neg_short(s):
    return sum(1 for x in sents(s) if R.WC.words(x) <= 14 and NEG_SHORT.match(x.strip()))


def check(old, new):
    errs = []
    if R.cs_multiset(old) != R.cs_multiset(new): errs.append("control sequences differ: " + str((R.cs_multiset(old) - R.cs_multiset(new)) + (R.cs_multiset(new) - R.cs_multiset(old)))[:140])
    if collections.Counter(re.findall(r"\d+(?:\.\d+)?", old)) != collections.Counter(re.findall(r"\d+(?:\.\d+)?", new)): errs.append("digit strings differ")
    for lab in R.LABELS:
        if old.count(lab) != new.count(lab): errs.append(f"label {lab} count differs")
    if collections.Counter(re.findall(r"\$[^$]+\$", old)) != collections.Counter(re.findall(r"\$[^$]+\$", new)): errs.append("math segments differ")
    if new.count("{") != new.count("}"): errs.append("braces unbalanced")
    if "\\label{" in new.replace("\\label{", "\\label{", 1) and old.count("\\label{") != new.count("\\label{"): errs.append("label lines differ")
    flat_new = re.sub(r"\s+", " ", new)
    for s in sents(old):
        if FACT.search(s) and re.sub(r"\s+", " ", s.strip()) not in flat_new: errs.append("fact sentence not verbatim: " + s[:70])
    if R.WC.words(new) > R.WC.words(old): errs.append(f"longer ({R.WC.words(new)} > {R.WC.words(old)})")
    for s in sents(new):
        if R.WC.words(s) > 45 and not FACT.search(s): errs.append("sentence over 45 words: " + s[:60]); break  # verbatim fact sentences are exempt
    for w, cap in (("although", 1), ("while", 1), ("given that", 1), ("whereas", 1)):  # a new template must not replace the old one
        if len(re.findall(r"\b" + w + r"\b", new, re.I)) > cap: errs.append(f"'{w}' used more than {cap} time(s)")
    n0, n1 = neg_short(old), neg_short(new)
    if n0 and n1 > 0.4 * n0: errs.append(f"short corrective sentences {n0} -> {n1} (> 40% of old)")
    return errs


def cmd_run():
    t = R.MAIN.read_text(encoding="utf-8")
    secs = sections(t)
    c = R.client()
    res = {}

    def one(k):
        old = secs[k]["body"]
        user = f"SECTION {k} — original body ({R.WC.words(old)} words; short corrective sentences: {neg_short(old)}):\n\n{old}"
        best = None
        for attempt in range(3):
            fb = "" if best is None else "\n\nYour previous answer was rejected by the program for: " + "; ".join(best[1]) + ". Fix exactly these problems and return the full section again."
            new = c.call(SYSTEM, user + fb, max_tokens=40000).strip()
            new = re.sub(r"^```(?:latex|tex)?\s*|\s*```$", "", new).strip()
            errs = check(old, new)
            if best is None or len(errs) < len(best[1]): best = (new, errs)
            if not errs: break
        new, errs = best
        aud = {"dropped": [], "added": []}
        if not errs:
            try:
                a = c.call(AUDIT, f"ORIGINAL:\n{old}\n\nREWRITTEN:\n{new}", max_tokens=20000)
                aud = R.jparse(a)
            except Exception as e:  # noqa: BLE001
                aud = {"error": str(e)}
        return k, {"old": old, "new": new, "errors": errs, "accepted": not errs, "audit": aud,
                   "words": [R.WC.words(old), R.WC.words(new)], "neg_short": [neg_short(old), neg_short(new)]}
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for k, v in ex.map(one, list(secs)):
            res[k] = v
            print(k, "accepted" if v["accepted"] else "REJECTED " + "; ".join(v["errors"])[:200], v["words"], "neg-short", v["neg_short"], "audit dropped:", len(v["audit"].get("dropped", [])), flush=True)
    json.dump(res, open(OUT / "restructure.json", "w"), indent=1)


VARY = """Below is a section that was restructured so that limitations sit inside the sentences they qualify. The restructuring replaced short corrective sentences by clauses, and now the same connective frame ('..., although ...', '..., while ...', 'given that ...') repeats in almost every sentence, which reads as machine-patterned in its own way.
TASK: keep the content, the order of the argument and every rule of the earlier instructions, but vary how limitations are attached. Use at most ONE 'although', at most ONE 'while', at most ONE 'whereas' and at most ONE 'given that' in the whole section. For the others use different constructions: 'but', 'yet', 'and', 'only if', 'on the assumption that', 'provided that', 'unless', 'since', 'which means', a participial phrase, a parenthetical, an ordinary two-sentence sequence in which the second sentence is at least 15 words, or a limitation placed once at the end of the paragraph. Vary sentence length (some sentences of 8-14 words that are not negations) and sentence openings. Still no short corrective sentences, no 'not X but Y', no summary closer. Same hard rules as before: identical control sequences, digits, labels and math segments; fact sentences containing Act, \\Law... or Restriction of Special Taxation word for word; not longer in words than the original section; no sentence over 45 words; no heading or label lines. Return ONLY the rewritten body."""


def cmd_vary():
    rw = json.load(open(OUT / "restructure.json"))
    c = R.client()

    def one(k):
        v = rw[k]; old = v["old"]; cur = v["new"]
        best = None
        for attempt in range(3):
            fb = "" if best is None else "\n\nYour previous answer was rejected by the program for: " + "; ".join(best[1]) + ". Fix exactly these problems and return the full section again."
            new = c.call(SYSTEM + "\n\n" + VARY, f"ORIGINAL (for the hard rules; {R.WC.words(old)} words):\n{old}\n\nCURRENT RESTRUCTURED VERSION (to be varied):\n{cur}" + fb, max_tokens=40000).strip()
            new = re.sub(r"^```(?:latex|tex)?\s*|\s*```$", "", new).strip()
            errs = check(old, new)
            if best is None or len(errs) < len(best[1]): best = (new, errs)
            if not errs: break
        new, errs = best
        aud = {"dropped": [], "added": []}
        if not errs:
            aud = R.jparse(c.call(AUDIT, f"ORIGINAL:\n{old}\n\nREWRITTEN:\n{new}", max_tokens=20000))
        return k, new, errs, aud
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for k, new, errs, aud in ex.map(one, list(rw)):
            v = rw[k]; v["new_pass1"] = v["new"]
            if not errs:
                v["new"], v["accepted"], v["errors"], v["audit"] = new, True, [], aud
                v["words"] = [R.WC.words(v["old"]), R.WC.words(new)]; v["neg_short"] = [neg_short(v["old"]), neg_short(new)]
            else:
                v["errors_pass2"] = errs  # keep pass-1 text, flag the failure
            print(k, "varied" if not errs else "pass-2 REJECTED (pass-1 text kept): " + "; ".join(errs)[:200], "audit dropped:", len(aud.get("dropped", [])), flush=True)
    json.dump(rw, open(OUT / "restructure.json", "w"), indent=1)


def cmd_apply():
    t = R.MAIN.read_text(encoding="utf-8")
    (OUT / "main_before_restructure.tex").write_text(t, encoding="utf-8")
    rw = json.load(open(OUT / "restructure.json"))
    secs = sections(t)
    lines = ["# Structural rewrite report (gpt-6-astra), 2026-11-21", ""]
    for k in sorted(rw, key=lambda x: -secs[x]["start"]):  # from the end so offsets stay valid
        v = rw[k]
        if not v["accepted"]:
            lines += [f"## Section {k} — NOT applied: {'; '.join(v['errors'])}", ""]; continue
        s = secs[k]
        assert t[s["start"]:s["end"]].strip("\n") == v["old"], f"section {k} changed since the run"
        t = t[:s["start"]] + "\n\n" + v["new"] + "\n\n" + t[s["end"]:].lstrip("\n")
        lines += [f"## Section {k} — applied ({v['words'][0]} → {v['words'][1]} words; short corrective sentences {v['neg_short'][0]} → {v['neg_short'][1]})", "",
                  "Audit — dropped or changed content flagged by the second model call:", "", json.dumps(v["audit"], indent=1, ensure_ascii=False), "", "BEFORE:", "", v["old"], "", "AFTER:", "", v["new"], ""]
    R.MAIN.write_text(t, encoding="utf-8")
    (OUT / "report_restructure.md").write_text("\n".join(lines), encoding="utf-8")
    print("applied; report written")


if __name__ == "__main__":
    {"run": cmd_run, "vary": cmd_vary, "apply": cmd_apply}[sys.argv[1]]()
