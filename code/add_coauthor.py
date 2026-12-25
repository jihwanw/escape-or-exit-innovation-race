"""Add Nari Kim as second author (user instruction 2026-11-23: "author에 Nari Kim도 추가", then "모두 다 변경해주세요").
Author details from ~/.kiro/agents/ssci_paper_writer_files/authors_identifiers.json and the SBE R1 title page.
First person singular -> plural. The AI-use declaration sentence is left unchanged (the user edits it)."""
import sys, pathlib
R = pathlib.Path(__file__).resolve().parents[1] / "paper"
MAIN = [
 ("\\hypersetup{pdfauthor={Jihwan Woo}}", "\\hypersetup{pdfauthor={Jihwan Woo; Nari Kim}}", 1),
 ("\\author[a]{Jihwan Woo\\corref{cor1}}\n\\ead{jihwan.woo@gmail.com}\n\\address[a]{Amazon Web Services, Seoul, Republic of Korea}\n\\cortext[cor1]{Corresponding author. ORCID 0000-0002-0424-0242.}",
  "\\author[a]{Jihwan Woo\\corref{cor1}}\n\\ead{jihwan.woo@gmail.com}\n\\author[b]{Nari Kim}\n\\ead{nari.kim@kakao.com}\n\\address[a]{Amazon Web Services, Seoul, Republic of Korea}\n\\address[b]{Korea Institute of Procurement, Seoul, Republic of Korea}\n\\cortext[cor1]{Corresponding author. ORCID 0000-0002-0424-0242 (J. Woo); 0009-0008-9667-622X (N. Kim).}", 1),
 ("I argue that distance", "We argue that distance", 1),
 ("I registered the hypotheses", "We registered the hypotheses", 1),
 ("Before registration I also ran", "Before registration we also ran", 1),
 ("From this literature I take", "From this literature we take", 1),
 ("accelerated effort; I add an outside", "accelerated effort; we add an outside", 1),
 ("where several equilibria exist I use", "where several equilibria exist we use", 1),
 ("I assume that the survey item", "We assume that the survey item", 1),
 ("I solved the three-period game", "We solved the three-period game", 1),
 ("I used six values", "We used six values", 1),
 ("For each candidate prediction, I recorded", "For each candidate prediction, we recorded", 1),
 ("I registered the study", "We registered the study", 1),
 ("I fixed the decision rules", "We fixed the decision rules", 1),
 ("I called two frontier models", "We called two frontier models", 1),
 ("a rule fixed before I read the scan", "a rule fixed before we read the scan", 1),
 ("While drafting I found", "While drafting we found", 1),
 ("and I record this as a partial", "and we record this as a partial", 1),
 ("Holding every other parameter fixed, I scanned", "Holding every other parameter fixed, we scanned", 1),
 ("I executed the analysis script", "We executed the analysis script", 1),
 ("I drafted the `Transformations' entry", "We drafted the `Transformations' entry", 1),
 ("and I discovered the discrepancy", "and we discovered the discrepancy", 1),
 ("from which I draw nothing", "from which we draw nothing", 1),
 ("approved by the author on", "approved by the authors on", 3),
]
SUPP = [("remain with the author and", "remain with the authors and", 1)]
COVER = [
 ("I submit the manuscript", "We submit the manuscript", 1),
 ("For double-blind review I upload", "For double-blind review we upload", 1),
 ("the repository that would identify me is withheld", "the repository that would identify us is withheld", 1),
 ("and I have no competing interests to declare", "and we have no competing interests to declare", 1),
]
TITLE = [
 ("View-only links that reveal the author's identity", "View-only links that reveal the authors' identities", 1),
 ("The repository identifies the author and", "The repository identifies the authors and", 1),
]
def run(name, reps):
    p = R / name; s = p.read_text()
    for o, n, k in reps:
        c = s.count(o)
        if c != k: sys.exit(f"{name}: {o[:50]!r} found {c}, expected {k}")
        s = s.replace(o, n)
    p.write_text(s); print(name, "ok", len(reps))
run("main.tex", MAIN); run("supplementary.tex", SUPP); run("cover_letter.tex", COVER); run("title_page.tex", TITLE)
