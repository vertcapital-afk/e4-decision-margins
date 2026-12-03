"""A15 — peça D (§3.5): a fracção cobrada sob uso parcial, recontada no motor actual.

Decisão: DECISOES_Artigo15 §35.11 (opção A, 02/12/2026): a §3.5 conta o diagnóstico como aconteceu e os números
de agosto recontam-se no motor actual. A perna das bases de graus-dia fica de fora (não remedida).

Para cada uma das 24 células, sob a regra L (a do motor), avalia os 320 triplos e regista:
  - o vencedor, o segundo triplo e a folga entre os dois (€/m²);
  - se o vencedor usa o Multi-Split só para arrefecer (paga a quota de 264 € de uma máquina de 2 400 €) e quanto
    custaria a quota em falta (a de aquecimento, 2 136 €), em €/m², com o ciclo de vida, a manutenção, a escala e o
    IVA da própria linha (a mesma sobreposição que define E no D1);
  - o mesmo para a caldeira combi usada só para AQS (paga 850 € de 3 400 €);
  - o vencedor com SÓ o Multi-Split cobrado inteiro (E_MS), com as três bombas de calor reversíveis cobradas
    inteiras (E_REV: Multi-Split, ar-água, alta temperatura) e com todas as máquinas inteiras (E); e, para cada
    vencedor, as máquinas que ele usa só em parte.
Confere antes de gravar: a grelha e o catálogo são os do pré-registo do D1 (hash e quotas); o vencedor sob L e o seu
FIN30 são os da grelha; o vencedor sob E, o seu FIN30 e o FIN30 sob E do vencedor L são os do D1. Reutiliza as
funções do D1 (importa, não copia). Não toca em `src/e4/`.

Configuração do motor (02/12/2026; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 9; DECISOES_Artigo15 §35.13):
`--motor C0|C2` é obrigatório. Em C2: primeiro a regressão em C0 contra `pecaD_fracao_parcial.json` (versionado),
depois o cálculo dentro de `motor_a11.motor("C2")`, com a grelha C2 e o D1 C2 (hash e etiqueta conferidos).
Escreve: em C0 nada (só conferência); em C2 `resultados/pecaD_fracao_parcial_C2.json`.

Uso:  py studies\\a15_expedito\\pecaD_fracao_parcial.py --motor C2 [--seco] > e415_pecaD_c2.tmp 2>&1
      (--seco: calcula e confere na configuração pedida, sem regressão e sem gravar)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from itertools import product

_AQUI = os.path.dirname(os.path.abspath(__file__))
_RAIZ = os.path.dirname(os.path.dirname(_AQUI))
for _p in (_AQUI, os.path.join(_RAIZ, "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import d1_regra_do_equipamento as d1  # noqa: E402
import entradas_a15 as ea  # noqa: E402  (configuração do motor; grelha e nomes por configuração)
motor_a11 = ea.motor_a11
from e4.extrapolacao import cidades  # noqa: E402
from e4.medidas import AQS, AQUECIMENTO, ARREFECIMENTO, Pacote  # noqa: E402

RES = os.path.join(_AQUI, "resultados")
CAMINHO_GRELHA = os.path.join(RES, "grelha_expedito.json")
CAMINHO_D1 = os.path.join(RES, "d1_regra_do_equipamento.json")
CAMINHO_SAIDA = os.path.join(RES, "pecaD_fracao_parcial.json")
CAMINHO_SAIDA_C2 = os.path.join(RES, "pecaD_fracao_parcial_C2.json")   # por extenso; conferido ao correr
TOL = 1e-9
MS, COMBI = "multi_split", "combi_biomassa"
REVERSIVEIS = ("multi_split", "bc_ar_agua", "bc_alta_temp")


def _sha_lf(p: str) -> str:
    return hashlib.sha256(open(p, "rb").read().replace(b"\r\n", b"\n")).hexdigest()


def _perto(a: float, b: float) -> bool:
    return abs(a - b) <= TOL * max(1.0, abs(a), abs(b))


def _quota_em_falta(s, p, maquina: str) -> float:
    """€ das quotas da máquina que o triplo usa em parte e não paga (0 se não a usa, ou se a usa inteira)."""
    usadas, linhas = d1._linhas_usadas(s, p), d1.MAQUINAS[maquina]
    if not usadas & set(linhas):
        return 0.0
    return sum(d1._custo_linha(s, c, pos) for (c, pos) in set(linhas) - usadas)


def _parciais(s, p) -> list[str]:
    """Máquinas partilhadas que o triplo usa só em parte (paga só algumas quotas)."""
    return sorted(m for m in d1.MAQUINAS if _quota_em_falta(s, p, m) > 0)


def _pacote(n: str) -> Pacote:
    i, j, l = (int(x) for x in n.split("-"))
    return Pacote(aqs=i, aquecimento=j, arrefecimento=l)


def _ordenar(v: dict) -> list:
    return sorted(v.items(), key=lambda kv: (kv[1], kv[0]))


def calcular(motor: str) -> dict:
    """As 24 células no motor ACTIVO (o chamador abre `motor_a11.motor(motor)`), com a grelha de `motor`."""
    if motor == "C0" and _sha_lf(CAMINHO_GRELHA) != d1.SHA_GRELHA_LF:
        raise SystemExit("GRELHA MUDOU desde o pré-registo do D1")
    maus = d1._verificar_quotas()
    if maus:
        raise SystemExit("CATALOGO não é o do pré-registo do D1:\n  " + "\n  ".join(maus))
    grelha = ea.ler_grelha(motor)                    # confere o hash e a etiqueta
    specs = {s.rb: s for s in d1._RB_LISTA}
    cids = cidades("DGEG2025")
    triplos = list(product(range(len(AQS)), range(len(AQUECIMENTO)), range(len(ARREFECIMENTO))))
    out = {}
    for chave, cel in grelha.items():
        s, c = specs[cel["rb"]], cids[cel["cidade"]]
        A = s.area_util
        L, EMS, EREV, E, falta_ms, falta_combi = {}, {}, {}, {}, {}, {}
        for i, j, l in triplos:
            p = Pacote(aqs=i, aquecimento=j, arrefecimento=l)
            n = f"{i}-{j}-{l}"
            L[n] = d1.avaliar_fin30(s, c, p)["fin30_m2"]
            falta_ms[n] = _quota_em_falta(s, p, MS) / A
            falta_combi[n] = _quota_em_falta(s, p, COMBI) / A
            EMS[n] = L[n] + falta_ms[n]
            EREV[n] = L[n] + sum(_quota_em_falta(s, p, m) for m in REVERSIVEIS) / A
            E[n] = L[n] + d1._sobreposicao_E(s, p)[0] / A
        oL, oEMS, oEREV, oE = _ordenar(L), _ordenar(EMS), _ordenar(EREV), _ordenar(E)
        wL = oL[0][0]
        out[chave] = {
            "vencedor_grelha": cel["vencedor"], "fin30_grelha": cel["top3"][0]["fin30_expedito_m2"],
            "vencedor_L": wL, "fin30_L": oL[0][1], "segundo_L": oL[1][0], "folga_L_eur_m2": oL[1][1] - oL[0][1],
            "ms_so_arrefecimento": falta_ms[wL] > 0, "quota_ms_em_falta_eur_m2": falta_ms[wL],
            "combi_so_aqs": falta_combi[wL] > 0, "quota_combi_em_falta_eur_m2": falta_combi[wL],
            "parciais_do_vencedor_L": _parciais(s, _pacote(wL)),
            "vencedor_E_MS": oEMS[0][0], "folga_E_MS_eur_m2": oEMS[1][1] - oEMS[0][1],
            "parciais_do_vencedor_E_MS": _parciais(s, _pacote(oEMS[0][0])),
            "vencedor_E_REV": oEREV[0][0], "folga_E_REV_eur_m2": oEREV[1][1] - oEREV[0][1],
            "parciais_do_vencedor_E_REV": _parciais(s, _pacote(oEREV[0][0])),
            "vencedor_E": oE[0][0], "fin30_E_do_vencedor_E": oE[0][1], "fin30_E_do_vencedor_L": E[wL],
        }
    return out


def verificar(cel: dict, d1_celulas: dict) -> dict:
    """Ligação à grelha e ao D1; contagens do que a §3.5 vai citar. Pára à primeira regra quebrada."""
    for k, x in cel.items():
        if x["vencedor_L"] != x["vencedor_grelha"] or not _perto(x["fin30_L"], x["fin30_grelha"]):
            raise SystemExit(f"L != GRELHA em {k}: {x['vencedor_L']} {x['fin30_L']:.9f} contra "
                             f"{x['vencedor_grelha']} {x['fin30_grelha']:.9f}")
    for k, x in cel.items():
        y = d1_celulas[k]
        if (x["vencedor_E"] != y["vencedor_E"] or not _perto(x["fin30_E_do_vencedor_E"], y["fin30_E_do_vencedor_E"])
                or not _perto(x["fin30_E_do_vencedor_L"], y["fin30_E_do_vencedor_L"])):
            raise SystemExit(f"E != D1 em {k}")
    # a regra que a §3.5 descreve: o vencedor L usa o Multi-Split só para arrefecer exactamente quando é 3-6-1
    for k, x in cel.items():
        if x["ms_so_arrefecimento"] != (x["vencedor_L"] == "3-6-1"):
            raise SystemExit(f"CLASSE do Multi-Split != 3-6-1 em {k}")
    cinco = [k for k, x in cel.items() if x["ms_so_arrefecimento"]]
    return {
        "celulas_ms_so_arrefecimento": cinco,
        "folga_L_nas_cinco": [min(cel[k]["folga_L_eur_m2"] for k in cinco),
                              max(cel[k]["folga_L_eur_m2"] for k in cinco)],
        "quota_ms_em_falta_nas_cinco": [min(cel[k]["quota_ms_em_falta_eur_m2"] for k in cinco),
                                        max(cel[k]["quota_ms_em_falta_eur_m2"] for k in cinco)],
        "quota_ms_excede_folga_nas_cinco": sum(cel[k]["quota_ms_em_falta_eur_m2"] > cel[k]["folga_L_eur_m2"]
                                               for k in cinco),
        "vencedor_E_MS_nas_cinco": {k: cel[k]["vencedor_E_MS"] for k in cinco},
        "parciais_do_vencedor_E_MS_nas_cinco": {k: cel[k]["parciais_do_vencedor_E_MS"] for k in cinco},
        "vencedor_E_MS_igual_L_nas_outras": sum(x["vencedor_E_MS"] == x["vencedor_L"]
                                                for k, x in cel.items() if k not in cinco),
        "vencedor_E_REV_nas_cinco": {k: cel[k]["vencedor_E_REV"] for k in cinco},
        "folga_E_REV_nas_cinco": [min(cel[k]["folga_E_REV_eur_m2"] for k in cinco),
                                  max(cel[k]["folga_E_REV_eur_m2"] for k in cinco)],
        "parciais_do_vencedor_E_REV": sorted({m for x in cel.values() for m in x["parciais_do_vencedor_E_REV"]}),
        "vencedor_E_REV": sorted({x["vencedor_E_REV"] for x in cel.values()}),
        "parciais_do_vencedor_L": sorted({m for x in cel.values() for m in x["parciais_do_vencedor_L"]}),
        "combi_so_aqs": sum(x["combi_so_aqs"] for x in cel.values()),
        "quota_combi_em_falta": [min(x["quota_combi_em_falta_eur_m2"] for x in cel.values()),
                                 max(x["quota_combi_em_falta_eur_m2"] for x in cel.values())],
        "vencedor_E": sorted({x["vencedor_E"] for x in cel.values()}),
    }


def _executar(motor: str, seco: bool, gravar: bool) -> tuple[int, dict]:
    """A peça D no motor ACTIVO. Devolve (codigo, dados); grava se `gravar`."""
    cel = calcular(motor)
    caminho_d1 = ea.saida(CAMINHO_D1, motor)
    d1_dados = json.load(open(caminho_d1, encoding="utf-8"))
    motor_a11.exigir(d1_dados, motor, os.path.basename(caminho_d1))
    resumo = verificar(cel, d1_dados["celulas"])
    print(json.dumps(resumo, ensure_ascii=False, indent=1))
    caminho_grelha = ea.grelha(motor)[0]
    meta = {"gerado_por": "studies/a15_expedito/pecaD_fracao_parcial.py", "decisao": "DECISOES_Artigo15 §35.11",
            "entradas": {os.path.basename(caminho_grelha): _sha_lf(caminho_grelha),
                         os.path.basename(caminho_d1): _sha_lf(caminho_d1)},
            "quotas": d1._quotas_do_catalogo()}
    if motor != "C0":
        meta = {"motor": motor_a11.etiqueta(), **meta,
                "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    dados = {"meta": meta, "resumo": resumo, "celulas": cel}
    if seco:
        print("SECO: nada gravado")
    elif gravar:
        caminho = ea.saida(CAMINHO_SAIDA, motor)
        assert motor != "C2" or os.path.abspath(caminho) == os.path.abspath(CAMINHO_SAIDA_C2), caminho
        with open(caminho, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"VALIDO: gravado {os.path.relpath(caminho, _RAIZ)}")
    return 0, dados


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)          # obrigatório (DECISOES §35.13); aborta sem ele
    if "--seco" in motor_a11.argv_sem_motor(argv):
        with motor_a11.motor(motor):
            return _executar(motor, True, False)[0]
    # 1) Regressão: em C0, a peça D tem de ser a versionada (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        _, d0 = _executar("C0", False, False)
    versionado = json.load(open(CAMINHO_SAIDA, encoding="utf-8"))
    dif = ea.diferencas(d0, versionado, rel=1e-12)
    print(f"\nREGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif:
        print("ABORTA: a peça D versionada não se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: só conferência; nada gravado.")
        return 0
    # 2) Produção em C2.
    with motor_a11.motor(motor):
        codigo, _ = _executar(motor, False, True)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
