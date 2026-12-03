"""studies/a15_expedito/regua_ocupacao_a11.py - a regua das margens do A15 contra a
ocupacao real do A11 (MEMORIA_Artigo15 §14, ponto 1; DECISOES_Artigo15 §35 (a)).

O QUE MEDE. Para cada uma das 24 celulas e cada uso (AQS, aquecimento,
arrefecimento), o deslocamento que a ocupacao empirica do A11 impoe a necessidade
util, d_u = lambda_u - 1 (o motor multiplica a necessidade util por lambda), e
onde ele cai face as margens bilaterais publicadas em D = (-1, +3]:
  - 'dentro'  : o vencedor de base mantem-se com esse uso perturbado sozinho;
  - 'cruza'   : o deslocamento passa a margem desse lado (o rival que vence e a
                perda de manter o vencedor de base ficam registados);
  - 'empata'  : cai exactamente na margem.
E o efeito CONJUNTO dos tres usos ao mesmo tempo (fora da garantia das margens,
que e' de um uso de cada vez), calculado de forma exacta pela Eq. (1) e
confrontado com o motor numa avaliacao por celula.

FONTE DA OCUPACAO. `e4.medidas.LAMBDA_EMPIRICO` (ICESD 2020, por arquetipo, zona
e uso) - a ocupacao empirica das Tabelas 6b e S2 do A11. Os valores usados ficam
copiados no JSON. O arrefecimento esta' marcado PROVISORIO no proprio motor.
Substitui o esboco do §14 com lambda de aquecimento 0,120 uniforme.

ARITMETICA. Exacta (Fraction) sobre os float que a cadeia le; entradas fixadas
por hash (as mesmas do §34.1: grelha, declives, F0 da geracao 01b4431); eixo
FIN30; envolvente, STPV e iluminacao em BAU.

CONTROLOS NEGATIVOS (por transicao):
  CN1 identidade: lambda = 1 em todos os usos -> nenhum 'cruza', vencedor conjunto
      igual ao de base nas 24.
  CN2 um deslocamento posto 1e-6 alem da margem negativa do aquecimento de
      RB1|Coimbra tem de passar a 'cruza'.
  CN3 o confronto com o motor tem de acusar um lambda errado na forma fechada
      (aquecimento de RB1|Coimbra a 1,0 em vez do empirico).

CONFIGURACAO DO MOTOR (02/12/2026; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 7; DECISOES_Artigo15 §35.13).
`--motor C0|C2` e' obrigatorio. Em C2: primeiro a regressao em C0 contra `regua_ocupacao_a11.json` (versionado),
depois a producao dentro de `motor_a11.motor("C2")`, com a grelha C2 (hash e etiqueta conferidos) e os lambda que a
sobreposicao poe em `medidas.LAMBDA_EMPIRICO` (regra (d) do A11: lambda_C2 = lambda_C0 x N_C0 / N_C2).

Escreve: em C0 nada (so' conferencia; o C0 e' o versionado); em C2 `resultados/regua_ocupacao_a11_C2.json`.
Uso:  py studies\\a15_expedito\\regua_ocupacao_a11.py --motor C2 > e415_regua_c2.tmp 2>&1
"""
from __future__ import annotations

import json
import os
import sys
from fractions import Fraction
from itertools import product

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contar_empates_saturacoes_24celulas as p34  # noqa: E402  (insere src/)

from e4.extrapolacao import cidades  # noqa: E402
from e4.finance import avaliar_fin30  # noqa: E402
from e4.matriz_nacional import RB_SPECS  # noqa: E402
from e4 import medidas  # noqa: E402  (LAMBDA_EMPIRICO lido pelo modulo, na hora: em C2 e' a tabela recalculada)
from e4.medidas import AQS, AQUECIMENTO, ARREFECIMENTO, Pacote  # noqa: E402
import entradas_a15 as ea  # noqa: E402  (configuracao do motor; grelha por configuracao)
motor_a11 = ea.motor_a11

