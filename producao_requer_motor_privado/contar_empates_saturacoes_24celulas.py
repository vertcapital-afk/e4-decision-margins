"""
studies/a15_expedito/contar_empates_saturacoes_24celulas.py — DECISOES_Artigo15 §34 (c).

Medir antes de afirmar. O parecer 39 do Sol mostrou que o nucleo `margens_por_uso`
(i) recusa saturacoes internas com `ValueError` e (ii) num empate no ponto inicial pode
omitir a perda imediata (devolve `None`). Antes de os Metodos dizerem que nenhuma das
24 celulas tem empate inicial nem saturacao interna, conta-se nas 24. Leitura, sem
sweep: so' os coeficientes e a grelha ja' fixados, mais o codigo-fonte do motor.

O QUE SE CONTA, no eixo FIN30 e no dominio D = (-1, +3] de d (§34 (a)):

  (A) EMPATES INICIAIS. Em cada celula, os 320 triplos valem
        V_x = F0_x * A + sum_u b_u,x * E_u
      (a mesma formula do nucleo), em aritmetica EXACTA: `Fraction` sobre os proprios
      `float` que a cadeia le (nada se reinterpreta). Empate inicial = um rival com
      V_j == V_w. Conta-se tambem, por uso, os rivais com |d_j| <= TOL do nucleo, que e'
      a condicao em que o nucleo salta o cruzamento em silencio; e regista-se a folga
      minima V_j - V_w e o |d| minimo, para a cobertura ficar ao lado do zero.

  (B) SATURACOES INTERNAS. Uma saturacao e' um ramo min/max que muda de lado quando
      E_u = E_u^0 (1 + d) percorre D. O inventario de chamadas min/max nas tres pecas do
      motor que formam o custo energetico (medidas.usos_renovados, energia.UsoFinal,
      finance) le-se por AST; o esperado e' UMA: `min(stpv.prod_termica, n['aqs'])`
      (Fase 0 §3.3), com o joelho em E_aqs = q. O catalogo das margens fixa STPV = 0
      (cabecalho do F0), logo q = STPV[0].prod_termica; o joelho e' interno sse
      q / E_aqs^0 - 1 cai em D. Se o inventario mudar, a leitura perde a premissa e o
      script aborta.

CONTROLOS NEGATIVOS (correm sempre; um controlo que nao dispara invalida a contagem):
  CN1  um rival levado ao empate exacto com o vencedor tem de ser contado;
  CN2  o mesmo catalogo com STPV = 1 (solar termico) e STPV = 3 (PV-T) tem de dar
       joelho interno nas 24 celulas;
  CN3  uma fonte sintetica com `max(0.0, x - q)` tem de entrar no inventario.

Entradas fixadas por SHA-256 (fins de linha normalizados), as mesmas tres do T4
`--a13-aceite` que o caso publico do parecer 39 usa. Aborta se alguma mudar.
⛔ MOTOR (02/12/2026, DECISOES_Artigo15 §35.13; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 3). `--motor C0|C2`
   obrigatorio. A contagem le a grelha (necessidades) e os coeficientes, que sao os mesmos nas duas configuracoes; em
   C2 le `grelha_expedito_C2.json`. Primeiro reproduz em C0 o JSON versionado (aborta se nao bater); so' depois conta
   em C2 e grava `contagem_empates_saturacoes_24celulas_C2.json` com a etiqueta do motor. Em C0: so' confere.

Escreve so' `resultados/contagem_empates_saturacoes_24celulas[_C2].json`.

Uso:  py studies\\a15_expedito\\contar_empates_saturacoes_24celulas.py --motor C2
"""
from __future__ import annotations

import ast
import inspect
import json
import os
import sys
from fractions import Fraction
from itertools import product

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from expedito import TOL as TOL_NUCLEO  # noqa: E402
from grelha_expedito import (  # noqa: E402
    EIXOS, _b, _carregar_declives, _carregar_f0, _grupo_de,
)
from robustez_migracao_metodo import (  # noqa: E402
    CAMINHO_DECLIVES, CAMINHO_F0, CAMINHO_GRELHA, RESULTADOS, SHA_DECLIVES, SHA_F0,
    SHA_GRELHA, entradas_que_mudaram,
)

import entradas_a15 as ea  # noqa: E402
from e4 import energia, finance, medidas  # noqa: E402
motor_a11 = ea.motor_a11
from e4.medidas import AQS, AQUECIMENTO, ARREFECIMENTO, STPV  # noqa: E402

FIXADAS_P34 = ((CAMINHO_GRELHA, SHA_GRELHA), (CAMINHO_DECLIVES, SHA_DECLIVES),
               (CAMINHO_F0, SHA_F0))
