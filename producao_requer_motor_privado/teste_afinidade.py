"""
studies/a15_expedito/teste_afinidade.py — FASE 0, PASSO 3.

Responde a' PERGUNTA BLOQUEANTE da proposta do procedimento expedito (§4.3):

    O custo global FIN30 e' AFIM na necessidade de energia util de cada uso?
    E o CAPEX e' independente da carga?

Se sim, cada conjunto de sistemas e' descrito por (F0, b_AQS, b_aquec, b_arref) e a
selecao reduz-se a uma envolvente inferior de segmentos de reta — exata e instantanea.
Se nao, a proposta muda de forma.

METODO. Nao ha' API para injetar necessidades uteis arbitrarias, mas ha' um
equivalente exato: em `energia.UsoFinal`, `util_real = util_kwh * padrao_utilizacao`.
Variar `padrao_utilizacao` de UM uso (via lambda_occ diferenciado) e' identico a variar
a necessidade util desse uso. Logo:

  T1 — segunda diferenca do custo global em lambda_uso, uso a uso, tem de ser 0.
  T2 — o declive numerico tem de bater com o declive ANALITICO
       b_u = preco[fonte_u] / eta_u * VP(period, r, g_fonte)     [EUR por kWh util]
  T3 — CONTROLO NEGATIVO: com um b_u analitico perturbado, T2 tem de FALHAR.
  T4 — o CAPEX (parcela nao-energetica) e' invariante a lambda: F0 constante.
  T5 — a UNICA nao-linearidade conhecida (`min(prod_termica, n_aqs)` do solar termico)
       e' localizada e identificada.

Nao altera estado. Em C0 nao escreve nada.

Configuracao do motor (03/12/2026; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 11; DECISOES_Artigo15 §35.13):
`--motor C0|C2` e obrigatorio. O lambda continua a ser passado explicitamente (lambda_occ); a configuracao muda as
necessidades uteis. Em C0 nao ha artefacto versionado: a REGRESSAO e o que o RELATORIO_Fase0 §3 e o manuscrito
(§2.1) afirmam - 72 casos, T1-T4 PASS - mais as necessidades nominais BAU iguais as da grelha C0 (1e-12). Os maximos
de ruido (2.a diferenca, declive, F0) imprimem-se e guardam-se no meta do C2, nao se fixam. Em C2: as necessidades
nominais tem de ser as da grelha C2 (senao ABORTA, nada gravado); grava `resultados/teste_afinidade_C2.json` com a
etiqueta, tambem se T1-T4 falharem (e um resultado; codigo de saida 1).

Uso:  py studies\\a15_expedito\\teste_afinidade.py --motor C2 > e416_afinidade_c2.tmp 2>&1
"""
from __future__ import annotations

import itertools
import json
import os
import sys

_AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (_AQUI, os.path.join(os.path.dirname(os.path.dirname(_AQUI)), "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import entradas_a15 as ea  # noqa: E402  (configuracao do motor; grelha e nomes por configuracao)
motor_a11 = ea.motor_a11

from e4.finance import (
    ESCALADA_ENERGIA, ESCALADA_ENERGIA_VETOR, PERIODO_ANOS, PRECO_ENERGIA,
    TAXA_DESCONTO, _fator_vp_energia, avaliar_fin30, custo_global,
)
from e4.matriz_nacional import RB_SPECS as _RB_LISTA

RB_SPECS = {s.rb: s for s in _RB_LISTA}
from e4.extrapolacao import cidades as _cidades

# ⛔ DUPLO-EIXO: o Artigo 11 vive na base DGEG2025. `CIDADES` (default de
# extrapolacao) e' a base REG-2013 do DA.8.1 — usa-la aqui produz desvios ate'
# 32% no EP e passa despercebido. Guarda explicita, nunca o default.
CIDADES = _cidades("DGEG2025")
from e4.medidas import AQS, AQUECIMENTO, ARREFECIMENTO, STPV, Pacote, usos_renovados

TOL_2A_DIF = 1e-9          # segunda diferenca relativa
TOL_DECLIVE = 1e-9         # concordancia declive numerico vs analitico

USOS_EIXO = ("AQS", "Aquecimento", "Arrefecimento")

# Pacotes de ensaio: variados em sistemas, envolvente e STPV. Indices = POSICAO.
PACOTES_ENSAIO = [
    Pacote(),                                                    # BAU puro
    Pacote(cobertura=2, paredes=3, janelas=1, aqs=6, aquecimento=1, arrefecimento=1),
    Pacote(cobertura=4, paredes=6, janelas=3, aqs=2, aquecimento=2, arrefecimento=2, iluminacao=1),
    Pacote(cobertura=1, paredes=1, janelas=5, aqs=3, aquecimento=3, arrefecimento=3, stpv=2),
    Pacote(cobertura=6, paredes=7, janelas=6, aqs=5, aquecimento=5, arrefecimento=4, stpv=2, iluminacao=1),
    Pacote(aqs=4, aquecimento=6, arrefecimento=0, stpv=0),
]

CELULAS = [("RB1", "Coimbra"), ("RB4", "Bragança"), ("RB6", "Coimbra"), ("RB8", "Évora")]
CASOS_C0 = 72              # RELATORIO_Fase0 §3 e manuscrito §2.1 (4 celulas x 6 pacotes x 3 usos)
SAIDA_C2 = os.path.join(_AQUI, "resultados", "teste_afinidade_C2.json")   # por extenso; conferido ao correr


def _lam(uso_variavel: str, valor: float) -> dict:
    """lambda diferenciado: 1,0 em todos os usos excepto `uso_variavel`."""
    d = {u: 1.0 for u in ("AQS", "Aquecimento", "Arrefecimento", "Ventilacao", "Iluminacao")}
    d[uso_variavel] = valor
    return d


def _eta_e_fonte(s, p: Pacote, uso: str):
    """Eficiencia e fonte EFECTIVAS do uso, incluindo a excepcao RB4/RB8 [M5]."""
    if uso == "AQS":
        m = AQS[p.aqs]
        return m.eficiencia, m.fonte
    if uso == "Aquecimento":
        m = AQUECIMENTO[p.aquecimento]
        if s.instalado_rb4_rb8 and p.aquecimento == 0:
            return 3.2, "electricidade"
        return m.eficiencia, m.fonte
    m = ARREFECIMENTO[p.arrefecimento]
    if s.instalado_rb4_rb8 and p.arrefecimento == 0:
        return 4.5, "electricidade"
    return m.eficiencia, m.fonte


def _util_nominal(s, c, p: Pacote, uso: str) -> float:
    for u in usos_renovados(s, c, p, 1.0):
        if u.nome == uso:
            return u.util_kwh
    raise KeyError(uso)


def _declive_analitico(s, p: Pacote, uso: str) -> float:
    """EUR de custo global por kWh de necessidade UTIL do uso."""
    eta, fonte = _eta_e_fonte(s, p, uso)
    if not eta:
        return 0.0
    return (PRECO_ENERGIA[fonte] / eta
            * _fator_vp_energia(PERIODO_ANOS, TAXA_DESCONTO, ESCALADA_ENERGIA))


def _medir() -> dict:
    """T1-T5 e as necessidades nominais no motor ACTIVO (o chamador abre `motor_a11.motor(...)`)."""
    falhas = 0
    print("=" * 78)
    print("TESTE DE AFINIDADE — Fase 0, passo 3")
    print(f"tolerancias: 2.a diferenca {TOL_2A_DIF:g} | declive {TOL_DECLIVE:g}")
    print("=" * 78)

    max_2a, pior_2a = 0.0, ""
    max_dec, pior_dec = 0.0, ""
    n_casos = 0

    for rb, cidade_nome in CELULAS:
        s = RB_SPECS[rb]
        c = CIDADES[cidade_nome]
        for ip, p in enumerate(PACOTES_ENSAIO):
            for uso in USOS_EIXO:
                util = _util_nominal(s, c, p, uso)
                if util <= 0.0:
                    continue
                n_casos += 1
                lams = [0.0, 0.25, 0.5, 0.75, 1.0]
                cg = [custo_global(s, c, p, escalada=ESCALADA_ENERGIA,
                                   lambda_occ=_lam(uso, x)) for x in lams]

                # T1 — segunda diferenca (passo uniforme 0,25)
                escala = max(abs(v) for v in cg) or 1.0
                d2 = max(abs(cg[i + 2] - 2 * cg[i + 1] + cg[i]) for i in range(3)) / escala
                if d2 > max_2a:
                    max_2a, pior_2a = d2, f"{rb}|{cidade_nome}|P{ip}|{uso}"

                # T2 — declive numerico (EUR por kWh util) vs analitico
                b_num = (cg[-1] - cg[0]) / util
                b_ana = _declive_analitico(s, p, uso)
                rel = abs(b_num - b_ana) / (abs(b_ana) or 1.0)
                if rel > max_dec:
                    max_dec, pior_dec = rel, f"{rb}|{cidade_nome}|P{ip}|{uso}"

    ok1 = max_2a <= TOL_2A_DIF
    ok2 = max_dec <= TOL_DECLIVE
    falhas += (not ok1) + (not ok2)
    print(f"\n[T1] AFIM na necessidade util  ({n_casos} casos)")
    print(f"     2.a diferenca relativa maxima : {max_2a:.3e}   pior: {pior_2a}")
    print(f"     -> {'PASS' if ok1 else 'FAIL'}")
    print(f"\n[T2] declive numerico == analitico  b = preco/eta * VP")
    print(f"     desvio relativo maximo        : {max_dec:.3e}   pior: {pior_dec}")
    print(f"     -> {'PASS' if ok2 else 'FAIL'}")

    # T3 — controlo negativo
    s, c, p = RB_SPECS["RB6"], CIDADES["Coimbra"], PACOTES_ENSAIO[1]
    util = _util_nominal(s, c, p, "Aquecimento")
    b_num = (custo_global(s, c, p, escalada=ESCALADA_ENERGIA, lambda_occ=_lam("Aquecimento", 1.0))
             - custo_global(s, c, p, escalada=ESCALADA_ENERGIA, lambda_occ=_lam("Aquecimento", 0.0))) / util
    b_ana_pert = _declive_analitico(s, p, "Aquecimento") * (1.0 + 1e-6)
    detetou = abs(b_num - b_ana_pert) / abs(b_ana_pert) > TOL_DECLIVE
    print(f"\n[T3] CONTROLO NEGATIVO (declive analitico perturbado em +1e-6)")
    print(f"     detetado: {'PASS' if detetou else 'FAIL — o teste T2 e decoracao'}")
    falhas += 0 if detetou else 1

    # T4 — CAPEX invariante a' carga (F0 constante)
    max_f0 = 0.0
    for rb, cidade_nome in CELULAS:
        s = RB_SPECS[rb]
        c = CIDADES[cidade_nome]
        for p in PACOTES_ENSAIO:
            f0s = []
            for x in (0.0, 0.5, 1.0):
                lam = {u: x for u in ("AQS", "Aquecimento", "Arrefecimento",
                                      "Ventilacao", "Iluminacao")}
                cg = custo_global(s, c, p, escalada=ESCALADA_ENERGIA, lambda_occ=lam)
                energia = 0.0
                for u in usos_renovados(s, c, p, lam):
                    if not u.eficiencia:
                        continue
                    energia += (u.energia_final() * PRECO_ENERGIA[u.fonte]
                                * _fator_vp_energia(PERIODO_ANOS, TAXA_DESCONTO,
                                                    ESCALADA_ENERGIA))
                pv = STPV[p.stpv].prod_electrica
                if pv:
                    from e4.finance import _preco_pv
                    energia -= pv * _preco_pv() * _fator_vp_energia(
                        PERIODO_ANOS, TAXA_DESCONTO, ESCALADA_ENERGIA)
                f0s.append(cg - energia)
            disp = (max(f0s) - min(f0s)) / (abs(f0s[0]) or 1.0)
            max_f0 = max(max_f0, disp)
    ok4 = max_f0 <= 1e-12
    falhas += 0 if ok4 else 1
    print(f"\n[T4] F0 (CAPEX+subst+manut-residual) invariante a' carga")
    print(f"     dispersao relativa maxima     : {max_f0:.3e}  -> {'PASS' if ok4 else 'FAIL'}")

    # T5 — localizar a nao-linearidade do solar termico
    print(f"\n[T5] nao-linearidade conhecida: res_AQS = min(prod_termica, n_AQS)")
    joelhos = {}
    for i, m in enumerate(STPV):
        if m.prod_termica:
            joelhos[str(i)] = m.prod_termica
            print(f"     STPV[{i}] {m.nome:<18} joelho em E_AQS = "
                  f"{m.prod_termica:>8.1f} kWh/a")
    print("     -> nao quebra a afinidade: acrescenta UM ponto de rutura no 1.o troco")

    # Contexto: as necessidades uteis reais, para dimensionar o eixo E
    print(f"\n--- necessidades uteis nominais (BAU, lambda=1) [kWh/a] ---")
    print(f"{'celula':<18}{'AQS':>10}{'Aquec.':>10}{'Arref.':>10}{'TOTAL':>10}")
    necessidades = {}
    for rb in RB_SPECS:
        for cidade_nome in ("Coimbra", "Bragança", "Évora"):
            s, c = RB_SPECS[rb], CIDADES[cidade_nome]
            v = [_util_nominal(s, c, Pacote(), u) for u in USOS_EIXO]
            necessidades[f"{rb}|{cidade_nome}"] = v
            print(f"{rb + '|' + cidade_nome:<18}" + "".join(f"{x:>10.1f}" for x in v)
                  + f"{sum(v):>10.1f}")

    print("\n" + "=" * 78)
    print("AFINIDADE CONFIRMADA — a proposta mantem a forma"
          if falhas == 0 else f"{falhas} FALHAS — REFORMULAR A PROPOSTA")
    return {"falhas": falhas, "casos": n_casos,
            "T1": {"segunda_diferenca_rel_max": max_2a, "pior": pior_2a, "tolerancia": TOL_2A_DIF, "ok": ok1},
            "T2": {"declive_desvio_rel_max": max_dec, "pior": pior_dec, "tolerancia": TOL_DECLIVE, "ok": ok2},
            "T3": {"perturbacao_rel": 1e-6, "detetado": detetou},
            "T4": {"dispersao_rel_max_F0": max_f0, "tolerancia": 1e-12, "ok": ok4},
            "T5": {"joelhos_E_AQS_kwh": joelhos},
            "necessidades_nominais_bau_kwh": {"usos": list(USOS_EIXO), "celulas": necessidades}}


def _confrontar_necessidades(necessidades: dict, grelha: dict, rel: float = 1e-12) -> list[str]:
    """As necessidades nominais BAU (lambda = 1) tem de ser as da grelha da mesma configuracao."""
    maus = []
    if set(grelha) != set(necessidades):
        maus.append(f"celulas {sorted(set(grelha) ^ set(necessidades))}")
    for k in sorted(set(grelha) & set(necessidades)):
        for u, v, chave in zip(USOS_EIXO, necessidades[k], ("e_aqs", "e_aquecimento", "e_arrefecimento")):
            if not ea.perto(v, grelha[k][chave], rel):
                maus.append(f"{k} {u}: {v!r} != grelha {grelha[k][chave]!r}")
    return maus


def _executar(motor: str) -> tuple[dict, list[str]]:
    med = _medir()
    maus = _confrontar_necessidades(med["necessidades_nominais_bau_kwh"]["celulas"], ea.ler_grelha(motor))
    print(f"\nNECESSIDADES NOMINAIS contra a grelha {motor}: {'IGUAIS (24/24)' if not maus else 'DIFERENTES'}")
    for m in maus[:10]:
        print("    -", m)
    return med, maus


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)            # obrigatorio (DECISOES §35.13); aborta sem ele
    # 1) Regressao em C0 (PREREGISTO_migracao_C2 §5, regra 3; ver o cabecalho).
    with motor_a11.motor("C0"):
        med0, maus0 = _executar("C0")
    ok0 = med0["falhas"] == 0 and med0["casos"] == CASOS_C0 and not maus0
    print(f"\nREGRESSAO C0 ({CASOS_C0} casos, T1-T4 PASS, necessidades = grelha C0): {'IGUAL' if ok0 else 'DIFERENTE'}")
    if not ok0:
        print("ABORTA: o teste de afinidade nao se reproduz em C0 - nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so conferencia; nada gravado.")
        return 0
    # 2) Producao em C2.
    with motor_a11.motor(motor):
        med, maus = _executar(motor)
        etiqueta = motor_a11.etiqueta()
    if maus:
        print("ABORTA: as necessidades nominais nao sao as da grelha da configuracao - nada gravado.")
        return 1
    caminho_grelha = ea.grelha(motor)[0]
    dados = {"meta": {"motor": etiqueta, "gerado_por": "studies/a15_expedito/teste_afinidade.py",
                      "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)",
                      "entradas": {caminho_grelha.replace(os.sep, "/"): ea.grelha(motor)[1]},
                      "regressao_C0": {"casos": med0["casos"], "falhas": med0["falhas"],
                                       "T1_segunda_diferenca_rel_max": med0["T1"]["segunda_diferenca_rel_max"],
                                       "T2_declive_desvio_rel_max": med0["T2"]["declive_desvio_rel_max"],
                                       "T4_dispersao_rel_max_F0": med0["T4"]["dispersao_rel_max_F0"]}},
             **med, "necessidades_iguais_a_grelha": True}
    caminho = ea.saida(os.path.join(_AQUI, "resultados", "teste_afinidade.json"), motor)
    assert os.path.abspath(caminho) == os.path.abspath(SAIDA_C2), caminho
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"gravado: {os.path.relpath(caminho, os.path.dirname(os.path.dirname(_AQUI)))}")
    return 0 if med["falhas"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
