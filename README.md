# Data and code: bilateral decision margins per end use and the shared-equipment charging rule (Portugal)

Replication material for a single-author manuscript under double-anonymous review. In 24 cells (eight Portuguese
reference residential buildings in three climates: Coimbra, Bragança and Évora), the manuscript compares three rules
for charging equipment that serves more than one end use, shows that the 30-year financial global cost (FIN30) of each
system triple is affine in the useful energy need of each end use under the legacy rule, derives bilateral decision
margins per end use in closed form, and tests them against the engine and against three perturbations taken from two
source studies cited in the manuscript.

## What is in the repository

| Path | What it is |
|---|---|
| `margens_independentes_p39.py` | The external auditor's independent implementation of the margins. Standard library only; reproduces the public case without the engine and without any other file of this repository. |
| `resultados/` | 18 archived result and coefficient files, plus the revised method-step input and output. |
| `verify_method_step.py` | Standalone check of the seasonal-to-monthly method step across 24 cells and 320 triples per cell. |
| `figuras/` | Figures 1-3 of the manuscript (SVG) and, for each, the text file with the plotted values written by the same script. |
| `producao_requer_motor_privado/` | The 20 scripts that wrote the files in `resultados/` and `figuras/`. They need the proprietary engine (see below) and are provided for transparency only. |
| `SHA256SUMS.txt` | SHA-256 of every other file (see "Line endings and checksums"). |
| `LICENSE` | MIT for code; CC BY 4.0 for data and figures. |

## Checking the public case without the engine

`resultados/caso_publico_RB3_Coimbra_C2.json` holds, for the cell RB3|Coimbra: the floor area, the useful energy needs
by end use, the fixed cost and the three slopes of each of the 320 alternatives (as exact decimal strings), the domain
D = (-1, +3] and the expected result (winner, FIN30 and the margins per end use). From the repository root:

    python margens_independentes_p39.py --check resultados/caso_publico_RB3_Coimbra_C2.json

prints `Reproduced: RB3|Coimbra` (Python 3, standard library only; checked with Python 3.10 and 3.14). The script recalculates
the winner and the margins in exact rational arithmetic and asserts that they equal the stored `expected` block; a
change of 1e-6 in the heating slope of the rival `3-1-1` makes it fail. This is the case of Figure 1 and Sections 2.3-2.4. Run it with standard Python and assertions enabled, not with `-O`,
`-OO` or `PYTHONOPTIMIZE`; use `SHA256SUMS.txt` to check file integrity.
`source_sha256_lf` in the same file gives the SHA-256 of the three files in `resultados/` from which the case was built
(`grelha_expedito_C2.json` and the two `coeficientes_expedito_*.csv`).

## The result files

Field names and free-text notes inside the files are in Portuguese. Where present, `meta` blocks record the engine configuration, the
SHA-256 of the inputs and the pre-registration under which each file was produced.

| File | What it holds | Manuscript |
|---|---|---|
| `grelha_expedito_C2.json` | Per cell: floor area, base useful energy needs by end use (kWh/year), the winning triple and the three best triples | Sections 2.1, 2.3 |
| `coeficientes_expedito_f0.csv`, `coeficientes_expedito_declives.csv` | Fixed cost and slopes (EUR per kWh of useful need) per alternative | Sections 2.1, 2.4; public case |
| `teste_afinidade_C2.json` | Affinity of FIN30 in the needs, checked on the engine (second differences and slopes), with a perturbation of 1e-6 that the check detects | Section 2.1 |
| `fidelidade_envolvente_a15_C2.json` | Fidelity checks of the surrogate in the 24 cells (two checks per cell; largest deviation 7.4e-13 EUR/m²) | Section 2.1 |
| `contagem_empates_saturacoes_24celulas_C2.json` | Ties, saturations, smallest gap to the second-best triple and smallest margins, per cell | Section 2.3 |
| `caso_publico_RB3_Coimbra_C2.json` | The public case (above) | Sections 2.3, 2.4, Figure 1 |
| `d1_regra_do_equipamento_C2.json` | Test D1: winners under the legacy (L) and whole-machine (E) rules and the loss of deciding with L, evaluated under E | Section 3.1, Figure 2 |
| `R2_E3_resultado_C2.txt`, `R2_E3_resultado_C2_proveniencia.json` | The external auditor's independent run of D1 and of the contrast rule Dp, and its provenance (SHA-256 of the auditor's script and inputs) | Sections 2.4, 3.1, Figure 2 |
| `r0_ensaio_motor_C2.json` | R0: margins against the engine, blocks B0-B3 | Section 3.2, Table 2 |
| `r0_alargamento_dominio_C2.json` | R0-D: the rest of D, blocks B4-B5 | Section 3.2, Table 2 |
| `robustez_migracao_metodo_mensal_A13aceite_C2.json` | Archived seasonal-to-monthly calculation. Source of the baseline margins per use and on the total, including the 74 finite margins of R0 | Supplementary S2 |
| `t4_method_step_verified_time_C2.json`, `entrada_t4_A13_s1_hora_verificada.json` | Revised method-step results for all 24 cells and published Table S1 values (verified solar time) | Section 3.3, Figure 3 |
| `regua_ocupacao_a11_C2.json` | Margins per use in the 24 cells and the empirical occupancy of the first source study | Sections 2.4, 3.3, Figure 3 |
| `ponte_envolvente_a11_C2.json` | The 392 envelope configurations of the first source study, against the margins and the engine | Section 3.3, Figure 3 |
| `eixo_arrefecimento_C2.json` | Cooling: dominance diagnostic and its mutation control | Section 3.4 |
| `pecaD_fracao_parcial_C2.json` | The fraction charged under partial use | Section 3.5 |
| `r3b_s1_cenario_limite_C2.json` | Limit scenario of the pre-registered economic test with an external evaluator | Section 4.1 |

