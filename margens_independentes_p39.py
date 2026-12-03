"""Reproduce the A15 public case using only the Python standard library.

Pass --source-case to build a standalone JSON from the pinned input files.
Pass --check to reproduce a JSON's result without access to the repository.
"""
import argparse
import csv
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'clone/studies/a15_expedito/resultados'
USES = ('aqs', 'aquecimento', 'arrefecimento')
LOW, HIGH = Fraction(-1), Fraction(3)


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(line for line in stream if not line.startswith('#')))


def source_case(key):
    paths = [SOURCE / n for n in ('grelha_expedito.json', 'coeficientes_expedito_declives.csv',
                                  'coeficientes_expedito_f0.csv')]
    cell = json.loads(paths[0].read_text(encoding='utf-8-sig'), parse_float=str)[key]
    slopes = {}
    for row in csv_rows(paths[1]):
        if row['grupo'] == 'geral':
            slopes[row['categoria'], row['posicao']] = row['b_fin30_eur_por_kwh_util']
    if cell['grupo'] != 'geral':
        raise ValueError('This public case requires the geral slope group')
    alternatives = {}
    for row in csv_rows(paths[2]):
        if row['rb'] == cell['rb']:
            positions = [row[u] for u in USES]
            alternatives['-'.join(positions)] = {
                'f0': row['f0_fin30_eur_m2'],
                'slopes': [slopes[u, p] for u, p in zip(USES, positions)],
            }
    return {
        'case': key,
        'commit': '59ec989f88ba03690b8eaca0814fcb9092a934e5',
        'coefficient_family_commit': '01b4431',
        'provenance': 'Source values extracted by the independent audit',
        'source_sha256_lf': {p.name: sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest() for p in paths},
        'cost_formula': 'FIN30 [EUR/m2] = f0 + sum(slopes[u] * demand[u]) / floor_area',
        'configuration': 'BAU envelope (0), STPV=0, lighting=0, geral slopes; fixed feasible catalogue from F0 CSV',
        'decimal_convention': 'Parse coefficient and demand strings exactly. Margins are displayed to 12 decimal places.',
        'floor_area_m2': cell['area_util'],
        'uses_in_order': USES,
        'useful_demand_kwh_per_year': [cell['e_' + u] for u in USES],
        'domain_d': {'lower': -1, 'lower_included': False, 'upper': 3, 'upper_included': True},
        'tie_break': 'Lowest numerical triple in AQS-heating-cooling order',
        'alternatives': alternatives,
    }


def shown(q, places=12):
    return f'{float(q):.{places}f}'


def calculate(case):
    area = Fraction(case['floor_area_m2'])
    demands = [Fraction(x) for x in case['useful_demand_kwh_per_year']]
    costs = {}
    for label, inputs in case['alternatives'].items():
        contributions = [Fraction(b)*e/area for b,e in zip(inputs['slopes'], demands, strict=True)]
        costs[label] = Fraction(inputs['f0']) + sum(contributions), contributions
    def select(index, d):
        return min(costs, key=lambda a: (costs[a][0] + costs[a][1][index]*d,
                                        tuple(map(int, a.split('-')))))
    winner = select(0, 0)
    assert sum(costs[winner][0] == c for c,_ in costs.values()) == 1
    baseline, winner_slopes = costs[winner]
    per_use = {}
    for i, use in enumerate(USES):
        roots = {LOW, Fraction(0), HIGH}
        for c, slopes in costs.values():
            delta = winner_slopes[i] - slopes[i]
            if delta:
                root = (c - baseline)/delta
                if LOW < root <= HIGH:
                    roots.add(root)
        bounds = {}
        for direction, side, cap in [(-1, 'neg', LOW), (1, 'pos', HIGH)]:
            cuts = [Fraction(0)] + sorted((v for v in roots if v*direction > 0),
                                          key=lambda v: direction*v)
            found = None
            for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
                middle = (a + b)/2
                if select(i, middle) != winner:
                    found = a, k, True
                    break
                if b != LOW and select(i, b) != winner:
                    found = b, k+1, False
                    break
            if found is None:
                bounds[side] = {'margin': None, 'bound': shown(cap), 'included': cap == HIGH}
                continue
            edge, k, open_switch = found
            step_in = min(Fraction(1,10000), abs(edge-cuts[k-1])/2) if k else Fraction(0)
            inside = edge-direction*step_in
            assert select(i, inside) == winner
            step_out = min(Fraction(1,10000), abs(cuts[k+1]-edge)/2) if k+1<len(cuts) else Fraction(0)
            outside = edge+direction*step_out
            assert step_out or edge == HIGH
            assert select(i, outside) != winner, (use, side, open_switch)
            bounds[side] = {'margin': shown(edge), 'bound': shown(edge),
                            'included': select(i,edge) == winner,
                            'probe_inside_d': shown(inside), 'inside_winner': winner,
                            'probe_outside_d': shown(outside), 'outside_winner': select(i,outside)}
        per_use[use] = bounds
    return {'winner': winner, 'fin30_eur_m2': shown(baseline), 'by_use': per_use}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--source-case')
    modes.add_argument('--check', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.check:
        case = json.loads(args.check.read_text(encoding='utf-8'))
        assert calculate(case) == case['expected']
        print('Reproduced:', case['case'])
        return
    case = source_case(args.source_case)
    case['expected'] = calculate(case)
    if args.out:
        args.out.write_text(json.dumps(case, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(case['expected'], ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
