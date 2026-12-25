#!/usr/bin/env python3
"""restyle_gpt.py — style copy-edit of the main text of paper/main.tex with gpt-6-astra (user request 2026-11-21).

Pass 1 (detect): the model reads every eligible paragraph and returns the ones that read as machine-patterned, with the tell types.
Pass 2 (rewrite): each flagged paragraph is rewritten with the same meaning in varied wording. A rewrite is ACCEPTED only if every
invariant holds; otherwise the original paragraph stays and the failure is reported.

Invariants (checked locally, never trusted to the model):
  * the multiset of control sequences (numbers.tex macros, \\cite*/\\ref/\\label/\\url, \\%, ...) is unchanged (formatting-only \\emph,
    \\textit are free);
  * the multiset of digit strings and of the quoted verdict labels (`directional', `supported', `not supported', `inconclusive',
    `equivalence', `positive effect', `negative effect') is unchanged;
  * math segments ($...$) are unchanged as a multiset; braces balance;
  * the word count (wordcount_sections.words) does not grow;
  * no sentence in the new text is longer than 45 words.
Paragraphs that contain display environments, captions, \\paragraph headings, or any institutional-fact trigger (Act, Article, approval,
Gallup, \\Law*) are never sent to the model. The AI-use declaration is outside the processed region (author edits it).

Usage: AWS_PROFILE=kiro OPENAI_EFFORT=high python code/restyle_gpt.py detect|rewrite|apply [--ids P012,P013]
Outputs under paper/reviews/restyle_2026-11-21/ (paragraphs.json, flagged.json, rewrites.json, report.md, main_before.tex).
"""
import argparse
import collections
import concurrent.futures as cf
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN = ROOT / "paper" / "main.tex"
OUT = ROOT / "paper" / "reviews" / "restyle_2026-11-21"
sys.path.insert(0, os.path.expanduser("~/.kiro/agents/ssci_paper_writer_files"))
from cross_review import OpenAIConverse  # noqa: E402

spec = importlib.util.spec_from_file_location("wc", ROOT / "code" / "wordcount_sections.py")
WC = importlib.util.module_from_spec(spec); spec.loader.exec_module(WC)
MODEL = "us.openai.gpt-6-astra"
FREE_CS = {"emph", "textit", "textbf"}
LABELS = ["`directional'", "`supported'", "`not supported'", "`inconclusive'", "`equivalence'", "`positive effect'", "`negative effect'", "`equivalence (no positive effect)'"]
SKIP = re.compile(r"\\begin\{|\\end\{|\\caption|\\includegraphics|\\label\{|\\paragraph\{|\\section|\\subsection|\\Law|\bAct\b|Article|approval|Gallup|\\item|\\bibliograph")


def regions():
    t = MAIN.read_text(encoding="utf-8")
    a0 = t.find("\\begin{abstract}"); a1 = t.find("\\end{abstract}")
    m0 = t.find("\\section{Introduction}"); m1 = t.find("\\appendix")
    return t, (a0 + len("\\begin{abstract}"), a1), (m0, m1)


def paragraphs():
    t, (a0, a1), (m0, m1) = regions()
    out, pid = [], 0
    for (s, e, kind) in ((a0, a1, "abstract"), (m0, m1, "main")):
        pos = s
        for chunk in re.split(r"(\n\s*\n)", t[s:e]):
            if chunk.strip() and not re.fullmatch(r"\n\s*\n", chunk):
                body = chunk.strip("\n")
                start = t.find(body, pos)
                if start >= 0:
                    pos = start + len(body)
                    pid += 1
                    elig = (not SKIP.search(body)) and len(body.split()) >= 25 and not body.lstrip().startswith("%")
                    out.append({"id": f"P{pid:03d}", "kind": kind, "start": start, "text": body, "eligible": bool(elig), "words": WC.words(body)})
            else:
                pos += len(chunk)
    return out


def cs_multiset(s):
    return collections.Counter(c for c in re.findall(r"\\([A-Za-z]+)", s) if c not in FREE_CS)