CAMINHO_SAIDA = os.path.join(RESULTADOS, "contagem_empates_saturacoes_24celulas.json")
USOS = ("aqs", "aquecimento", "arrefecimento")
D_INF, D_SUP = Fraction(-1), Fraction(3)        # D = (-1, +3], §34 (a)
STPV_DO_CATALOGO = 0
INVENTARIO_ESPERADO = {
    "medidas.usos_renovados": ["min(stpv.prod_termica, n['aqs'])"],
    "energia.UsoFinal": [],
    "finance": [],
}


def _em_d(d: Fraction) -> bool:
    return D_INF < d <= D_SUP


def _chamadas_min_max(fonte: str) -> list:
    """Texto de cada chamada a `min`/`max` na fonte, pela ordem do AST."""
    saida = []
    for no in ast.walk(ast.parse(fonte)):
        if (isinstance(no, ast.Call) and isinstance(no.func, ast.Name)
                and no.func.id in ("min", "max")):
            saida.append((no.lineno, no.col_offset, ast.unparse(no)))
    return [t for _, _, t in sorted(saida)]


def inventario_ramos() -> dict:
    import textwrap
    return {
        "medidas.usos_renovados": _chamadas_min_max(
            textwrap.dedent(inspect.getsource(medidas.usos_renovados))),
        "energia.UsoFinal": _chamadas_min_max(
            textwrap.dedent(inspect.getsource(energia.UsoFinal))),
        "finance": _chamadas_min_max(inspect.getsource(finance)),
    }


def custos_exactos(cel: dict, declives: dict, f0_tab: dict,
                   f0_sobreposto: dict | None = None) -> dict:
    """{nome: (V_x exacto, (b_aqs, b_aq, b_ar) exactos)} para os 320 triplos."""
    rb, grupo = cel["rb"], _grupo_de(cel["rb"])
    area = Fraction(cel["area_util"])
    e = tuple(Fraction(cel[k]) for k in ("e_aqs", "e_aquecimento", "e_arrefecimento"))
    sob = f0_sobreposto or {}
    saida = {}
    for i_aqs, i_aq, i_ar in product(range(len(AQS)), range(len(AQUECIMENTO)),
                                     range(len(ARREFECIMENTO))):
        nome = f"{i_aqs}-{i_aq}-{i_ar}"
        f0 = sob.get(nome, Fraction(f0_tab[(rb, i_aqs, i_aq, i_ar)]))
        b = (Fraction(_b(declives, "aqs", i_aqs, grupo)),
             Fraction(_b(declives, "aquecimento", i_aq, grupo)),
             Fraction(_b(declives, "arrefecimento", i_ar, grupo)))
        saida[nome] = (f0 * area + sum(bu * eu for bu, eu in zip(b, e)), b)
    return saida


def contar_empates(cel: dict, custos: dict, vencedor_esperado: str | None) -> dict:
    area = Fraction(cel["area_util"])
    e = tuple(Fraction(cel[k]) for k in ("e_aqs", "e_aquecimento", "e_arrefecimento"))
    w = min(custos, key=lambda n: (custos[n][0], n))
    if vencedor_esperado is not None and w != vencedor_esperado:
        raise AssertionError(f"{cel['rb']}|{cel['cidade']}: vencedor exacto {w} != "
                             f"vencedor da grelha {vencedor_esperado}")
    vw, bw = custos[w]
    folgas = {n: v - vw for n, (v, _) in custos.items() if n != w}
    segundo = min(folgas, key=lambda n: (folgas[n], n))
    empates = sorted(n for n, f in folgas.items() if f == 0)
    identicos = sorted(n for n in empates if custos[n][1] == bw)
    por_uso = {}
    for u, nome_u in enumerate(USOS):
        melhor, rival, omissoes, em_d = None, None, [], 0
        for n, f in folgas.items():
            ds = (custos[n][1][u] - bw[u]) * e[u]
            if ds == 0:
                continue
            d = -f / ds                      # = (V_w - V_j) / ds, como no nucleo
            if abs(d) <= TOL_NUCLEO:
                omissoes.append(n)
            if 1 + d <= 0:
                continue
            em_d += _em_d(d)
            if melhor is None or (abs(d), n) < (abs(melhor), rival):
                melhor, rival = d, n
        por_uso[nome_u] = {
            "d_min_abs": float(melhor) if melhor is not None else None,
            "rival_d_min_abs": rival,
            "cruzamentos_em_D": em_d,
            "omissoes_do_nucleo": sorted(omissoes),
        }
    return {
        "vencedor": w, "segundo": segundo,
        "folga_min_eur_m2": float(folgas[segundo] / area),
        "folga_min_relativa": float(folgas[segundo] / vw),
        "empates_iniciais": empates, "identicos_ao_vencedor": identicos,
        "por_uso": por_uso,
    }


