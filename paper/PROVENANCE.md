# PROVENANCE — author-side float and prose traceability

This file is not part of the reader-facing manuscript. Public captions and notes contain only the information needed to interpret each float.

Prose statistics: `paper/numbers.tex` and `paper/numbers.json` ← `code/make_numbers.py` ← the declared result files recorded per macro in `paper/numbers.json`.

| Float | Rendered file | Generator | Result files or verified records |
|---|---|---|---|
| Table 1 (`tab:theory`) | `paper/tables_tex/T_theory.pdf` | author synthesis | verified references in `paper/refs.bib`; logic recorded in `docs/LITERATURE_MAP.md` |
| Table 2 (`tab:model`) | `paper/tables_tex/T_model_predictions.pdf` | `code/make_tables.py` | `results/03_model_predictions.json` |
| Figure 1 (`fig:model`) | `paper/figures/fig_model_comparative_statics.pdf` | `code/make_figures.py` | `results/03_grid_outcomes.parquet` |
| Table 3 (`tab:variables`) | `paper/tables_tex/T_variables.pdf` | `code/make_tables.py` | `item_maps/item_map_escape_exit.json`; `item_maps/item_wording_en.json` |
| Table 4 (`tab:base`) | `paper/tables_tex/T_base_rates.pdf` | `code/make_tables.py` | `results/02_marginals.json` |
| Table 5 (`tab:jttscope`) | `paper/tables_tex/T_jtt_scope_checks.pdf` | `code/make_tables.py` | `results/12_jtt_scope_checks.json` |
| Table 6 (`tab:descriptives`) | `paper/tables_tex/T_descriptives.pdf` | `code/make_tables.py` | `results/11_descriptives.json` |
| Table 7 (`tab:agentcontrasts`) | `paper/tables_tex/T_agent_contrasts.pdf` | `code/make_tables.py` | `prereg/agent_predictions_v1.json` |
| Table 8 (`tab:main`) | `paper/tables_tex/T_kis_main.pdf` | `code/make_tables.py` | `results/06_kis_main.json` |
| Figure 2 (`fig:coef`) | `paper/figures/fig_kis_coefficients.pdf` | `code/make_figures.py` | `results/06_kis_main.json` |
| Table 9 (`tab:coef`) | `paper/tables_tex/T_kis_coefficients.pdf` | `code/make_tables.py` | `results/06_kis_main.json` |
| Table 10 (`tab:robust`) | `paper/tables_tex/T_robustness.pdf` | `code/make_tables.py` | `results/06_kis_main.json`; `results/07b_robustness_gap_proxy.json`; `results/07d_robustness_threat_residual.json` |
| Table 11 (`tab:placebo`) | `paper/tables_tex/T_placebo_exploratory.pdf` | `code/make_tables.py` | `results/06_kis_main.json`; `results/07_kis_exploratory.json` |
| Table A.1 (`tab:grid`) | `paper/tables_tex/T_grid_spec.pdf` | `code/make_tables.py` | `results/03_model_predictions_rungrid_raw.json`; `results/03_grid_outcomes.parquet` |
| Table B.1 (`tab:sectorgap`) | `paper/tables_tex/T_sector_gap.pdf` | `code/make_tables.py` | `results/07c_sector_gap_counts.json` |
| Table C.1 (`tab:env`) | `paper/tables_tex/T_environment.pdf` | `code/make_tables.py` | `results/05_agent_stage_b.json` |
| Table E.1 (`tab:sens`) | `paper/tables_tex/T_sensitivity_round6.pdf` | `code/make_tables.py` | `results/10_sensitivity_round6.json`; `results/06_kis_main.json` |
| Table S.1 (`tab:stagea`) | `paper/tables_tex/T_stageA_cells.pdf` | `code/make_tables.py` | `results/04_agent_stage_a.json` |
| Table S.2 (`tab:stageb`) | `paper/tables_tex/T_stageB_cells.pdf` | `code/make_tables.py` | `results/05_agent_stage_b.json` |
| Table S.3 (`tab:mech`) | `paper/tables_tex/T_mechanisms.pdf` | `code/make_tables.py` | `results/08_transcript_codes.json` |
