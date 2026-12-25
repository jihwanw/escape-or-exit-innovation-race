#!/usr/bin/env python3
"""Sentence-level count, universal and caption controls for the JTT manuscript."""
from pathlib import Path
import json
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
J=lambda p:json.load(open(ROOT/p))
panel=pd.read_parquet(ROOT/'data/analysis_panel.parquet')
main=J('results/06_kis_main.json'); marg=J('results/02_marginals.json'); model=J('results/03_model_predictions.json')
a=J('results/04_agent_stage_a.json'); b=J('results/05_agent_stage_b.json'); pred=J('prereg/agent_predictions_v1.json')
codes=J('results/08_transcript_codes.json'); flow=J('results/SAMPLE_FLOW.json'); ptests=J('results/01_panel_tests.json'); build=J('results/01_build_summary.json')
# Two documented missing-value treatments are grounded in the wave-specific item maps.
map24=J('item_maps/item_map_2024M.json'); map25=J('item_maps/item_map_2025S.json')
sentinel_items={x['variable'] for x in map24['items'] if x.get('data_values_observed',{}).get('max')==99999999}
found25=next(x for x in map25['items'] if x['variable']=='OPBIZ_DE_3')
assert sentinel_items=={'Q12K1_1','Q12K1_2'}
assert found25['data_values_observed']['min']==30 and panel.loc[panel.wave=='2025S','found_year'].isna().sum()==1
assert build['sentinels_treated_as_missing']=={'2024M:RDEXP':[99999999], '2024M:NONRDEXP':[99999999]}
# Core sample and instrument counts.
assert len(panel)==16595 and panel.wave.nunique()==4 and panel.sector.nunique()==2
assert set(panel.wave)=={'2022M','2023S','2024M','2025S'}
assert panel.duplicated(['wave','firm_id']).sum()==0 and flow['reconciles']
assert set(main['main']['decisions'])=={'H1','H2','H3','H4','H5','H6'}
assert set(panel.gap3.dropna().unique())=={0.0,1.0,2.0}
assert all(panel[f'ME{i}'].notna().all() for i in range(1,9))
assert ptests['status']=='PASS' and all(x['pass'] for x in ptests['tests'].values())
# Model definition and screened predictions.
assert model['n_grid_points']==1152
assert len(model['theta_grid'])==6
assert model['decisions']['P1']['candidate'] and model['decisions']['P2']['candidate']
# Agent design and frozen prediction counts.
assert len(a['by_model_lang'])==4 and len(b['by_model_lang'])==4
assert all(len(v['cells'])==12 for v in a['by_model_lang'].values())
assert set(pred['predictions'])=={'H1','H2','H3','H4','H5','H6'}
assert all(pred['predictions'][h]['stage_a']['consensus']=='+' for h in ['H1','H2','H3','H4','H5'])
assert pred['predictions']['H6']['stage_b']['consensus']=='0'
# Outcomes, robustness, placebos and coding claims.
assert len(main['robustness'])==8 and len(main['placebo'])==2
assert not any(v['any_significant_two_sided_5pct'] for v in main['placebo'].values())
assert codes['n_reasons']>0 and codes['n_coded_by_both']>0
assert codes['agreement']['M10']['kappa'] is None
scope=J('results/12_jtt_scope_checks.json'); pipeline=J('results/PIPELINE_CONTROLS_JTT.json')
assert len(pipeline['design_rank'])==4
assert all(v['rank']==v['columns'] and v['status']=='PASS' for v in pipeline['design_rank'].values())
assert scope['collaboration_test']['rank']==len(scope['collaboration_test']['design_columns'])
assert scope['collaboration_test']['n']==scope['collaboration_test']['n_collaborative']+scope['collaboration_test']['n_inhouse_only']
assert scope['project_status_by_gap_group']['2']['ongoing_rate_innovation_active'] > scope['project_status_by_gap_group']['0']['ongoing_rate_innovation_active']
assert scope['project_status_by_gap_group']['2']['completed_rate_innovation_active'] < scope['project_status_by_gap_group']['0']['completed_rate_innovation_active']
assert scope['project_status_by_gap_group']['2']['new_to_market_rate_product_innovators'] > scope['project_status_by_gap_group']['0']['new_to_market_rate_product_innovators']
# Every generated float named in the manuscript exists; rendered-caption comparison is completed separately.
for f in ['T_model_predictions','T_variables','T_base_rates','T_descriptives','T_agent_contrasts','T_kis_main','T_kis_coefficients','T_robustness','T_placebo_exploratory','T_jtt_scope_checks','T_grid_spec','T_sector_gap','T_environment','T_sensitivity_round6','T_stageA_cells','T_stageB_cells','T_mechanisms','T_theory']:
 assert (ROOT/'paper/tables_tex'/f'{f}.pdf').exists(), f
for f in ['fig_model_comparative_statics','fig_kis_coefficients']:
 assert (ROOT/'paper/figures'/f'{f}.pdf').exists(), f
# Planned archive metadata is identical in both manuscript sources; no release exists before acceptance.
release='\\newcommand{\\RepoReleaseTag}{v2.0-jtt-submission}'
assert release in (ROOT/'paper/main.tex').read_text() and release in (ROOT/'paper/supplementary.tex').read_text()
print('claim_assertions: PASS')
print('RESULT: PASS')