def contar_saturacoes(cel: dict, q_aqs: float, n_triplos: int) -> dict:
    """Curvas com joelho interno em D, por uso. So' o AQS tem ramo (inventario)."""
    q = Fraction(q_aqs)
    e_aqs = Fraction(cel["e_aqs"])
    joelho = (q / e_aqs - 1) if q > 0 else Fraction(-1)   # q = 0 -> E_aqs = 0 <-> d = -1
    interno = _em_d(joelho)
    return {"aqs": n_triplos if interno else 0, "aquecimento": 0, "arrefecimento": 0,
            "d_joelho_aqs": float(joelho)}


def _executar(motor: str, gravar: bool) -> tuple[int, dict | None]:
    """A contagem no motor ACTIVO (o chamador abre `motor_a11.motor(motor)`). Devolve (codigo, saida)."""
    fixadas = (ea.grelha(motor), (CAMINHO_DECLIVES, SHA_DECLIVES), (CAMINHO_F0, SHA_F0))
    mudaram = entradas_que_mudaram(fixadas)
    if mudaram:
        for c, s, atual in mudaram:
            print(f"ABORTA: {c} mudou (fixado {s[:12]}, agora {atual[:12]})")
        return 1, None
    with open(CAMINHO_F0, encoding="utf-8") as f:
        cabecalho = f.readline()
    if "stpv=0" not in cabecalho:
        print(f"ABORTA: o cabecalho do F0 nao declara stpv=0: {cabecalho.strip()}")
        return 1, None
    inventario = inventario_ramos()
    if inventario != INVENTARIO_ESPERADO:
        print(f"ABORTA: o inventario de ramos min/max do motor mudou: {inventario}")
        return 1, None

    grelha = json.load(open(fixadas[0][0], encoding="utf-8"))
    motor_a11.exigir(grelha, motor, os.path.basename(fixadas[0][0]))
    declives = _carregar_declives(EIXOS["fin30"]["campo_declive"])
    f0_tab = _carregar_f0(EIXOS["fin30"]["campo_f0"])
    n_triplos = len(AQS) * len(AQUECIMENTO) * len(ARREFECIMENTO)
    por_rb = {}
    for (rb, *_resto) in f0_tab:
        por_rb[rb] = por_rb.get(rb, 0) + 1
    q0 = STPV[STPV_DO_CATALOGO].prod_termica

    celulas, custos_por_celula = {}, {}
    for chave, cel in grelha.items():
        custos = custos_exactos(cel, declives, f0_tab)
        custos_por_celula[chave] = custos
        r = contar_empates(cel, custos, cel["vencedor"])
        r["saturacoes_internas"] = contar_saturacoes(cel, q0, n_triplos)
        r["triplos_no_catalogo"] = por_rb[cel["rb"]]
        celulas[chave] = r

    # ---- controlos negativos ------------------------------------------------
    alvo = min(celulas, key=lambda k: (celulas[k]["folga_min_eur_m2"], k))
    cel_a, r_a = grelha[alvo], celulas[alvo]
    v_w = custos_por_celula[alvo][r_a["vencedor"]][0]
    j = r_a["segundo"]
    v_j = custos_por_celula[alvo][j][0]
    f0_j = Fraction(f0_tab[(cel_a["rb"], *map(int, j.split("-")))])
    f0_empate = f0_j - (v_j - v_w) / Fraction(cel_a["area_util"])
    r_cn1 = contar_empates(cel_a, custos_exactos(cel_a, declives, f0_tab,
                                                  {j: f0_empate}), None)
    cn1 = len(r_cn1["empates_iniciais"]) == 1 and any(
        r_cn1["por_uso"][u]["omissoes_do_nucleo"] for u in USOS)
    cn2 = {}
    for idx in (1, 3):
        q = STPV[idx].prod_termica
        n = sum(1 for cel in grelha.values()
                if contar_saturacoes(cel, q, n_triplos)["aqs"] > 0)
        cn2[f"stpv_{idx}"] = {"q_kwh": q, "celulas_com_joelho_interno": n}
    cn2_ok = all(v["celulas_com_joelho_interno"] == len(grelha) for v in cn2.values())
    cn3 = _chamadas_min_max("def f(x, q):\n    return max(0.0, x - q)\n")
    cn3_ok = cn3 == ["max(0.0, x - q)"]

    totais = {
        "celulas": len(celulas),
        "curvas": len(celulas) * n_triplos,
        "catalogo_fixo_320_por_rb": all(v == n_triplos for v in por_rb.values()),
        "celulas_com_empate_inicial": sum(bool(r["empates_iniciais"]) for r in celulas.values()),
        "empates_iniciais": sum(len(r["empates_iniciais"]) for r in celulas.values()),
        "identicos_ao_vencedor": sum(len(r["identicos_ao_vencedor"]) for r in celulas.values()),
        "omissoes_do_nucleo": sum(len(r["por_uso"][u]["omissoes_do_nucleo"])
                                  for r in celulas.values() for u in USOS),
        "curvas_com_saturacao_interna": sum(r["saturacoes_internas"][u]
                                            for r in celulas.values() for u in USOS),
        "celula_folga_min": alvo,
        "folga_min_eur_m2": r_a["folga_min_eur_m2"],
        "folga_min_relativa": min(r["folga_min_relativa"] for r in celulas.values()),
        "d_min_abs_global": min((r["por_uso"][u]["d_min_abs"] for r in celulas.values()
                                 for u in USOS if r["por_uso"][u]["d_min_abs"] is not None),
                                key=abs),
    }
    saida = {
        "meta": {
            "decisao": "DECISOES_Artigo15 §34 (c)",
            "eixo": "fin30",
            "dominio_d": {"inf": -1, "inf_incluido": False, "sup": 3, "sup_incluido": True},
            "entradas": [{"caminho": c.replace(os.sep, "/"), "sha256_lf": s}
                         for c, s in fixadas],
            "configuracao": cabecalho.strip().lstrip("# "),
            "aritmetica": "Fraction exacta sobre os float que a cadeia le",
            "tol_nucleo": TOL_NUCLEO,
            "stpv_do_catalogo": STPV_DO_CATALOGO,
            "q_aqs_kwh": q0,
        },
        "inventario_ramos": inventario,
        "totais": totais,
        "controlos_negativos": {
            "cn1_empate_forcado": {"celula": alvo, "rival": j,
                                   "empates": r_cn1["empates_iniciais"], "disparou": cn1},
            "cn2_joelho_solar": dict(cn2, disparou=cn2_ok),
            "cn3_inventario_sintetico": {"apanhado": cn3, "disparou": cn3_ok},
        },
        "celulas": celulas,
    }
    if motor != "C0":
        saida["meta"] = {"motor": motor_a11.etiqueta(), **saida["meta"],
                         "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    caminho_saida = ea.saida(CAMINHO_SAIDA, motor)
    if gravar:
        os.makedirs(RESULTADOS, exist_ok=True)
        with open(caminho_saida, "w", encoding="utf-8", newline="\n") as f:
            json.dump(saida, f, ensure_ascii=False, indent=1)
            f.write("\n")

    print("A15 §34 (c) — empates iniciais e saturacoes internas nas 24 celulas (FIN30, d em (-1, +3])")
    for k, v in totais.items():
        print(f"  {k}: {v}")
    print(f"  CN1 empate forcado em {alvo} ({j}): {'disparou' if cn1 else 'NAO DISPAROU'}")
    print(f"  CN2 joelho solar (STPV 1 e 3): {cn2} -> {'disparou' if cn2_ok else 'NAO DISPAROU'}")
    print(f"  CN3 inventario sintetico: {cn3} -> {'disparou' if cn3_ok else 'NAO DISPAROU'}")
    if not (cn1 and cn2_ok and cn3_ok):
        print("FALHA: controlo negativo que nao dispara; a contagem nao vale.")
        return 1, saida
    zero = (totais["empates_iniciais"] == 0 and totais["omissoes_do_nucleo"] == 0
            and totais["curvas_com_saturacao_interna"] == 0)
    print("VEREDITO: " + ("zero empates iniciais e zero saturacoes internas nas 24 celulas"
                          if zero else "NAO ZERO — corrigir o nucleo antes de publicar numeros"))
    print(f"[saida] {caminho_saida if gravar else '(nada gravado)'}")
    return 0, saida


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)          # obrigatorio; aborta sem ele
    # 1) Regressao: em C0, a contagem tem de ser a versionada (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        codigo, s0 = _executar("C0", False)
    if codigo:
        return codigo
    versionado = json.load(open(CAMINHO_SAIDA, encoding="utf-8"))
    dif = ea.diferencas(s0, versionado, rel=1e-12)
    print(f"REGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif:
        print("ABORTA: a contagem versionada nao se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so' conferencia; nada gravado.")
        return 0
    # 2) Producao em C2.
    with motor_a11.motor(motor):
        codigo, _ = _executar(motor, True)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