CAMINHO_SAIDA = os.path.join(p34.RESULTADOS, "regua_ocupacao_a11.json")
CAMINHO_SAIDA_C2 = os.path.join(p34.RESULTADOS, "regua_ocupacao_a11_C2.json")   # por extenso; conferido ao correr
USOS = p34.USOS
NOME_LAMBDA = {"aqs": "AQS", "aquecimento": "Aquecimento", "arrefecimento": "Arrefecimento"}
D_INF, D_SUP = Fraction(-1), Fraction(3)
TAU_MOTOR = 1e-9


def margens_exactas(custos: dict, w: str, e0: tuple) -> dict:
    """{uso: {neg, rival_neg, pos, rival_pos}} em D, Eq. (5); None = censurado."""
    v_w, b_w = custos[w]
    saida = {}
    for k, u in enumerate(USOS):
        neg = pos = None
        r_neg = r_pos = None
        for j in sorted(custos):
            if j == w:
                continue
            v_j, b_j = custos[j]
            alfa = v_j - v_w
            if alfa <= 0:
                raise SystemExit(f"ABORTA: empate ou vencedor errado ({w} contra {j})")
            beta = (b_j[k] - b_w[k]) * e0[k]
            if beta == 0:
                continue
            dj = -alfa / beta
            if beta > 0 and (neg is None or dj > neg):
                neg, r_neg = dj, j
            if beta < 0 and (pos is None or dj < pos):
                pos, r_pos = dj, j
        if neg is not None and not neg > D_INF:
            neg = r_neg = None
        if pos is not None and not pos <= D_SUP:
            pos = r_pos = None
        saida[u] = {"neg": neg, "rival_neg": r_neg, "pos": pos, "rival_pos": r_pos}
    return saida


def custo_em(custos: dict, e0: tuple, desloc: dict) -> dict:
    """V_x com E_u = E0_u (1 + d_u), exacto, para os 320 triplos."""
    return {x: v + sum(b[k] * desloc.get(u, 0) * e0[k] for k, u in enumerate(USOS))
            for x, (v, b) in custos.items()}


def vencedor(v: dict) -> str:
    return min(v, key=lambda x: (v[x], x))       # empate: menor triplo (caso publico)


def classificar(d: Fraction, m: dict) -> str:
    if d < 0 and m["neg"] is not None:
        return "cruza" if d < m["neg"] else ("empata" if d == m["neg"] else "dentro")
    if d > 0 and m["pos"] is not None:
        return "cruza" if d > m["pos"] else ("empata" if d == m["pos"] else "dentro")
    return "dentro"


def regua(grelha, custos_por_celula, lambdas) -> dict:
    celulas = {}
    for chave, cel in grelha.items():
        custos = custos_por_celula[chave]
        w = cel["vencedor"]
        area = Fraction(cel["area_util"])
        e0 = tuple(Fraction(cel[k]) for k in ("e_aqs", "e_aquecimento", "e_arrefecimento"))
        if vencedor(custos) != w:
            raise SystemExit(f"ABORTA: {chave}: vencedor da forma fechada != grelha")
        mg = margens_exactas(custos, w, e0)
        lam = lambdas[chave]
        por_uso = {}
        for u in USOS:
            d = Fraction(lam[u]) - 1
            m = mg[u]
            classe = classificar(d, m)
            v1 = custo_em(custos, e0, {u: d})
            x1 = vencedor(v1)
            lado = m["neg"] if d < 0 else m["pos"]
            por_uso[u] = {
                "lambda": lam[u], "d": float(d),
                "margem_neg": None if m["neg"] is None else float(m["neg"]),
                "rival_neg": m["rival_neg"],
                "margem_pos": None if m["pos"] is None else float(m["pos"]),
                "rival_pos": m["rival_pos"],
                "classe": classe,
                "fracao_da_margem": None if (lado is None or d == 0) else float(d / lado),
                "vencedor_so_este_uso": x1,
                "perda_so_este_uso_eur_m2": float((v1[w] - v1[x1]) / area),
            }
        vj = custo_em(custos, e0, {u: Fraction(lam[u]) - 1 for u in USOS})
        xj = vencedor(vj)
        celulas[chave] = {"vencedor_base": w, "por_uso": por_uso,
                          "conjunto": {"vencedor": xj,
                                       "fin30_vencedor_base_m2": float(vj[w] / area),
                                       "perda_eur_m2": float((vj[w] - vj[xj]) / area)}}
    return celulas


