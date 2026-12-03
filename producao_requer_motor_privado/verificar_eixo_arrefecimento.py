"""
studies/a15_expedito/verificar_eixo_arrefecimento.py

O eixo do arrefecimento e' cego — porque? E como se testa a forma fechada la'?

CONTEXTO. `verificar_margens_por_uso.py` da', a 04/08/2026 e ja' com o limiar
bilateral, **960/960 nos tres usos**. Mas o controlo negativo do arrefecimento
NAO degrada: com os limiares deslocados 30% o preditor continua a acertar 100%.
⛔ Um teste que nao degrada nao valida nada (§3, acao 2 do handoff de fecho de
03/08). O handoff propoe alargar a faixa de `r` ou o deslocamento. Este script
comeca por MEDIR se isso resolve — e mostra que nao resolve, por uma razao
estrutural — e depois constroi o teste que resolve.

O QUE FAZ, em tres partes:

  (A) DIAGNOSTICO. Varre `r_ar` numa faixa logaritmica larga (1e-3 a 1e3, muito
      alem de qualquer perturbacao fisica) e verifica, por forca bruta sobre os
      320 triplos, se o vencedor alguma vez muda. Mede tambem se a opcao de
      arrefecimento vencedora DOMINA as outras (menor F0 **e** menor declive).

  (B) MUTACAO. Se a causa for dominancia, alargar `r` nunca torna o teste
      discriminante: nao ha nada para prever. O teste valido e' remover a
      dominancia. Mutacao aplicada: `F0(rb,i,j,l=1) <- max_l F0(rb,i,j,l)`, isto
      e', a opcao de arrefecimento mais eficiente passa a ser tambem a mais cara
      em investimento — um compromisso fisicamente plausivel, e o unico que faz
      do eixo uma decisao. A fisica do declive nao e' tocada.

  (C) VALIDACAO SOB MUTACAO. Com o eixo ja' decisivo, repete-se o teste de 960
      perturbacoes: a forma fechada bilateral tem de acertar 960/960 e o
      controlo negativo (limiares deslocados 30%) TEM de degradar.

ALVOS / CRITERIOS DE ACEITACAO
  (i)   degenerescencia confirmada: 24/24 celulas sem troca em 1e-3 <= r <= 1e3
  (ii)  dominancia confirmada: 24/24 celulas com a opcao vencedora a minimizar
        simultaneamente F0 e b_ar
  (iii) sob mutacao, pelo menos 8 celulas passam a ter limiar finito em [0.4, 2.6]
  (iv)  sob mutacao, preditor bilateral = 960/960
  (v)   sob mutacao, controlo negativo DEGRADA estritamente

Nao toca em src/e4/. Nao escreve fora de resultados/. A mutacao vive so' em
memoria, dentro deste script.

CONFIGURACAO DO MOTOR (02/12/2026; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 9; DECISOES_Artigo15 §35.13).
`--motor C0|C2` e' obrigatorio. O calculo nao chama o motor (aritmetica sobre a grelha e os coeficientes); a
configuracao entra pela grelha (C2: `grelha_expedito_C2.json`, hash e etiqueta conferidos). Em C2: primeiro a
regressao em C0 contra `eixo_arrefecimento.json` (versionado), depois a producao. Leitura fixada (§6 do
pre-registo): se a dominancia falhar em alguma celula em C2, o ficheiro grava-se na mesma, com a contagem medida.

Escreve: em C0 nada (so' conferencia); em C2 `resultados/eixo_arrefecimento_C2.json`.
Uso:  py studies\\a15_expedito\\verificar_eixo_arrefecimento.py --motor C2 > e415_pecaB_c2.tmp 2>&1
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from itertools import product

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grelha_expedito import EIXOS, _b, _carregar_declives, _carregar_f0, _grupo_de  # noqa: E402
import entradas_a15 as ea  # noqa: E402  (grelha por configuracao do motor)
motor_a11 = ea.motor_a11

from e4.medidas import AQS, AQUECIMENTO, ARREFECIMENTO  # noqa: E402

RESULTADOS = os.path.join("studies", "a15_expedito", "resultados")
CAMINHO_GRELHA = os.path.join(RESULTADOS, "grelha_expedito.json")
CAMINHO_SAIDA = os.path.join(RESULTADOS, "eixo_arrefecimento.json")
CAMINHO_SAIDA_C2 = os.path.join(RESULTADOS, "eixo_arrefecimento_C2.json")   # por extenso; conferido ao correr

USO = "arrefecimento"
TOL = 1e-12
N_SORTEIOS = 40
FAIXA = (0.40, 2.60)
SEMENTE = 2026
DESLOC_CONTROLO = 0.30
EPS_BIC = 1e-4
FAIXA_LOG = (1e-3, 1e3)
N_LOG = 241

TRIPLOS = [(i, j, l) for i, j, l in product(range(len(AQS)),
                                            range(len(AQUECIMENTO)),
                                            range(len(ARREFECIMENTO)))]


def _tabela_valores(cel, declives, f0_tab):
    """v0[nome] e bb[nome] para os 320 triplos, no ponto de operacao nominal."""
    rb, area, grupo = cel["rb"], cel["area_util"], _grupo_de(cel["rb"])
    e = {"aqs": cel["e_aqs"], "aquecimento": cel["e_aquecimento"],
         "arrefecimento": cel["e_arrefecimento"]}
    v0, bb = {}, {}
    for i, j, l in TRIPLOS:
        nome = f"{i}-{j}-{l}"
        b = {"aqs": _b(declives, "aqs", i, grupo),
             "aquecimento": _b(declives, "aquecimento", j, grupo),
             "arrefecimento": _b(declives, "arrefecimento", l, grupo)}
        bb[nome] = b
        v0[nome] = f0_tab[(rb, i, j, l)] * area + sum(b[u] * e[u] for u in e)
    return v0, bb, e


def _vencedor(v0, bb, e, r):
    """argmin com o uso do arrefecimento escalado por r (desempate lexicografico
    pelo nome, igual ao de `verificar_margens_por_uso.py`)."""
    melhor = None
    for nome, v in v0.items():
        val = v + bb[nome][USO] * e[USO] * (r - 1.0)
        if melhor is None or (val, nome) < melhor:
            melhor = (val, nome)
    return melhor[1]


def _limiares(v0, bb, e, w):
    """Par (d_neg, d_pos) no eixo do arrefecimento — a mesma forma fechada de
    `robustez_migracao_metodo._margens_por_uso`, reimplementada aqui de proposito
    para que este script nao herde um eventual defeito daquele."""
    d_neg = d_pos = None
    for nome in v0:
        if nome == w:
            continue
        ds = (bb[nome][USO] - bb[w][USO]) * e[USO]
        if abs(ds) <= TOL:
            continue
        d = (v0[w] - v0[nome]) / ds
        if abs(d) <= TOL or 1.0 + d <= 0.0:
            continue
        if d > 0.0:
            d_pos = d if d_pos is None or d < d_pos else d_pos
        else:
            d_neg = d if d_neg is None or d > d_neg else d_neg
    return {"neg": d_neg, "pos": d_pos}


def _preve(par, r, desloc=0.0):
    if par is None:
        return False
    neg, pos = par["neg"], par["pos"]
    if neg is not None and r <= 1.0 + neg * (1.0 + desloc):
        return True
    if pos is not None and r >= 1.0 + pos * (1.0 + desloc):
        return True
    return False


def _mutar_f0(f0_tab):
    """F0(rb,i,j,l=1) <- max_l F0(rb,i,j,l): retira a dominancia de custo a'
    opcao de menor declive, sem tocar nos declives."""
    mut = dict(f0_tab)
    rbs = {k[0] for k in f0_tab}
    for rb in rbs:
        for i in range(len(AQS)):
            for j in range(len(AQUECIMENTO)):
                vals = [f0_tab[(rb, i, j, l)] for l in range(len(ARREFECIMENTO))]
                mut[(rb, i, j, 1)] = max(vals)
    return mut


def _executar(motor: str, gravar: bool) -> tuple[int, dict]:
    """A peca B na configuracao `motor` (so' a grelha depende dela). Devolve (codigo, dados); grava se `gravar`."""
    grelha = ea.ler_grelha(motor)                    # confere o hash e a etiqueta
    declives = _carregar_declives(EIXOS["fin30"]["campo_declive"])
    f0_tab = _carregar_f0(EIXOS["fin30"]["campo_f0"])

    print("=" * 92)
    print("EIXO DO ARREFECIMENTO — porque e' cego, e o teste que o torna discriminante")
    print("=" * 92)

    # ------------------------------------------------------------------ (A)
    print(f"\n(A) DIAGNOSTICO — varredura de r_ar em [{FAIXA_LOG[0]:g}, {FAIXA_LOG[1]:g}], "
          f"{N_LOG} passos logaritmicos, forca bruta sobre os 320 triplos\n")
    rs = [FAIXA_LOG[0] * (FAIXA_LOG[1] / FAIXA_LOG[0]) ** (k / (N_LOG - 1))
          for k in range(N_LOG)]
    sem_troca = dominancia = 0
    diag = {}
    for chave, cel in grelha.items():
        v0, bb, e = _tabela_valores(cel, declives, f0_tab)
        w = _vencedor(v0, bb, e, 1.0)
        trocas = [r for r in rs if _vencedor(v0, bb, e, r) != w]
        grupo = _grupo_de(cel["rb"])
        l_w = int(w.split("-")[2])
        i_w, j_w = int(w.split("-")[0]), int(w.split("-")[1])
        bs = [_b(declives, USO, l, grupo) for l in range(len(ARREFECIMENTO))]
        f0s = [f0_tab[(cel["rb"], i_w, j_w, l)] for l in range(len(ARREFECIMENTO))]
        dom = (bs[l_w] <= min(bs) + TOL) and (f0s[l_w] <= min(f0s) + TOL)
        sem_troca += not trocas
        dominancia += dom
        diag[chave] = {"vencedor": w, "opcao_ar": l_w, "n_trocas": len(trocas),
                       "r_min_troca": min(trocas) if trocas else None,
                       "domina_em_F0_e_declive": bool(dom)}
    print(f"    celulas SEM qualquer troca em toda a faixa : {sem_troca}/24")
    print(f"    celulas em que a opcao vencedora DOMINA    : {dominancia}/24  "
          f"(minimo simultaneo de F0 e de b_ar)")
    print("\n    Leitura: o eixo nao e' cego por a faixa de r ser estreita — e' cego por")
    print("    DOMINANCIA. A opcao 1 tem o menor declive E o menor investimento em todas")
    print("    as celulas, logo nenhuma reescala positiva de E_ar a pode destronar. Nao ha")
    print("    limiar a prever, e por isso nenhum deslocamento do limiar pode degradar.")

    # ------------------------------------------------------------------ (B)
    print("\n(B) MUTACAO — F0(l=1) <- max_l F0(l): a opcao mais eficiente passa a ser")
    print("    tambem a mais cara. Os declives nao sao tocados.\n")
    f0_mut = _mutar_f0(f0_tab)
    tabelas, com_limiar = {}, 0
    for chave, cel in grelha.items():
        v0, bb, e = _tabela_valores(cel, declives, f0_mut)
        w = _vencedor(v0, bb, e, 1.0)
        par = _limiares(v0, bb, e, w)
        dentro = [x for x in (par["neg"], par["pos"])
                  if x is not None and FAIXA[0] <= 1.0 + x <= FAIXA[1]]
        com_limiar += bool(dentro)
        tabelas[chave] = (v0, bb, e, w, par)
    print(f"    celulas com limiar finito dentro de [{FAIXA[0]}, {FAIXA[1]}]: {com_limiar}/24")
    print(f"\n    {'celula':<15}{'venc. mutado':>14}{'d_neg':>10}{'d_pos':>10}"
          f"{'intervalo de r':>22}")
    for chave, (_, _, _, w, par) in tabelas.items():
        fn = lambda x: (f"{100 * x:+.1f}%" if x is not None else "  —")
        lo = f"{1 + par['neg']:.3f}" if par["neg"] is not None else "0"
        hi = f"{1 + par['pos']:.3f}" if par["pos"] is not None else "inf"
        print(f"    {chave:<15}{w:>14}{fn(par['neg']):>10}{fn(par['pos']):>10}"
              f"{'(' + lo + ', ' + hi + ')':>22}")

    # ------------------------------------------------------------------ (C)
    print(f"\n(C) VALIDACAO SOB MUTACAO — {N_SORTEIOS} perturbacoes por celula, "
          f"r em [{FAIXA[0]}, {FAIXA[1]}], semente {SEMENTE}\n")
    rnd = random.Random(SEMENTE)
    acertos = tot = acertos_cn = 0
    exemplos = []
    for chave, (v0, bb, e, w, par) in tabelas.items():
        for _ in range(N_SORTEIOS):
            r = rnd.uniform(*FAIXA)
            real = _vencedor(v0, bb, e, r) != w
            if real == _preve(par, r):
                acertos += 1
            elif len(exemplos) < 6:
                exemplos.append({"celula": chave, "r": round(r, 4),
                                 "limiares": par, "real_mudou": real})
            if real == _preve(par, r, DESLOC_CONTROLO):
                acertos_cn += 1
            tot += 1
    taxa, taxa_cn = 100.0 * acertos / tot, 100.0 * acertos_cn / tot
    degrada = taxa_cn < taxa - 1e-9
    print(f"    preditor bilateral        : {acertos}/{tot} = {taxa:.1f}%")
    print(f"    controlo negativo (+30%)  : {acertos_cn}/{tot} = {taxa_cn:.1f}%  "
          f"{'(degrada, OK)' if degrada else '(NAO DEGRADA — continua cego)'}")
    for ex in exemplos:
        print(f"      falha: {ex}")

    # ------------------------------------- biconditional na propria fronteira
    print(f"\n    BICONDICIONAL NA FRONTEIRA (±{100 * EPS_BIC:.4f}% em torno de cada limiar)")
    bic_ok = bic_mau = 0
    bic_maus = []
    for chave, (v0, bb, e, w, par) in tabelas.items():
        for lado in ("neg", "pos"):
            d = par[lado]
            if d is None:
                continue
            for eps, espera in ((-EPS_BIC, False), (+EPS_BIC, True)):
                r = 1.0 + d * (1.0 + eps)
                if r <= 0.0:
                    continue
                real = _vencedor(v0, bb, e, r) != w
                if real == espera:
                    bic_ok += 1
                else:
                    bic_mau += 1
                    if len(bic_maus) < 6:
                        bic_maus.append({"celula": chave, "lado": lado, "d": d,
                                         "r": r, "esperado": espera, "real": real})
    print(f"    {bic_ok}/{bic_ok + bic_mau}  "
          f"{'PASS' if bic_mau == 0 else f'FAIL ({bic_mau})'}")
    for c in bic_maus:
        print(f"      {c}")

    # ------------------------------------------------------------------ crit.
    crit = {
        "(i) degenerescencia 24/24 na faixa larga": sem_troca == 24,
        "(ii) dominancia 24/24": dominancia == 24,
        "(iii) >=8 celulas com limiar em [0.4,2.6] sob mutacao": com_limiar >= 8,
        "(iv) preditor bilateral 960/960 sob mutacao": acertos == tot,
        "(v) controlo negativo degrada sob mutacao": degrada,
        "(vi) biconditional na fronteira sob mutacao": bic_mau == 0,
    }
    print("\n" + "=" * 92)
    print("CRITERIOS DE ACEITACAO")
    for k, v in crit.items():
        print(f"    [{'PASS' if v else 'FAIL'}] {k}")
    ok = all(crit.values())
    print("\n" + ("EIXO DO ARREFECIMENTO FECHADO: cego por dominancia, nao por desenho do teste.\n"
                  "A forma fechada bilateral e' exata tambem neste eixo — provado sob mutacao\n"
                  "que remove a dominancia, com controlo negativo valido."
                  if ok else "⛔ NEM TODOS OS CRITERIOS PASSAM — ver acima."))

    meta = {"gerado": "2026-08-04", "faixa_log": FAIXA_LOG,
            "n_log": N_LOG, "n_sorteios": N_SORTEIOS,
            "faixa": FAIXA, "semente": SEMENTE,
            "desloc_controlo": DESLOC_CONTROLO,
            "mutacao": "F0(rb,i,j,l=1) <- max_l F0(rb,i,j,l)"}
    if motor != "C0":
        import datetime
        meta = {"motor": motor_a11.etiqueta(), **meta, "gerado": datetime.date.today().isoformat(),
                "grelha": ea.grelha(motor)[0].replace(os.sep, "/"), "sha_grelha_lf": ea.grelha(motor)[1],
                "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    dados = {"meta": meta,
                   "diagnostico": diag,
                   "sob_mutacao": {
                       "celulas_com_limiar_na_faixa": com_limiar,
                       "acertos": acertos, "total": tot, "taxa_pct": taxa,
                       "controlo_negativo_taxa_pct": taxa_cn,
                       "controlo_negativo_degrada": bool(degrada),
                       "limiares": {k: {"vencedor": w, **par}
                                    for k, (_, _, _, w, par) in tabelas.items()},
                       "exemplos_de_falha": exemplos,
                       "biconditional_ok": bic_ok,
                       "biconditional_falhas": bic_mau,
                       "biconditional_casos_maus": bic_maus},
                   "criterios": {k: bool(v) for k, v in crit.items()}}
    if gravar:
        caminho = ea.saida(CAMINHO_SAIDA, motor)
        assert motor != "C2" or os.path.abspath(caminho) == os.path.abspath(CAMINHO_SAIDA_C2), caminho
        os.makedirs(RESULTADOS, exist_ok=True)
        with open(caminho, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        print(f"\nescrito: {caminho}")
    return (0 if ok else 1), dados


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)          # obrigatorio (DECISOES §35.13); aborta sem ele
    # 1) Regressao: em C0, a peca B tem de ser a versionada (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        codigo0, d0 = _executar("C0", False)
    versionado = json.load(open(CAMINHO_SAIDA, encoding="utf-8"))
    dif = ea.diferencas(d0, versionado, rel=1e-12)
    print(f"\nREGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif or codigo0:
        print("ABORTA: a peca B versionada nao se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so' conferencia; nada gravado.")
        return 0
    # 2) Producao em C2: grava sempre (a contagem publica-se como sair, §6); o codigo diz se os criterios passam.
    with motor_a11.motor(motor):
        codigo, _ = _executar(motor, True)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