def invariants(old, new):
    errs = []
    if cs_multiset(old) != cs_multiset(new): errs.append("control sequences differ: " + str((cs_multiset(old) - cs_multiset(new)) + (cs_multiset(new) - cs_multiset(old)))[:120])
    if collections.Counter(re.findall(r"\d+(?:\.\d+)?", old)) != collections.Counter(re.findall(r"\d+(?:\.\d+)?", new)): errs.append("digit strings differ")
    for lab in LABELS:
        if old.count(lab) != new.count(lab): errs.append(f"label {lab} count differs")
    if collections.Counter(re.findall(r"\$[^$]+\$", old)) != collections.Counter(re.findall(r"\$[^$]+\$", new)): errs.append("math segments differ")
    if new.count("{") != new.count("}"): errs.append("braces unbalanced")
    if WC.words(new) > WC.words(old): errs.append(f"longer ({WC.words(new)} > {WC.words(old)} words)")
    for sent in re.split(r"(?<=[.?!])\s+(?=[A-Z\\`])", new):
        if WC.words(sent) > 45: errs.append("sentence over 45 words: " + sent[:60]); break
    if re.search(r"\n\s*\n", new.strip()): errs.append("paragraph split")
    return errs


DETECT = """You are a senior academic copy-editor reading the main text of a The Journal of Technology Transfer manuscript (LaTeX source; \\Macro tokens are numbers filled in later). Paragraphs are listed with ids.
Task: identify the paragraphs an experienced editor would read as machine-patterned, and say why. Tells to look for (use these codes):
 A  verdict-limitation chain: result sentence, then a limitation, then a further limitation or cross-reference, repeated paragraph after paragraph
 B  the same verdict or estimate narrated again in a later section
 C  semicolon-chained sentence that carries several steps
 D  repeated sentence frame across neighbouring sentences or paragraphs (same opening words, same clause order)
 E  summary or epigram closer that restates the paragraph
 F  stock connectives or hedges stacked (therefore/thus/so ... and ... which)
 G  uniform sentence rhythm (every sentence 25-40 words, no short sentence)
 H  abstract noun phrases where a plain statement of what was done or found would do
Return ONLY JSON: {"flagged":[{"id":"P012","severity":1|2|3,"tells":["A","D"],"note":"<=20 words"}]} where severity 3 = clearly patterned. Flag every paragraph with severity>=2 and at most 25% of the others as severity 1. Do not flag paragraphs that are already plain and varied."""

REWRITE = """You are a senior academic copy-editor rewriting paragraphs of a The Journal of Technology Transfer manuscript (LaTeX source). Rewrite each given paragraph so that it says exactly the same thing in varied, plain wording and does not read as machine-patterned.
HARD RULES (a paragraph violating any is discarded automatically):
 1. Keep every LaTeX control sequence and macro token (e.g. \\KISHOnePp{}, \\citep{...}, \\ref{...}, \\%, \\ldots) exactly as many times as in the original; you may move them with the sentence they belong to. Keep every number or digit string, every math segment $...$, and every quoted verdict label (`directional', `supported', `not supported', `inconclusive') exactly as many times as in the original.
 2. Keep every qualifier, every named limitation and every caveat. Do not add claims, numbers, citations or hedges. Do not drop content.
 3. The rewrite must not be longer (in words) than the original, and no sentence may exceed 45 words.
 4. Keep it one paragraph, first-person where the original uses it, past/present tense as the original.
STYLE: vary sentence length (mix a few 6-12 word sentences with longer ones); vary how sentences open; replace chains of semicolons with separate sentences; state a limitation once, where it governs the claim, and refer back with a few words instead of restating it; end the paragraph where the reasoning ends, without a summary or epigram; prefer concrete subjects and active verbs; avoid 'not X but Y' contrasts, stacked 'therefore/thus', and repeated sentence frames. Plain academic prose, no flourish.
Return ONLY JSON: {"rewrites":[{"id":"P012","text":"<the rewritten paragraph, LaTeX, no surrounding quotes>"}]} with one entry per input id."""