def motor_conjunto(chave: str, cel: dict, lam: dict) -> dict:
    """Uma avaliacao do motor por celula: os 320 triplos com o lambda dos tres usos."""
    s = {x.rb: x for x in RB_SPECS}[cel["rb"]]
    c = cidades("DGEG2025")[cel["cidade"]]
    lam_motor = {NOME_LAMBDA[u]: lam[u] for u in USOS}
    vals = {}
    for i, j, k in product(range(len(AQS)), range(len(AQUECIMENTO)), range(len(ARREFECIMENTO))):
        p = Pacote(aqs=i, aquecimento=j, arrefecimento=k)
        vals[f"{i}-{j}-{k}"] = avaliar_fin30(s, c, p, lambda_occ=lam_motor)["fin30_m2"]
    return vals


def confrontar(celulas: dict, motor: dict) -> dict:
    """Vencedor conjunto e FIN30 do vencedor de base: forma fechada contra o motor."""
    desvios, trocas = {}, []
    for chave, r in celulas.items():
        vals = motor[chave]
        x_m = min(vals, key=lambda x: (vals[x], x))
        f_m = vals[r["vencedor_base"]]
        f_f = r["conjunto"]["fin30_vencedor_base_m2"]
        desvios[chave] = abs(f_m - f_f) / abs(f_m)
        if x_m != r["conjunto"]["vencedor"]:
            trocas.append(chave)
    return {"desvio_rel_max": max(desvios.values()), "vencedores_diferentes": trocas,
            "concorda": max(desvios.values()) <= TAU_MOTOR and not trocas}


