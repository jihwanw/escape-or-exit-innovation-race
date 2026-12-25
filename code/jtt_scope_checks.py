#!/usr/bin/env python3
"""JTT scope checks: observed project-status ordering and collaborative-R&D heterogeneity."""
from pathlib import Path
import json,time
import numpy as np
import pandas as pd
import analysis_prereg as A
ROOT=Path(__file__).resolve().parents[1]

def rank_clean(X,substantive):
 X=X.loc[:,(X!=0).any(axis=0)]; keep=[c for c in substantive if c in X]; rank=np.linalg.matrix_rank(X[keep].to_numpy())
 for c in [c for c in X if c not in keep]:
  cand=keep+[c]; nr=np.linalg.matrix_rank(X[cand].to_numpy())
  if nr>rank: keep.append(c); rank=nr
 out=X[keep]; assert np.linalg.matrix_rank(out.to_numpy())==out.shape[1]
 return out

def main():
 p=A.load_panel(); status={}
 for g,d in p.groupby('gap3'):
  active=d[d.innov_active==1]; prod=d[d.MF1.notna()]
  status[str(int(g))]={'n_all':len(d),'innovation_active_rate':float(d.innov_active.mean()),'completed_rate_all':float(d.IA1.mean()),'ongoing_rate_all':float(d.IA2.mean()),'new_to_market_rate_product_innovators':float(prod.MF1.mean()),'n_product_innovators':len(prod),'n_innovation_active':len(active),'completed_rate_innovation_active':float(active.IA1.mean()),'ongoing_rate_innovation_active':float(active.IA2.mean()),'abandonment_rate_innovation_active':float(active.IA3.mean())}
 q=p[p.innov_active==1].copy(); q['collaborative']=((q.IA5==1)|(q.IA6==1)).astype(float); q['inhouse_only']=((q.IA4==1)&(q.IA5==0)&(q.IA6==0)).astype(float)
 d=q[(q.collaborative==1)|(q.inhouse_only==1)].copy()
 cols=['quit_any','entry_threat_resid','gap3','industry2','wave','cluster_industry_wave','collaborative']+A.CONTROLS_QUIT
 d=d.dropna(subset=cols)
 g0=(d.gap3==0).astype(float); g2=(d.gap3==2).astype(float); x=d.entry_threat_resid.astype(float); c=d.collaborative
 X=pd.DataFrame({'const':1.0,'g0':g0,'g2':g2,'x':x,'collaborative':c,'x_collaborative':x*c},index=d.index)
 for k in A.CONTROLS_QUIT: X[k]=d[k].astype(float)
 fe=pd.concat([pd.get_dummies(d.industry2.astype(int).astype(str),prefix='ind',drop_first=True,dtype=float),pd.get_dummies(d.wave.astype(str),prefix='w',drop_first=True,dtype=float)],axis=1)
 X=rank_clean(pd.concat([X,fe],axis=1),['const','g0','g2','x','collaborative','x_collaborative']+A.CONTROLS_QUIT)
 cl=d.cluster_industry_wave.astype(str); y=d.quit_any.astype(float)
 tests={
  'inhouse_only_slope':A.wild_cluster_bootstrap_t(y,X,cl,{'x':1.0},999,20261224),
  'collaborative_minus_inhouse':A.wild_cluster_bootstrap_t(y,X,cl,{'x_collaborative':1.0},999,20261225),
  'collaborative_slope':A.wild_cluster_bootstrap_t(y,X,cl,{'x':1.0,'x_collaborative':1.0},999,20261226)}
 out={'built':time.strftime('%Y-%m-%d %H:%M %Z'),'label':'Post-registration JTT scope checks; descriptive correspondence and exploratory collaboration heterogeneity','project_status_by_gap_group':status,'collaboration_test':{'sample_rule':'innovation-active firms with collaborative or contracted-out R&D (IA5 or IA6) versus in-house R&D only (IA4 and neither IA5 nor IA6)','n':len(d),'n_collaborative':int(d.collaborative.sum()),'n_inhouse_only':int((d.inhouse_only==1).sum()),'n_clusters':int(cl.nunique()),'design_columns':list(X.columns),'rank':int(np.linalg.matrix_rank(X.to_numpy())),'tests':tests}}
 (ROOT/'results/12_jtt_scope_checks.json').write_text(json.dumps(out,indent=1)+'\n')
 print(json.dumps(out,indent=2))
if __name__=='__main__':main()
