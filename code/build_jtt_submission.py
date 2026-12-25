#!/usr/bin/env python3
"""Build the double-anonymous JTT upload set and independently compile its source zip."""
from pathlib import Path
import re,shutil,subprocess,zipfile,hashlib,json
ROOT=Path(__file__).resolve().parents[1]; PAPER=ROOT/'paper'; DEST=PAPER/'submission_JTT_20261224'; SRC=DEST/'latex_source_blinded'
if DEST.exists(): shutil.rmtree(DEST)
SRC.mkdir(parents=True)
# Reader PDFs.
for src,dst in [('main_blinded.pdf','01_Manuscript_Blinded.pdf'),('supplementary.pdf','02_Supplementary_Information.pdf'),('cover_letter.pdf','03_Cover_Letter.pdf')]: shutil.copy2(PAPER/src,DEST/dst)
# Anonymous main source: remove every identity-bearing inactive branch, not merely its rendering.
s=(PAPER/'main.tex').read_text()
s=s.replace('\\newif\\ifanon \\ifdefined\\ANONYMOUS\\anontrue\\fi','\\newif\\ifanon \\anontrue')
s=s.replace('\\newcommand{\\RepoURL}{https://github.com/jihwanw/escape-or-exit-innovation-race}','\\newcommand{\\RepoURL}{}')
s=s.replace('\\ifanon\\hypersetup{pdfauthor={}}\\else\\hypersetup{pdfauthor={Nari Kim; Jihwan Woo}}\\fi','\\hypersetup{pdfauthor={}}')
s=re.sub(r'\\ifanon\\else\n\\author\[1\].*?\\fi\n\n\\abstract',lambda m:'\\abstract',s,count=1,flags=re.S)
s=re.sub(r'\\ifanon\\else\n\\paragraph\{Author contributions\}.*?\\fi\n', '', s, count=1, flags=re.S)
s=s.replace('(\\ifanon links for the editor on the title page; anonymised view-only copy of the registered documents and reproduction package at \\LongUrl{\\OSFReviewCopyURL}\\else registration \\url{\\OSFRegistrationURL}; project \\url{\\OSFProjectURL}\\fi)', '(an anonymised view-only copy of the registered documents and reproduction package is available at \\LongUrl{\\OSFReviewCopyURL})')
s=re.sub(r'\\paragraph\{Data availability\}.*?\n\n\\paragraph\{Pre-registration\}',lambda m:'\\paragraph{Data availability} The Korean Innovation Survey microdata are licensed research-use files of the Science and Technology Policy Institute and cannot be redistributed. Industry entry rates are available through the Korean Statistical Information Service. The code, audited item maps, derived results, model solver, prompts and redacted computational logs are available to reviewers through an anonymised view-only repository at \\LongUrl{\\OSFReviewCopyURL}.\n\n\\paragraph{Pre-registration}',s,count=1,flags=re.S)
s=s.replace('\\ifanon its time-stamped record is available to the editor through the title page, and referees have the anonymised copy at \\LongUrl{\\OSFReviewCopyURL}\\else a view-only link is provided to the editor and referees\\fi', 'its time-stamped record and an anonymised copy are available to editors and referees at \\LongUrl{\\OSFReviewCopyURL}')
(SRC/'main.tex').write_text(s)
# Anonymous supplementary source.
t=(PAPER/'supplementary.tex').read_text().replace('\\newif\\ifanon \\ifdefined\\ANONYMOUS\\anontrue\\fi','\\newif\\ifanon \\anontrue')
t=t.replace('\\newcommand{\\RepoURL}{https://github.com/jihwanw/escape-or-exit-innovation-race}','\\newcommand{\\RepoURL}{}')
t=t.replace('\\ifanon\\hypersetup{pdfauthor={}}\\else\\hypersetup{pdfauthor={Jihwan Woo}}\\fi','\\hypersetup{pdfauthor={}}')
(SRC/'supplementary.tex').write_text(t)
# Minimal anonymous view link, no project comment.
link=(PAPER/'review_links.tex').read_text(); cmd='\\renewcommand{\\OSFReviewCopyURL}{'+re.search(r'\\renewcommand\{\\OSFReviewCopyURL\}\{([^}]+)\}',link).group(1)+'}\n'; (SRC/'review_links.tex').write_text(cmd)
# Dependencies.
for f in ['numbers.tex','refs.bib','refs_manual.bib','sn-jnl.cls','sn-basic.bst']:
 shutil.copy2(PAPER/f,SRC/f)
