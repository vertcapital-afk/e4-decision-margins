"""studies/a15_expedito/r3b_s1_cenario_limite.py - teste economico da regra E,
estrato S1 (biomassa so para AQS), CENARIO-LIMITE HIPOTETICO.

Pre-registo: PREREGISTO_R3B_teste_economico_E_Astra_2026-09-26.md (auditor externo),
ADENDA_R3B_ambito_reduzido_2026-09-27.md e ADENDA2_R3B_cenario_limite_2026-09-27.md.
Decisoes: DECISOES_Artigo15.md §25.

O QUE FAZ. Acrescenta, em runtime, UMA opcao de AQS nova ao catalogo do motor
(posicao 8: caldeira a pellets <= 15 kW + acumulador, sem circuito de aquecimento),
com os parametros do ficheiro de dados congelado, e decide as 24 celulas do E3/D1
sob a regra do EQUIPAMENTO (E, a sobreposicao do D1). Nao toca em src/e4/, no
catalogo nem em constantes congeladas: as listas e mapas do motor sao estendidos
por mutacao em memoria e repostos no fim.

LEITURA (adenda 2, §2), com eps_c = max(1 EUR/m2; 1 % de |Fref,c|), Fref,c = minimo
FIN30 sob E na referencia (d1_regra_do_equipamento.json; em C2, d1_regra_do_equipamento_C2.json):
  - diferenca_condicionada_novo = Fref,c - minimo FIN30 sob E dos triplos que USAM a
    opcao nova (com sinal; negativa quando a opcao nova perde);
  - delta_c (definicao do pre-registo R3-B §5) = Fref,c - minimo FIN30 sob E do
    catalogo AMPLIADO (antigo + opcao nova) = max(0, diferenca_condicionada_novo);
  - nenhuma celula com delta_c > eps_c -> a opcao acrescentada nao altera a decisao;
  - alguma celula com delta_c > eps_c  -> "SENSIVEL NO CENARIO-LIMITE" nessas celulas.
    Nunca contra-exemplo.
  v2, 28/09/2026 (auditoria externa R6): a v1 gravava a diferenca condicionada com o
  nome delta_c. A classificacao nao muda (eps_c > 0); os nomes passam a ser distintos.
Tambem reporta, por celula, o investimento T2 (sem IVA) a que a opcao nova empata
com o minimo de referencia e a que o bate por eps_c. E descritivo.

CONTROLOS, antes de qualquer leitura (falha = ABORTA):
  C1 identidade: sem a opcao nova, o vencedor e o FIN30 sob E reproduzem o D1 da configuracao 24/24
     (tolerancia 1e-6 EUR/m2).
  C2 linearidade: o FIN30 de um triplo com a opcao nova e afim no investimento, e o
     declive bate com _custo_componente por formula (tolerancia 1e-9 relativa).
  C3 transicao: com investimento enorme a opcao nova nunca vence (0/24); com
     investimento 0 e eficiencia 100 vence em pelo menos uma celula.
  C4 transicao pelo preco (v2, R6): com a eficiencia do cenario fixa, em cada celula
     com investimento de empate > 1 EUR, a opcao nova vence 1 EUR abaixo do empate e
     perde 1 EUR acima.

Configuracao do motor (03/12/2026; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 10; DECISOES_Artigo15 §35.13):
`--motor C0|C2` e obrigatorio (tambem com --controlos). Em C2: primeiro a regressao em C0 contra
`r3b_s1_cenario_limite.json` (versionado, 28/09), depois o calculo dentro de `motor_a11.motor("C2")`, com a grelha
C2 e o D1 C2 (hash fixado e etiqueta conferidos). A opcao nova, os dados, eps_c e os controlos nao mudam.
Escreve: em C0 nada (so conferencia); em C2 APENAS studies/a15_expedito/resultados/r3b_s1_cenario_limite_C2.json.
Uso:  py studies\\a15_expedito\\r3b_s1_cenario_limite.py --motor C2 > e416_r3b_c2.tmp 2>&1
      py studies\\a15_expedito\\r3b_s1_cenario_limite.py --motor C2 --controlos  (so C1-C4, sem regressao nem leitura)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from itertools import product

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_AQUI = os.path.dirname(os.path.abspath(__file__))
_RAIZ = os.path.dirname(os.path.dirname(_AQUI))
for _p in (os.path.join(_RAIZ, "src"), _AQUI):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from e4.escala import CLASSE_AQS, fator_escala  # noqa: E402
from e4.extrapolacao import cidades  # noqa: E402
from e4.finance import (GRUPO_AQS, PERIODO_ANOS, TAXA_DESCONTO,  # noqa: E402
                        _custo_componente, _iva, avaliar_fin30)
from e4.matriz_nacional import RB_SPECS as _RB_LISTA  # noqa: E402
from e4.medidas import (AQS, AQUECIMENTO, ARREFECIMENTO,  # noqa: E402
                        MedidaSistema, Pacote)
import d1_regra_do_equipamento as d1  # noqa: E402  (sobreposicao E do D1, reutilizada)
import entradas_a15 as ea  # noqa: E402  (configuracao do motor; grelha e nomes por configuracao)
motor_a11 = ea.motor_a11

RESULTADOS = os.path.join(_RAIZ, "studies", "a15_expedito", "resultados")
CAMINHO_D1 = os.path.join(RESULTADOS, "d1_regra_do_equipamento.json")
CAMINHO_DADOS = os.path.join(_AQUI, "dados", "r3b_s1_candidatos.json")
CAMINHO_SAIDA = os.path.join(RESULTADOS, "r3b_s1_cenario_limite.json")
CAMINHO_SAIDA_C2 = os.path.join(RESULTADOS, "r3b_s1_cenario_limite_C2.json")   # por extenso; conferido ao correr

# Congelados no commit do script e dos dados (sha256 do conteudo com CRLF->LF).
SHA_D1_LF = "cbbfcfc7c775cef2284856a8eda227e62a885280487e815f4373e0fd84ecb51f"
SHA_DADOS_LF = "77ac6e7ec66fd11353b8e5ba139064a24b4e7072a110ff8d4517f8eb1fb183b3"
# D1 por configuracao: (caminho, SHA-256 LF fixado). C2: gravado no Windows a 02/12/2026 (17:50) e recontado na VM
# (PREREGISTO_migracao_C2_2026-12-02.md §9, passos 3 e 4).
D1 = {"C0": (CAMINHO_D1, SHA_D1_LF),
      "C2": (os.path.join(RESULTADOS, "d1_regra_do_equipamento_C2.json"),
             "28c1cea94a42d197894babddc6047f80d60c20412592fdea40ac70c4bcfb032f")}

POS_NOVA = 8                  # posicao da opcao nova na lista AQS
POS_COMBI = 3                 # caldeira biomassa combi (referencia de vida, grupo, escala)
TOL_C1 = 1e-6
TOL_C2 = 1e-9
EPS_ABS, EPS_REL = 1.0, 0.01  # eps_c = max(1 EUR/m2; 1 % de |Fref,c|) - pre-registo §6


def _sha_lf(caminho: str) -> str:
    return hashlib.sha256(open(caminho, "rb").read().replace(b"\r\n", b"\n")).hexdigest()


class _OpcaoNova:
    """Estende AQS/GRUPO_AQS/CLASSE_AQS em memoria (os modulos do motor partilham os
    mesmos objectos) e repoe-os no fim. Nao escreve em disco."""

    def __init__(self, capex: float, eficiencia: float, lc_anos: int, grupo: int,
                 classe: str, embc: float):
        self.m = MedidaSistema(POS_NOVA, "Opcao nova S1 (sobreposicao R3-B)", eficiencia,
                               "biomassa", embc, capex, lc_anos)
        self.grupo, self.classe = grupo, classe

    def __enter__(self):
        assert len(AQS) == POS_NOVA, f"AQS tem {len(AQS)} entradas; esperadas {POS_NOVA}"
        AQS.append(self.m)
        GRUPO_AQS[POS_NOVA] = self.grupo
        CLASSE_AQS[POS_NOVA] = self.classe
        return self

    def __exit__(self, *exc):
        AQS.pop()
        GRUPO_AQS.pop(POS_NOVA, None)
        CLASSE_AQS.pop(POS_NOVA, None)
        assert len(AQS) == POS_NOVA
        return False


def _fin30_E(s, c, p) -> float:
    base = avaliar_fin30(s, c, p)["fin30_m2"]
    extra, _ = d1._sobreposicao_E(s, p)
    return base + extra / s.area_util


def _celulas(motor: str):
    grelha = ea.ler_grelha(motor)                    # grelha da configuracao: confere o hash e a etiqueta
    specs = {s.rb: s for s in _RB_LISTA}
    cids = cidades("DGEG2025")
    return [(k, specs[v["rb"]], cids[v["cidade"]]) for k, v in grelha.items()]


def _minimo_E(s, c, aqs_range) -> tuple[str, float]:
    vals = {}
    for i, j, l in product(aqs_range, range(len(AQUECIMENTO)), range(len(ARREFECIMENTO))):
        vals[f"{i}-{j}-{l}"] = _fin30_E(s, c, Pacote(aqs=i, aquecimento=j, arrefecimento=l))
    return d1._argmin(vals)


def _melhor_com_nova(s, c) -> tuple[str, float]:
    return _minimo_E(s, c, [POS_NOVA])


def controlos(cels, ref, cand) -> list[str]:
    maus = []
    # C1 identidade contra o D1
    for k, s, c in cels:
        w, v = _minimo_E(s, c, range(POS_NOVA))
        r = ref[k]
        if w != r["vencedor_E"] or abs(v - r["fin30_E_do_vencedor_E"]) > TOL_C1:
            maus.append(f"C1 {k}: {w} {v:.9f} != D1 {r['vencedor_E']} {r['fin30_E_do_vencedor_E']:.9f}")
    # C2 linearidade no investimento, com declive por formula
    k0, s0, c0 = cels[0]
    p0 = Pacote(aqs=POS_NOVA, aquecimento=1, arrefecimento=1)
    fs = []
    for capex in (0.0, 1000.0, 2000.0):
        with _OpcaoNova(capex, cand["eficiencia"], cand["lc_anos"], cand["grupo_manut"],
                        cand["classe_escala"], cand["embc"]):
            fs.append(_fin30_E(s0, c0, p0))
    decl_med = (fs[1] - fs[0]) / 1000.0
    decl_form = _custo_componente(1000.0 * fator_escala(s0.area_util, cand["classe_escala"]),
                                  cand["lc_anos"], cand["grupo_manut"], _iva("REG", False),
                                  PERIODO_ANOS, TAXA_DESCONTO) / 1000.0 / s0.area_util
    if abs((fs[2] - fs[1]) - (fs[1] - fs[0])) > TOL_C2 * abs(fs[1]) or \
            abs(decl_med - decl_form) > TOL_C2 * abs(decl_form):
        maus.append(f"C2 {k0}: declive medido {decl_med:.12g} vs formula {decl_form:.12g}")
    # C3 transicao
    with _OpcaoNova(1e9, cand["eficiencia"], cand["lc_anos"], cand["grupo_manut"],
                    cand["classe_escala"], cand["embc"]):
        n_caro = sum(_minimo_E(s, c, range(POS_NOVA + 1))[0].startswith(f"{POS_NOVA}-") for _, s, c in cels)
    with _OpcaoNova(0.0, 100.0, cand["lc_anos"], cand["grupo_manut"],
                    cand["classe_escala"], cand["embc"]):
        n_barato = sum(_minimo_E(s, c, range(POS_NOVA + 1))[0].startswith(f"{POS_NOVA}-") for _, s, c in cels)
    if n_caro != 0 or n_barato < 1:
        maus.append(f"C3: investimento enorme vence em {n_caro}/24 (esperado 0); "
                    f"investimento 0 e eta 100 vence em {n_barato}/24 (esperado >= 1)")
    print(f"C1 identidade contra o D1: {24 - sum(m.startswith('C1') for m in maus)}/24")
    print(f"C2 linearidade: declive {decl_med:.9g} EUR/m2 por EUR (formula {decl_form:.9g})")
    print(f"C3 transicao: caro {n_caro}/24, barato {n_barato}/24")
    # C4 transicao pelo preco, eficiencia fixa
    n4, n4_ok = 0, 0
    for k, s, c in cels:
        fref = ref[k]["fin30_E_do_vencedor_E"]
        with _OpcaoNova(0.0, cand["eficiencia"], cand["lc_anos"], cand["grupo_manut"],
                        cand["classe_escala"], cand["embc"]):
            _, base = _melhor_com_nova(s, c)
        decl = _custo_componente(fator_escala(s.area_util, cand["classe_escala"]),
                                 cand["lc_anos"], cand["grupo_manut"], _iva("REG", False),
                                 PERIODO_ANOS, TAXA_DESCONTO) / s.area_util
        empate = (fref - base) / decl
        if empate <= 1.0:
            continue
        n4 += 1
        ok = True
        for capex, deve_vencer in ((empate - 1.0, True), (empate + 1.0, False)):
            with _OpcaoNova(capex, cand["eficiencia"], cand["lc_anos"], cand["grupo_manut"],
                            cand["classe_escala"], cand["embc"]):
                w, _ = _minimo_E(s, c, range(POS_NOVA + 1))
            if w.startswith(f"{POS_NOVA}-") != deve_vencer:
                ok = False
        n4_ok += ok
        if not ok:
            maus.append(f"C4 {k}: a opcao nova nao troca de posicao em torno de {empate:.2f} EUR")
    if n4 == 0:
        maus.append("C4: nenhuma celula com investimento de empate > 1 EUR - controlo vazio")
    print(f"C4 transicao pelo preco (eta fixa): {n4_ok}/{n4} celulas")
    return maus


def _ler_d1(motor: str) -> dict:
    """As celulas do D1 da configuracao, depois de conferir o hash fixado e a etiqueta (aborta se nao baterem)."""
    caminho, sha = D1[ea._validar(motor)]
    if _sha_lf(caminho) != sha:
        raise SystemExit(f"ABORTA: {os.path.basename(caminho)} mudou (fixado {sha[:12]}, agora {_sha_lf(caminho)[:12]})")
    with open(caminho, encoding="utf-8") as f:
        dados = json.load(f)
    motor_a11.exigir(dados, motor, os.path.basename(caminho))
    return dados["celulas"]


def _executar(motor: str, so_controlos: bool, gravar: bool) -> tuple[int, dict | None]:
    """O R3-B S1 no motor ACTIVO (o chamador abre `motor_a11.motor(motor)`). Devolve (codigo, dados gravaveis)."""
    if SHA_DADOS_LF == "PREENCHER_NO_COMMIT" and not so_controlos:
        print("ABORTA: dados nao congelados (SHA_DADOS_LF por preencher)")
        return 1, None
    dados = json.load(open(CAMINHO_DADOS, encoding="utf-8"))
    if not so_controlos and _sha_lf(CAMINHO_DADOS) != SHA_DADOS_LF:
        print("ABORTA: r3b_s1_candidatos.json mudou desde o congelamento")
        return 1, None
    cand = dados["cenario_limite"]
    ref = _ler_d1(motor)                             # D1 da configuracao: hash fixado e etiqueta
    cels = _celulas(motor)

    maus = controlos(cels, ref, cand)
    if maus:
        print("ABORTA: controlo falhou\n  " + "\n  ".join(maus))
        return 1, None
    if so_controlos:
        print("--controlos: C1-C4 PASS; leitura nao feita (o hash dos dados NAO e verificado neste modo)")
        return 0, None

    reg = {}
    for k, s, c in cels:
        fref = ref[k]["fin30_E_do_vencedor_E"]
        eps = max(EPS_ABS, EPS_REL * abs(fref))
        with _OpcaoNova(cand["capex_t2_sem_iva"], cand["eficiencia"], cand["lc_anos"],
                        cand["grupo_manut"], cand["classe_escala"], cand["embc"]):
            wn, vn = _melhor_com_nova(s, c)
            decl = _custo_componente(fator_escala(s.area_util, cand["classe_escala"]),
                                     cand["lc_anos"], cand["grupo_manut"], _iva("REG", False),
                                     PERIODO_ANOS, TAXA_DESCONTO) / s.area_util
        dif_cond = fref - vn
        dc = max(0.0, dif_cond)                           # pre-registo R3-B §5
        base = vn - decl * cand["capex_t2_sem_iva"]      # FIN30 do melhor triplo novo a investimento 0
        reg[k] = {"vencedor_E_ref": ref[k]["vencedor_E"], "fref": fref, "eps_c": eps,
                  "melhor_triplo_novo": wn, "fin30_melhor_novo": vn,
                  "diferenca_condicionada_novo": dif_cond, "delta_c": dc,
                  "sensivel": dc > eps,
                  "capex_t2_empate": (fref - base) / decl,
                  "capex_t2_bate_por_eps": (fref - eps - base) / decl}
    n_sens = sum(r["sensivel"] for r in reg.values())
    print("=" * 100)
    print(f"R3-B S1 - cenario-limite HIPOTETICO (regra E, FIN30 REG, DGEG2025, lambda=1, motor {motor})")
    print(f"opcao nova: investimento T2 sem IVA {cand['capex_t2_sem_iva']:.2f} EUR, "
          f"eta {cand['eficiencia']}, LC {cand['lc_anos']} a, grupo {cand['grupo_manut']}, "
          f"escala {cand['classe_escala']}")
    print("=" * 100)
    print(f"{'celula':<16}{'ref E':>8}{'Fref':>10}{'eps_c':>8}{'novo':>8}{'F novo':>10}"
          f"{'dif.cond':>9}{'Dc':>7}{'capex empate':>14}{'capex -eps':>12}")
    for k, r in reg.items():
        print(f"{k:<16}{r['vencedor_E_ref']:>8}{r['fref']:>10.3f}{r['eps_c']:>8.3f}"
              f"{r['melhor_triplo_novo']:>8}{r['fin30_melhor_novo']:>10.3f}"
              f"{r['diferenca_condicionada_novo']:>9.3f}{r['delta_c']:>7.3f}"
              f"{r['capex_t2_empate']:>14.1f}{r['capex_t2_bate_por_eps']:>12.1f}")
    if n_sens == 0:
        leitura = ("NA CONFIGURACAO HIPOTETICA ENSAIADA, NAS 24 CELULAS E SOB OS PRESSUPOSTOS "
                   "DECLARADOS, A OPCAO ACRESCENTADA NAO ALTERA A DECISAO PELO LIMIAR FIXADO "
                   "(delta_c <= eps_c em todas). Nao se conclui inexistencia de alternativa S1 "
                   "competitiva nem elegibilidade tecnica.")
    else:
        leitura = (f"SENSIVEL NO CENARIO-LIMITE em {n_sens}/24 celulas (HIPOTETICO; "
                   "nao e contra-exemplo)")
    print(f"LEITURA: {leitura}")
    meta = {"gerado_por": "studies/a15_expedito/r3b_s1_cenario_limite.py",
            "preregisto": ["PREREGISTO_R3B_teste_economico_E_Astra_2026-09-26.md",
                           "ADENDA_R3B_ambito_reduzido_2026-09-27.md",
                           "ADENDA2_R3B_cenario_limite_2026-09-27.md"],
            "sha_d1_lf": D1[motor][1], "sha_dados_lf": SHA_DADOS_LF,
            "cenario_limite": cand, "estatuto": "HIPOTETICO",
            "leitura": leitura}
    if motor != "C0":
        meta = {"motor": motor_a11.etiqueta(), **meta, "sha_grelha_lf": ea.grelha(motor)[1],
                "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    saida = {"meta": meta, "resumo": {"celulas": len(reg), "sensiveis": n_sens}, "celulas": reg}
    if gravar:
        caminho = ea.saida(CAMINHO_SAIDA, motor)
        assert motor != "C2" or os.path.abspath(caminho) == os.path.abspath(CAMINHO_SAIDA_C2), caminho
        with open(caminho, "w", encoding="utf-8", newline="\n") as f:
            json.dump(saida, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"escrito: {os.path.relpath(caminho, _RAIZ)}")
    return 0, saida


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)            # obrigatorio (DECISOES §35.13); aborta sem ele
    if "--controlos" in motor_a11.argv_sem_motor(argv):
        with motor_a11.motor(motor):
            return _executar(motor, True, False)[0]
    # 1) Regressao: em C0, o resultado tem de ser o versionado (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        codigo, d0 = _executar("C0", False, False)
    if codigo:
        print("ABORTA: o R3-B em C0 nao chegou ao fim - nada se produz em C2.")
        return codigo
    versionado = json.load(open(CAMINHO_SAIDA, encoding="utf-8"))
    dif = ea.diferencas(d0, versionado, rel=1e-12)
    print(f"\nREGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif:
        print("ABORTA: o R3-B versionado nao se reproduz em C0 - nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so conferencia; nada gravado.")
        return 0
    # 2) Producao em C2.
    with motor_a11.motor(motor):
        return _executar(motor, False, True)[0]


if __name__ == "__main__":
    raise SystemExit(main())