`A11` and `A13` in file names and fields are internal labels of the two source studies; `C2` is the engine
configuration of the first of them in its accepted version (wall absorptance 0.40, no added attic resistance, its
occupancy factors). Earlier configurations (`C0`) appear in the scripts and provenance records for traceability only; their result files
are not included.

## Checking the method step in Section 3.3

The update of 7 December 2026 uses the seasonal and monthly values reported in Table S1 of the second source study, in verified solar time. The deposit includes those values for the 24 cells. Run with Python 3 and assertions enabled from the deposit root:

    python verify_method_step.py

The verifier recalculates the financial cost of each of the 320 triples per cell and checks the choices, costs and margin flags. Only RB3|Coimbra switches. Figure 3 and its plotted values use this update. The archived calculation and historical producers document the earlier runs and the baseline margins. The original Figure 3 producer references the archived calculation for its method-step markers.

## Figures

`figuras/a15_fig{1,2,3}_*_en.svg` are Figures 1-3 as submitted. The `.txt` beside each lists the values drawn; the
archived drawing scripts (`producao_requer_motor_privado/figura*.py`) document the rendering of the figures.

## What needs the private engine, and why

The scripts in `producao_requer_motor_privado/` import the building-energy and financial engine (`e4`) and a private
helper that applies the engine configuration (`motor_a11`); neither is published. The scripts contain no copy of the
engine; they are included so that every step from the engine to the result files is documented. The result files are
the published record of those runs. `correr_auditor_E3.py` checks the auditor's own script for test D1 by its SHA-256 (recorded in
`R2_E3_resultado_C2_proveniencia.json`) and runs it in a temporary copy in which only the input root is changed.

## What is not here

What can be checked here are the reported system choices and margins, from the stored results, and the public case,
from its inputs. Repeating the full workflow also needs private inputs, the engine and the separate D1 implementation.

- The engine and its calibration inputs.
- The external auditor's original script for test D1 (identified by its SHA-256, as above).
- The aggregated survey tables behind Table 4 of the manuscript.
- The ICESD 2020 microdata (statistically confidential). The manuscript uses only weighted aggregates (its Table 4).
- Pre-registration records: they are listed, with dates, commits and SHA-256, in the Supplementary Material (S4), and will
  be published here after acceptance, with the list of records of the literature search (S5).

## Line endings and checksums

Text files (`.py`, `.md`, `.csv`, `.json`, `.txt`, `.svg` and `LICENSE`) are published with LF line endings.
`SHA256SUMS.txt` lists the SHA-256 of each file as published: for text files, of the LF form. On Linux or macOS: `sha256sum -c SHA256SUMS.txt`.
The repository's `.gitattributes` keeps LF on checkout on every platform; `SHA256SUMS.txt` excludes itself and
`.gitattributes`. The anonymous copy for review masks identifying terms, which changes a few files (among them
`resultados/R2_E3_resultado_C2_proveniencia.json`): their checksums differ in that copy, while the standalone case and
its verifier are unchanged.

## Licence

Data and figures: CC BY 4.0. Scripts: MIT.