for d in ['figures','tables_tex']:
 shutil.copytree(PAPER/d,SRC/d,ignore=shutil.ignore_patterns('*.aux','*.log','*.out'))
# Replace identity-bearing public project links in macro source with the anonymous review link.
n=(SRC/'numbers.tex').read_text(); anon=re.search(r'\\renewcommand\{\\OSFReviewCopyURL\}\{([^}]+)\}',cmd).group(1)
n=re.sub(r'\\newcommand\{\\OSFRegistrationURL\}\{[^}]+\}',r'\\newcommand{\\OSFRegistrationURL}{'+anon+'}',n)
n=re.sub(r'\\newcommand\{\\OSFProjectURL\}\{[^}]+\}',r'\\newcommand{\\OSFProjectURL}{'+anon+'}',n)
(SRC/'numbers.tex').write_text(n)
# Compile in a clean context. Main first supplies labels to the supplement; then close cross-references.
def run(args): subprocess.run(args,cwd=SRC,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
run(['pdflatex','-interaction=nonstopmode','-halt-on-error','main.tex']); run(['bibtex','main']); run(['pdflatex','-interaction=nonstopmode','-halt-on-error','main.tex']); run(['pdflatex','-interaction=nonstopmode','-halt-on-error','supplementary.tex']); run(['pdflatex','-interaction=nonstopmode','-halt-on-error','main.tex']); run(['pdflatex','-interaction=nonstopmode','-halt-on-error','supplementary.tex'])
# Verify source and rendered anonymity.
for bad in ['Nari Kim','Jihwan Woo','Amazon Web Services','Korea Institute of Procurement','jihwanw','jihwan.woo','nari.kim']:
 for f in SRC.rglob('*'):
  if f.is_file() and f.suffix.lower() in {'.tex','.bib','.txt','.md'} and bad.lower() in f.read_text(errors='ignore').lower(): raise SystemExit(f'identity {bad} in {f}')
subprocess.run(['pdftotext','-layout','main.pdf','main.txt'],cwd=SRC,check=True)
render=(SRC/'main.txt').read_text(errors='ignore').lower()
for bad in ['nari kim','jihwan woo','amazon web services','korea institute of procurement','jihwan.woo','nari.kim']:
 if bad in render: raise SystemExit(f'rendered identity: {bad}')
# Zip editable source; omit build intermediates and locally rendered test PDFs.
zip_path=DEST/'04_LaTeX_Source_Files_Blinded.zip'
with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED) as z:
 for f in SRC.rglob('*'):
  if f.is_file() and f.suffix.lower() not in {'.aux','.log','.out','.blg','.bbl','.pdf','.txt'}: z.write(f,f.relative_to(SRC))
 # Generated table and figure PDFs are source dependencies and must be present.
 for d in ['figures','tables_tex']:
  for f in (SRC/d).glob('*.pdf'): z.write(f,f.relative_to(SRC))
# Author-side guide.
abstract=re.search(r'\\abstract\{(.*?)\}\n\n\\keywords',s,re.S).group(1).replace('\n',' ')
wc_text=(PAPER/'wordcount.tex').read_text(); abstract_words=re.search(r'\\newcommand\{\\AbstractWords\}\{([^}]+)\}',wc_text).group(1)
guide=f'''# JTT upload guide\n\nTitle: Entry Threat and Two Margins of Incumbent Innovation: Preemption and Project Abandonment in Korean Firms\n\nArticle type: Research article\n\nKeywords: entrepreneurial entry; incumbent innovation; project abandonment; innovation race; pre-registration; Korean Innovation Survey\n\nJEL: L13; O31; O32; C72; C93\n\nFiles:\n- 01_Manuscript_Blinded.pdf — manuscript\n- 02_Supplementary_Information.pdf — supplementary information\n- 03_Cover_Letter.pdf — cover letter\n- 04_LaTeX_Source_Files_Blinded.zip — complete anonymous LaTeX source\n\nAuthor details and declarations are entered in SNAPP fields. Do not upload a separate title page unless the live portal requests one. Choose the subscription route. Stop if the portal displays a submission fee.\n\nThe manuscript abstract is {abstract_words} words, within the journal's 150–250 word range.\n'''
(DEST/'SUBMISSION_GUIDE.md').write_text(guide)
# The verified source tree is an intermediate; the upload is the zip above.
shutil.rmtree(SRC)
# Checksums.
manifest={}
for f in sorted(DEST.iterdir()):
 if f.is_file(): manifest[f.name]={'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
(DEST/'SHA256SUMS.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(DEST)