def client():
    return OpenAIConverse(MODEL)


def jparse(txt):
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0))


def cmd_detect():
    OUT.mkdir(parents=True, exist_ok=True)
    ps = paragraphs()
    json.dump([{k: v for k, v in p.items() if k != "start"} for p in ps], open(OUT / "paragraphs.json", "w"), indent=1)
    el = [p for p in ps if p["eligible"]]
    print(f"{len(ps)} paragraphs, {len(el)} eligible ({sum(p['words'] for p in el)} words)")
    user = "\n\n".join(f"[{p['id']}] ({p['kind']})\n{p['text']}" for p in el)
    c = client(); print("model:", c.model, flush=True)
    rep = jparse(c.call(DETECT, user, max_tokens=40000))
    json.dump(rep, open(OUT / "flagged.json", "w"), indent=1)
    fl = rep["flagged"]; print("flagged:", len(fl), collections_count([f["severity"] for f in fl]))


def collections_count(xs):
    return dict(collections.Counter(xs))


def cmd_rewrite(ids=None, min_sev=2, batch=6):
    ps = {p["id"]: p for p in paragraphs()}
    fl = json.load(open(OUT / "flagged.json"))["flagged"]
    todo = [f["id"] for f in fl if f["severity"] >= min_sev and (not ids or f["id"] in ids) and ps[f["id"]]["eligible"]]
    print("rewriting", len(todo), "paragraphs", flush=True)
    c = client()
    batches = [todo[i:i + batch] for i in range(0, len(todo), batch)]

    def run(b):
        tells = {f["id"]: f for f in fl}
        user = "\n\n".join(f"[{i}] (flagged for {','.join(tells[i]['tells'])}: {tells[i].get('note', '')})\n{ps[i]['text']}" for i in b)
        for _ in range(2):
            try:
                return jparse(c.call(REWRITE, user, max_tokens=40000))["rewrites"]
            except Exception as e:  # noqa: BLE001
                err = e
        print("batch failed", b, err); return []
    res = {}
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        for rws in ex.map(run, batches):
            for r in rws: res[r["id"]] = r["text"].strip("\n")
    out = {}
    for i, new in res.items():
        errs = invariants(ps[i]["text"], new)
        out[i] = {"old": ps[i]["text"], "new": new, "errors": errs, "accepted": not errs}
    json.dump(out, open(OUT / "rewrites.json", "w"), indent=1)
    print("returned", len(out), "accepted", sum(v["accepted"] for v in out.values()), "rejected", sum(not v["accepted"] for v in out.values()))


def cmd_apply():
    t = MAIN.read_text(encoding="utf-8")
    (OUT / "main_before.tex").write_text(t, encoding="utf-8")
    rw = json.load(open(OUT / "rewrites.json"))
    lines = ["# Restyle report (gpt-6-astra), 2026-11-21", ""]
    n = 0
    for i, v in rw.items():
        if v["accepted"] and t.count(v["old"]) == 1:
            t = t.replace(v["old"], v["new"]); n += 1
            lines += [f"## {i} — applied ({WC.words(v['old'])} → {WC.words(v['new'])} words)", "", "BEFORE:", "", v["old"], "", "AFTER:", "", v["new"], ""]
        else:
            lines += [f"## {i} — NOT applied: {'; '.join(v['errors']) or 'old text not unique'}", ""]
    MAIN.write_text(t, encoding="utf-8")
    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print("applied", n, "of", len(rw))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["detect", "rewrite", "apply"]); ap.add_argument("--ids", default=""); ap.add_argument("--min-sev", type=int, default=2)
    a = ap.parse_args()
    {"detect": cmd_detect, "rewrite": lambda: cmd_rewrite(set(a.ids.split(",")) if a.ids else None, a.min_sev), "apply": cmd_apply}[a.cmd]()
