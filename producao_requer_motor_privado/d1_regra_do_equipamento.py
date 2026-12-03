"""studies/a15_expedito/d1_regra_do_equipamento.py - ensaio D1 do A15: a decisao
de sistemas sob a reparticao ESTATICA do catalogo contra a regra do EQUIPAMENTO
(pre-registo PREREGISTO_D1_regra_do_equipamento_2026-09-24.md;
[DECISAO-ST-A15-delta-2019], opcao A, decidida a 24/09/2026).

PORQUE EXISTE. O Catalogo de Sistemas Rev.6 (Etapa 1) reparte o CAPEX de cada
maquina partilhada entre usos em proporcao das necessidades uteis de COIMBRA
(HDD=973, CDD=449) e aplica essas quotas a todos os RB e a todas as cidades:
Multi-Split / BC ar-agua / BC Alta Temp. 89 % aquecimento + 11 % arrefecimento;
caldeira de biomassa combi 75 % aquecimento + 25 % AQS; GSHP 65 % + 25 % AQS +
10 % arrefecimento. E a convencao dos trabalhos de 2015-2019 do autor, fixada.
O decisor (24/09): a reparticao proporcional so e admissivel DINAMICA
(envolvente, padrao de utilizacao, clima). Este ensaio mede quanto a decisao
depende disso.

TRES REGRAS DE CUSTEIO (so CAPEX de sistemas muda; energia igual):
  L  legado     - o motor por omissao: cada uso paga a sua quota estatica.
  P  partilhado - o motor com modo_capex="partilhado" (07/08/2026): so o par
                  aquecimento<->arrefecimento; AQS com quota estatica.
  E  equipamento - sobreposicao em runtime (nao toca em src/e4/): cada maquina
                  partilhada que o triplo usa, por QUALQUER uso, paga-se UMA vez
                  e INTEIRA (soma das suas quotas do catalogo). FIN30_E = FIN30_L
                  + VP das quotas em falta.
  D  dinamica   - a maquina inteira repartida pelos usos que ela serve, em
                  proporcao das necessidades uteis REAIS do motor nessa celula.
                  Identidade: D == E em todos os triplos (a soma das quotas e a
                  maquina). Mede-se, nao se presume.

⛔ MOTOR (02/12/2026, DECISOES_Artigo15 §35.13; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 4). `--motor C0|C2`
   obrigatorio. Em C2: primeiro reproduz em C0 o D1 versionado (aborta se nao bater) e so' depois corre em
   `motor_a11.motor("C2")`, sobre `grelha_expedito_C2.json`, e grava `d1_regra_do_equipamento_C2.json` com a
   etiqueta do motor. Em C0: so' confere; nao grava.

Escreve APENAS studies/a15_expedito/resultados/d1_regra_do_equipamento[_C2].json.
Uso:  py studies\\a15_expedito\\d1_regra_do_equipamento.py --motor C2 > d1.tmp 2>&1
      py studies\\a15_expedito\\d1_regra_do_equipamento.py --motor C2 --seco  (uma celula em C2; sem veredictos)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from itertools import product

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_AQUI = os.path.dirname(os.path.abspath(__file__))
_RAIZ = os.path.dirname(os.path.dirname(_AQUI))
_SRC = os.path.join(_RAIZ, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from e4.escala import (CLASSE_AQS, CLASSE_AQUECIMENTO,  # noqa: E402
                       CLASSE_ARREFECIMENTO, fator_escala)
from e4.extrapolacao import cidades  # noqa: E402
from e4.finance import (GRUPO_AQS, GRUPO_AQUECIMENTO,  # noqa: E402
                        GRUPO_ARREFECIMENTO, PERIODO_ANOS, TAXA_DESCONTO,
                        _custo_componente, _iva, avaliar_fin30)
from e4.matriz_nacional import RB_SPECS as _RB_LISTA  # noqa: E402
from e4.medidas import (AQS, AQUECIMENTO, ARREFECIMENTO, Pacote,  # noqa: E402
                        idx_capex_bau_split, usos_renovados)

if _AQUI not in sys.path:
    sys.path.insert(0, _AQUI)
import entradas_a15 as ea  # noqa: E402
motor_a11 = ea.motor_a11

RESULTADOS = os.path.join(_RAIZ, "studies", "a15_expedito", "resultados")
CAMINHO_GRELHA = os.path.join(RESULTADOS, "grelha_expedito.json")
CAMINHO_SAIDA = os.path.join(RESULTADOS, "d1_regra_do_equipamento.json")
SHA_GRELHA = "b5b34a0800deed6ded1ced1b61387e5307332b6f5026cdb6245bbb096507aa29"
# 25/09/2026 - hashes com fins de linha normalizados (CRLF->LF): o checkout
# (`* text=auto`) muda os bytes dos .json e o hash dos bytes crus deixava de
# bater num clone limpo (achado da auditoria externa de 25/09, E2). As
# constantes SHA_* sem sufixo sao os bytes da arvore do decisor a data do
# pre-registo (so registo, gravadas no JSON de saida); a verificacao usa as _LF.
SHA_GRELHA_LF = "9b55d89a863d867fa8b4839682cceaa0428961c9bf50b77eb7918a900168dd36"

LISTAS = {"aqs": (AQS, CLASSE_AQS, GRUPO_AQS, "AQS"),
          "aquecimento": (AQUECIMENTO, CLASSE_AQUECIMENTO, GRUPO_AQUECIMENTO, "Aquecimento"),
          "arrefecimento": (ARREFECIMENTO, CLASSE_ARREFECIMENTO, GRUPO_ARREFECIMENTO, "Arrefecimento")}

# Maquinas partilhadas, por (lista, POSICAO na lista) -> quota declarada no
# Catalogo Rev.6 (Etapa 1, rotulos das tabelas e §5-6). ARREFECIMENTO: posicoes
# 0..4 = ids 0,1,4,5,7. O script ABORTA se as quotas medidas no catalogo do
# motor se afastarem mais de 0,5 pp das declaradas.
MAQUINAS = {
    "multi_split":    {("aquecimento", 1): 0.89, ("arrefecimento", 1): 0.11},
    "bc_ar_agua":     {("aquecimento", 4): 0.89, ("arrefecimento", 2): 0.11},
    "bc_alta_temp":   {("aquecimento", 7): 0.89, ("arrefecimento", 4): 0.11},
    "gshp":           {("aqs", 5): 0.25, ("aquecimento", 5): 0.65, ("arrefecimento", 3): 0.10},
    "combi_biomassa": {("aqs", 3): 0.25, ("aquecimento", 3): 0.75},
}
TOL_QUOTA = 0.005
TAU_REL = 1e-9
PENALIDADE_CN = 1000.0      # EUR/m2 somados ao vencedor L numa copia -> tem de trocar


def _quotas_do_catalogo() -> dict:
    out = {}
    for m, linhas in MAQUINAS.items():
        tot = sum(LISTAS[c][0][pos].capex for c, pos in linhas)
        out[m] = {f"{c}[{pos}]": LISTAS[c][0][pos].capex / tot for c, pos in linhas}
    return out


def _verificar_quotas() -> list[str]:
    maus, q = [], _quotas_do_catalogo()
    for m, linhas in MAQUINAS.items():
        for (c, pos), decl in linhas.items():
            med = q[m][f"{c}[{pos}]"]
            if abs(med - decl) > TOL_QUOTA:
                maus.append(f"{m} {c}[{pos}]: catalogo {med:.4f} != declarado {decl}")
        lcs = {LISTAS[c][0][pos].lc_anos for c, pos in linhas}
        grupos = {LISTAS[c][2][pos] for c, pos in linhas}
        classes = {LISTAS[c][1][pos] for c, pos in linhas}
        if len(lcs) != 1 or len(grupos) != 1 or len(classes) != 1:
            maus.append(f"{m}: quotas com LC/grupo/classe diferentes {lcs} {grupos} {classes}"
                        " - a soma das quotas nao e uma maquina")
    return maus


def _linhas_usadas(s, p) -> set:
    return {("aqs", p.aqs),
            ("aquecimento", idx_capex_bau_split(s, "aquecimento", p.aquecimento)),
            ("arrefecimento", idx_capex_bau_split(s, "arrefecimento", p.arrefecimento))}


def _custo_linha(s, cat, pos) -> float:
    lst, cmap, gmap, _ = LISTAS[cat]
    capex = lst[pos].capex * fator_escala(s.area_util, cmap[pos])
    return _custo_componente(capex, lst[pos].lc_anos, gmap[pos], _iva("REG", False),
                             PERIODO_ANOS, TAXA_DESCONTO)


def _sobreposicao_E(s, p) -> tuple[float, list]:
    """(EUR a somar ao FIN30_L, maquinas partilhadas usadas) - quotas em falta."""
    usadas, extra, maqs = _linhas_usadas(s, p), 0.0, []
    for m, linhas in MAQUINAS.items():
        if usadas & set(linhas):
            maqs.append(m)
            for (c, pos) in set(linhas) - usadas:
                extra += _custo_linha(s, c, pos)
    return extra, maqs


def _custo_D_menos_E(s, c, p) -> tuple[float, dict]:
    """Custo de sistemas partilhados sob D menos sob E [EUR], e as quotas dinamicas.
    D: maquina inteira repartida pelos usos que ela SERVE neste triplo, em
    proporcao da necessidade util real do motor."""
    usadas = _linhas_usadas(s, p)
    util = {u.nome: u.util_real() for u in usos_renovados(s, c, p)}
    dif, quotas = 0.0, {}
    for m, linhas in MAQUINAS.items():
        servidas = [(cat, pos) for (cat, pos) in linhas if (cat, pos) in usadas]
        if not servidas:
            continue
        inteira = sum(_custo_linha(s, cat, pos) for cat, pos in linhas)
        pesos = {cat: util[LISTAS[cat][3]] for cat, _ in servidas}
        tot = sum(pesos.values())
        cobrado = sum(inteira * w / tot for w in pesos.values()) if tot > 0 else inteira
        dif += cobrado - inteira
        quotas[m] = {cat: (w / tot if tot > 0 else None) for cat, w in pesos.items()}
    return dif, quotas


def _argmin(vals: dict) -> tuple[str, float]:
    return min(((v, k) for k, v in vals.items()))[::-1]


def _executar(motor: str, seco: bool, gravar: bool) -> tuple[int, dict | None]:
    """O ensaio no motor ACTIVO (o chamador abre `motor_a11.motor(motor)`). Devolve (codigo, dados gravaveis)."""
    caminho_grelha, sha_grelha_lf = ea.grelha(motor)
    if hashlib.sha256(open(caminho_grelha, "rb").read().replace(b"\r\n", b"\n")).hexdigest() != sha_grelha_lf:
        print(f"ABORTA: {os.path.basename(caminho_grelha)} mudou desde o pre-registo")
        return 1, None
    maus = _verificar_quotas()
    if maus:
        print("ABORTA: o catalogo do motor nao e o do pre-registo:\n  " + "\n  ".join(maus))
        return 1, None
    grelha = json.load(open(caminho_grelha, encoding="utf-8"))
    motor_a11.exigir(grelha, motor, os.path.basename(caminho_grelha))
    specs = {s.rb: s for s in _RB_LISTA}
    cids = cidades("DGEG2025")
    triplos = list(product(range(len(AQS)), range(len(AQUECIMENTO)), range(len(ARREFECIMENTO))))

    t0 = time.perf_counter()
    celulas = list(grelha.items())[:1] if seco else list(grelha.items())
    reg, max_DE, n_E_igual_L = {}, 0.0, 0
    quotas_dinamicas = {}
    for chave, cel in celulas:
        s, c = specs[cel["rb"]], cids[cel["cidade"]]
        L, P, E = {}, {}, {}
        for i, j, l in triplos:
            p = Pacote(aqs=i, aquecimento=j, arrefecimento=l)
            nome = f"{i}-{j}-{l}"
            L[nome] = avaliar_fin30(s, c, p)["fin30_m2"]
            P[nome] = avaliar_fin30(s, c, p, modo_capex="partilhado")["fin30_m2"]
            extra, _maqs = _sobreposicao_E(s, p)
            E[nome] = L[nome] + extra / s.area_util
            n_E_igual_L += extra == 0.0
            d, q = _custo_D_menos_E(s, c, p)
            max_DE = max(max_DE, abs(d) / (abs(E[nome]) * s.area_util))
            if nome == "3-3-0" or nome == "5-5-3":
                quotas_dinamicas.setdefault(chave, {})[nome] = q
        wL, vL = _argmin(L)
        wP, _ = _argmin(P)
        wE, vE = _argmin(E)
        perda = E[wL] - vE
        reg[chave] = {"vencedor_grelha": cel["vencedor"], "vencedor_L": wL,
                      "vencedor_P": wP, "vencedor_E": wE,
                      "fin30_E_do_vencedor_L": E[wL], "fin30_E_do_vencedor_E": vE,
                      "fin30_E_do_vencedor_P": E[wP],
                      "perda_L_sob_E_eur_m2": perda, "perda_P_sob_E_eur_m2": E[wP] - vE,
                      "fin30_L_do_vencedor_L": vL}
        # CN por transicao: penalizar o vencedor L numa copia tem de o trocar
        Lc = dict(L)
        Lc[wL] += PENALIDADE_CN
        reg[chave]["cn_troca"] = _argmin(Lc)[0] != wL
    dur = time.perf_counter() - t0
    n = len(celulas)
    print(f"celulas {n}, triplos {n * len(triplos)} x 3 regras, {dur:.1f} s")
    if seco:
        print("--seco: veredictos nao impressos nem escritos")
        return 0, None

    def muda(a, b, perda_campo):
        return sum(1 for r in reg.values()
                   if r[a] != r[b] and r[perda_campo] > TAU_REL * abs(r["fin30_E_do_vencedor_E"]))

    i1 = sum(r["vencedor_L"] == r["vencedor_grelha"] for r in reg.values())
    cn = sum(r["cn_troca"] for r in reg.values())
    k_LE = muda("vencedor_L", "vencedor_E", "perda_L_sob_E_eur_m2")
    k_PE = muda("vencedor_P", "vencedor_E", "perda_P_sob_E_eur_m2")
    print("=" * 88)
    print("D1 - reparticao estatica do catalogo contra a regra do equipamento (FIN30, DGEG2025)")
    print("=" * 88)
    print(f"{'celula':<16}{'grelha':>8}{'L':>8}{'P':>8}{'E':>8}{'perda L (EUR/m2)':>18}{'perda P':>10}")
    for k, r in reg.items():
        print(f"{k:<16}{r['vencedor_grelha']:>8}{r['vencedor_L']:>8}{r['vencedor_P']:>8}"
              f"{r['vencedor_E']:>8}{r['perda_L_sob_E_eur_m2']:>18.3f}{r['perda_P_sob_E_eur_m2']:>10.3f}")
    print("-" * 88)
    print(f"I1 vencedor L == grelha publicada: {i1}/{n} {'PASS' if i1 == n else 'FALHA'}")
    print(f"I2 D == E (max |D-E|/|E|): {max_DE:.3e} {'PASS' if max_DE <= TAU_REL else 'FALHA'}")
    print(f"I3 triplos com E == L exactamente (nenhuma quota em falta): {n_E_igual_L}")
    print(f"CN penalizar o vencedor L troca-o: {cn}/{n} {'PASS' if cn == n else 'FALHA'}")
    print(f"k_LE (celulas em que a regra do equipamento muda o vencedor L, com perda): {k_LE}/{n}")
    print(f"k_PE (idem, face ao modo partilhado): {k_PE}/{n}")
    valido = i1 == n and max_DE <= TAU_REL and cn == n
    if not valido:
        veredicto = "INVALIDO (identidade ou controlo negativo falhou)"
    elif k_LE >= 1:
        veredicto = f"A DECISAO DEPENDE DA REGRA DE CUSTEIO em {k_LE}/{n} celulas"
    else:
        veredicto = "A DECISAO NAO DEPENDE DA REGRA DE CUSTEIO nas 24 celulas"
    print(f"VEREDICTO: {veredicto}")
    meta = {"gerado_por": "studies/a15_expedito/d1_regra_do_equipamento.py",
            "preregisto": "PREREGISTO_D1_regra_do_equipamento_2026-09-24.md",
            "sha_grelha": SHA_GRELHA if motor == "C0" else None,
            "maquinas": {m: {f"{c}[{p}]": q for (c, p), q in l.items()} for m, l in MAQUINAS.items()},
            "quotas_do_catalogo": _quotas_do_catalogo(), "tau_rel": TAU_REL,
            "duracao_s": dur, "veredicto": veredicto}
    if motor != "C0":
        meta = {"motor": motor_a11.etiqueta(), **meta, "sha_grelha_lf": sha_grelha_lf,
                "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    dados = {"meta": meta,
             "resumo": {"I1": i1, "I2_max_rel": max_DE, "I3_triplos_E_igual_L": n_E_igual_L,
                        "CN": cn, "k_LE": k_LE, "k_PE": k_PE, "celulas": n},
             "celulas": reg, "quotas_dinamicas_exemplo": quotas_dinamicas}
    if gravar:
        caminho = ea.saida(CAMINHO_SAIDA, motor)
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        print(f"escrito: {os.path.relpath(caminho, _RAIZ)}")
    return 0, dados


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)          # obrigatorio; aborta sem ele
    seco = "--seco" in motor_a11.argv_sem_motor(argv)
    if seco:
        with motor_a11.motor(motor):
            return _executar(motor, True, False)[0]
    # 1) Regressao: em C0, o D1 tem de ser o versionado (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        codigo, d0 = _executar("C0", False, False)
    if codigo:
        return codigo
    versionado = json.load(open(CAMINHO_SAIDA, encoding="utf-8"))
    dif = ea.diferencas(d0, versionado, rel=1e-9, ignorar=("duracao_s", "I2_max_rel"))
    print(f"REGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif or d0["resumo"]["I2_max_rel"] > TAU_REL:
        print("ABORTA: o D1 versionado nao se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so' conferencia; nada gravado.")
        return 0
    # 2) Producao em C2.
    with motor_a11.motor(motor):
        codigo, _ = _executar(motor, False, True)
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
