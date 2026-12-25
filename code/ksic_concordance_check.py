#!/usr/bin/env python3
"""Verify KIS two-digit industry codes against paired waves and KOSIS labels."""
from pathlib import Path
import json,re,unicodedata
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
def parse(w):
 m=json.load(open(ROOT/f'item_maps/item_map_{w}.json')); e=next(x for x in m['items'] if x['construct_id']=='INDUSTRY2'); out={}
 for x in e['values']:
  mm=re.match(r'^(\d+)\.\s*(.*)$',x); out[mm.group(1).zfill(2)]=mm.group(2)
 return out
def norm(x): return re.sub(r'[^0-9가-힣]','',unicodedata.normalize('NFC',str(x))).replace('서비스업','').replace('업','')
def main():
 kis={w:parse(w) for w in ['2022M','2023S','2024M','2025S']}; k=pd.read_csv(ROOT/'data/entry_rates_industry_year.csv',encoding='utf-8-sig',dtype={'ksic2':str}); ku=k.groupby('ksic2',as_index=False)['ksic2_name'].first(); kn={str(r.ksic2).zfill(2):r.ksic2_name for r in ku.itertuples(index=False) if str(r.ksic2).isdigit()}
 assert set(kis['2022M'])==set(kis['2024M']) and set(kis['2023S'])==set(kis['2025S'])
 missing={w:sorted(set(v)-set(kn)) for w,v in kis.items()}; assert not any(missing.values())
 pairs={}; wording=[]
 for w,v in kis.items():
  pairs[w]={c:{'kis':lab,'kosis':kn[c],'normalised_equal':norm(lab)==norm(kn[c])} for c,lab in v.items()}
 # Code 47 in the 2025 codebook has a one-character wording typo; the 2023 label and KOSIS agree on 자동차.
 assert kis['2025S']['47']=='소매업; 자동체 제외' and kis['2023S']['47']=='소매업; 자동차 제외' and '자동차' in kn['47']
 wording.append({'wave':'2025S','code':'47','printed':'소매업; 자동체 제외','paired_wave_and_kosis':'소매업; 자동차 제외','treatment':'retain code 47; describe with verified KOSIS label'})
 out={'status':'PASS','manufacturing_codes':len(kis['2022M']),'services_codes':len(kis['2023S']),'paired_wave_code_sets_identical':True,'all_codes_present_in_kosis':True,'documented_wording_differences':wording,'comparisons':pairs}
 (ROOT/'results/13_ksic_concordance.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n'); print(json.dumps({k:v for k,v in out.items() if k!='comparisons'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