def _executar(motor: str, gravar: bool) -> tuple[int, dict | None]:
    """A regua no motor ACTIVO (o chamador abre `motor_a11.motor(motor)`). Devolve (codigo, dados)."""
    fixadas = (ea.grelha(motor), (p34.CAMINHO_DECLIVES, p34.SHA_DECLIVES), (p34.CAMINHO_F0, p34.SHA_F0))
    mudaram = p34.entradas_que_mudaram(fixadas)
    if mudaram:
        for c, s, atual in mudaram:
            print(f"ABORTA: {c} mudou (fixado {s[:12]}, agora {atual[:12]})")
        return 1, None
    grelha = json.load(open(fixadas[0][0], encoding="utf-8"))
    motor_a11.exigir(grelha, motor, os.path.basename(fixadas[0][0]))
    declives = p34._carregar_declives(p34.EIXOS["fin30"]["campo_declive"])
    f0_tab = p34._carregar_f0(p34.EIXOS["fin30"]["campo_f0"])
    custos = {k: p34.custos_exactos(cel, declives, f0_tab) for k, cel in grelha.items()}
    lambdas = {k: {u: medidas.LAMBDA_EMPIRICO[cel["rb"]][cel["cidade"]][NOME_LAMBDA[u]] for u in USOS}
               for k, cel in grelha.items()}

    celulas = regua(grelha, custos, lambdas)
    motor_cel = {k: motor_conjunto(k, grelha[k], lambdas[k]) for k in grelha}
    conf = confrontar(celulas, motor_cel)

    # ---- controlos negativos ------------------------------------------------
    um = {k: {u: 1.0 for u in USOS} for k in grelha}
    c1 = regua(grelha, custos, um)
    cn1 = (sum(r["por_uso"][u]["classe"] == "cruza" for r in c1.values() for u in USOS) == 0
           and all(r["conjunto"]["vencedor"] == r["vencedor_base"] for r in c1.values()))
    alvo = "RB1|Coimbra"
    cel_a = grelha[alvo]
    e0_a = tuple(Fraction(cel_a[k]) for k in ("e_aqs", "e_aquecimento", "e_arrefecimento"))
    m_a = margens_exactas(custos[alvo], cel_a["vencedor"], e0_a)["aquecimento"]
    antes = classificar(m_a["neg"] + Fraction(1, 10**6), m_a)
    depois = classificar(m_a["neg"] - Fraction(1, 10**6), m_a)
    cn2 = antes == "dentro" and depois == "cruza"
    lam_err = {k: dict(v) for k, v in lambdas.items()}
    lam_err[alvo]["aquecimento"] = 1.0
    c3 = regua({alvo: cel_a}, {alvo: custos[alvo]}, lam_err)
    cn3 = not confrontar(c3, {alvo: motor_cel[alvo]})["concorda"]

    tot = {u: {cl: sum(r["por_uso"][u]["classe"] == cl for r in celulas.values())
               for cl in ("dentro", "cruza", "empata")} for u in USOS}
    conj = [k for k, r in celulas.items() if r["conjunto"]["vencedor"] != r["vencedor_base"]]

    print("=" * 88)
    print(f"Regua do A15 - ocupacao empirica do A11 (ICESD 2020) contra as margens, FIN30, motor {motor}")
    print("=" * 88)
    for u in USOS:
        print(f"  {u:14s} {tot[u]}")
    for k, r in celulas.items():
        for u in USOS:
            x = r["por_uso"][u]
            if x["classe"] != "dentro":
                print(f"    {k:15s} {u:13s} d={x['d']:+.4f} classe={x['classe']} -> "
                      f"{x['vencedor_so_este_uso']} perda={x['perda_so_este_uso_eur_m2']:.2f}")
    print(f"  conjunto (tres usos): {len(conj)}/24 trocam: {conj}")
    print(f"  motor: {conf}")
    print(f"  CN1 identidade: {'PASS' if cn1 else 'FALHA'} | CN2 margem: "
          f"{'PASS' if cn2 else 'FALHA'} | CN3 motor ve lambda errado: {'PASS' if cn3 else 'FALHA'}")
    valido = cn1 and cn2 and cn3 and conf["concorda"]
    print(f"VALIDO: {valido}")
    if not valido:
        return 1, None

    meta = {"gerado_por": "studies/a15_expedito/regua_ocupacao_a11.py",
            "decisao": "MEMORIA_Artigo15 §14.1; DECISOES_Artigo15 §35 (a)",
            "eixo": "fin30", "dominio_d": "(-1, +3]",
            "entradas": [{"caminho": c.replace("\\", "/"),
                          "sha256_lf": s} for c, s in fixadas],
            "ocupacao": "e4.medidas.LAMBDA_EMPIRICO (ICESD 2020); arrefecimento PROVISORIO no motor",
            "aritmetica": "Fraction exacta sobre os float lidos; motor so no confronto",
            "tau_motor": TAU_MOTOR}
    if motor != "C0":
        meta = {"motor": motor_a11.etiqueta(), **meta,
                "ocupacao": ("e4.medidas.LAMBDA_EMPIRICO dentro de motor_a11.motor('C2'): a tabela recalculada pela "
                             "regra (d) do A11, lambda_C2 = lambda_C0 x N_C0 / N_C2; ICESD 2020; arrefecimento "
                             "PROVISORIO no motor"),
                "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    dados = {"meta": meta, "totais_por_uso": tot, "conjunto_trocam": conj, "confronto_motor": conf,
             "controlos_negativos": {"CN1": cn1, "CN2": cn2, "CN3": cn3}, "celulas": celulas}
    if gravar:
        caminho = ea.saida(CAMINHO_SAIDA, motor)
        assert motor != "C2" or os.path.abspath(caminho) == os.path.abspath(CAMINHO_SAIDA_C2), caminho
        with open(caminho, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        print(f"escrito: {caminho}")
    return 0, dados


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)          # obrigatorio (DECISOES §35.13); aborta sem ele
    # 1) Regressao: em C0, a regua tem de ser a versionada (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        codigo, d0 = _executar("C0", False)
    if codigo:
        return codigo
    versionado = json.load(open(CAMINHO_SAIDA, encoding="utf-8"))
    # `desvio_rel_max` do confronto com o motor e' ruido de ambiente (4,5e-16 no versionado; 5,9e-16 na VM, 02/12).
    dif = ea.diferencas(d0, versionado, rel=1e-12, ignorar=("desvio_rel_max",))
    print(f"\nREGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif:
        print("ABORTA: a regua versionada nao se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so' conferencia; nada gravado.")
        return 0
    # 2) Producao em C2.
    with motor_a11.motor(motor):
        codigo, _ = _executar(motor, True)
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
