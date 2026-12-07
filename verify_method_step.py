"""Reproduce the published-S1 method step for all 24 cells, without the engine.

Run from the deposit root: python verify_method_step.py
"""
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys

INPUT = "entrada_t4_A13_s1_hora_verificada.json"
OUTPUT = "t4_method_step_verified_time_C2.json"
GRID = "grelha_expedito_C2.json"
HISTORICAL = "robustez_migracao_metodo_mensal_A13aceite_C2.json"
SLOPES = "coeficientes_expedito_declives.csv"
FIXED = "coeficientes_expedito_f0.csv"
USES = ("aqs", "aquecimento", "arrefecimento")


def lf_hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(row for row in stream if not row.startswith("#")))


def recompute(folder):
    source, grid, history = (read(folder / name) for name in (INPUT, GRID, HISTORICAL))
    grid, history = {k: v for k, v in grid.items() if k != "meta"}, history["celulas"]
    ratios = {f"{row['rb']}|{row['cidade']}": row for row in source["celulas"]}
    assert len(source["celulas"]) == len(grid) == 24 and set(grid) == set(history) == set(ratios)
    slopes = {
        (r["categoria"], int(r["posicao"]), r["grupo"]): Decimal(r["b_fin30_eur_por_kwh_util"])
        for r in csv_rows(folder / SLOPES)
    }
    fixed = {}
    for row in csv_rows(folder / FIXED):
        choices = tuple(int(row[u]) for u in USES)
        by_building = fixed.setdefault(row["rb"], {})
        assert choices not in by_building
        by_building[choices] = Decimal(row["f0_fin30_eur_m2"])

    cells = {}
    for key, cell in grid.items():
        building = cell["rb"]
        group = "rb4_rb8" if building in {"RB4", "RB8"} else "geral"
        area = cell["area_util"]
        row = ratios[key]
        heat = Decimal(row["nh_52016"]) / Decimal(row["nic_13790"])
        cool = Decimal(row["nc_52016"]) / Decimal(row["nvc_13790"])
        baseline = tuple(cell[f"e_{use}"] for use in USES)
        migrated = (baseline[0], baseline[1] * heat, baseline[2] * cool)

        def evaluate(needs):
            values = {}
            for choices, intercept in fixed[building].items():
                bs = (slopes.get((u, i, group), slopes[u, i, "geral"]) for u, i in zip(USES, choices))
                name = "-".join(map(str, choices))
                values[name] = intercept + sum(b * e for b, e in zip(bs, needs)) / area
            assert len(values) == 320
            return min(values, key=lambda p: (values[p], p)), values

        winner_base, _ = evaluate(baseline)
        assert winner_base == cell["vencedor"] == history[key]["vencedor_sazonal"]
        winner, values = evaluate(migrated)
        delta = sum(migrated) - cell["e_total"]
        margins = history[key]["margens_por_uso"]

        def crosses(ratio, use):
            shift = ratio - 1
            lo, hi = margins[use]["neg"], margins[use]["pos"]
            return (lo is not None and shift < lo) or (hi is not None and shift > hi)

        cells[key] = dict(
            r_h=str(heat), r_c=str(cool),
            vencedor_sazonal=winner_base, vencedor_mensal=winner,
            delta_kwh=str(delta), perda_eur_m2=str(values[winner_base] - values[winner]),
            fin30_vencedor_mensal_eur_m2=str(values[winner]),
            fin30_escolha_sazonal_eur_m2=str(values[winner_base]),
            sinal_por_uso=crosses(heat, USES[1]) or crosses(cool, USES[2]),
            sinal_total=abs(delta) > history[key]["margem_robustez_sazonal_kwh"],
        )
    switches = [k for k, v in cells.items() if v["vencedor_sazonal"] != v["vencedor_mensal"]]
    per_use = [k for k, v in cells.items() if v["sinal_por_uso"]]
    total = [k for k, v in cells.items() if v["sinal_total"]]
    assert switches == per_use == ["RB3|Coimbra"]
    assert set(total) == {"RB4|Bragança", "RB8|Bragança"}
    return {
        "meta": {
            "configuration": "C2",
            "method": "Monthly/seasonal ratios from published Table S1 (verified solar time)",
            "cells": 24, "triples_per_cell": 320, "decimal_precision": 28,
            "sources_sha256_lf": {
                name: lf_hash(folder / name) for name in (INPUT, GRID, HISTORICAL, SLOPES, FIXED)
            },
            "switches": switches, "flagged_by_per_use_margin": per_use,
            "flagged_by_total_need_margin": total,
        },
        "celulas": cells,
    }


def main():
    folder = Path(__file__).resolve().parent / "resultados"
    expected = read(folder / OUTPUT)
    if recompute(folder) != expected:
        sys.exit("Mismatch against the deposited result.")
    print("Verified 24 cells x 320 triples. Only RB3|Coimbra switches.")


if __name__ == "__main__":
    main()
