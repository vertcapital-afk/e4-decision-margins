"""studies/a15_expedito/ponte_envolvente_a11.py - a ponte da envolvente do A15:
depois de uma medida de envolvente do catalogo do A11, muda o sistema preferivel?
(MEMORIA_Artigo15 §14, ponto 1; pre-registo PREREGISTO_ponte_envolvente_2026-12-01.md)

PORQUE FUNCIONA. O CAPEX dos sistemas escala so' com a area (Fase 0), e o custo da
envolvente e' comum aos 320 triplos; logo a envolvente so' entra na escolha de
sistemas pelas necessidades uteis. Cada configuracao de envolvente v desloca o
ponto de operacao: d_u(v) = E_u(v) / E_u(BAU) - 1, no aquecimento e no
arrefecimento (as AQS nao mudam - verifica-se). O vencedor depois de v sai exacto
da Eq. (1) do manuscrito, com os dois usos deslocados ao mesmo tempo.

O QUE MEDE, por celula, nas 392 configuracoes (7 coberturas x 8 paredes x 7 janelas):
  - d_aquecimento(v), d_arrefecimento(v), pelo motor (necessidades uteis);
  - a classe de cada uso face as margens publicadas em D (um uso de cada vez);
  - o vencedor conjunto exacto e a perda de manter o vencedor de base (EUR/m2);
  - as 19 medidas simples (um elemento mudado, os outros em BAU) ficam assinaladas.
NAO MEDE se compensa fazer a envolvente primeiro (parecer 40): isso exige o custo
e o calendario dos pacotes completos.

CONFRONTO COM O MOTOR (FIN30 dos 320 triplos com a envolvente v): BAU e as 19
medidas simples em todas as celulas, mais 4 configuracoes sorteadas por celula
(semente "2026|<celula>|ponte") - 576 estados. Compara o vencedor e as diferencas
de custo para o vencedor de base (o custo da envolvente cancela-se).

CONTROLOS NEGATIVOS (por transicao):
  CN1 identidade: em BAU, d = 0 e o vencedor e' o de base, 24/24.
  CN2 o confronto com o motor tem de acusar uma necessidade errada na forma
      fechada (a de BAU usada no lugar da de uma medida simples).
  CN3 a verificacao de que as AQS nao mudam (`aqs_que_mudam`) tem de acusar,
      e so' ela, uma AQS perturbada em 1e-6 numa copia das necessidades.

CONFIGURACAO DO MOTOR (02/12/2026; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 8; DECISOES_Artigo15 §35.13).
`--motor C0|C2` e' obrigatorio. Em C2: primeiro a regressao em C0 contra `ponte_envolvente_a11.json` (versionado),
depois a producao dentro de `motor_a11.motor("C2")` (absortancia da parede e desvao do A11 aceite), com a grelha C2
(hash e etiqueta conferidos). As necessidades por configuracao vem do motor activo, com lambda = 1.

Escreve: em C0 nada (so' conferencia; o C0 e' o versionado); em C2 `resultados/ponte_envolvente_a11_C2.json`.
Uso:  py studies\\a15_expedito\\ponte_envolvente_a11.py --motor C2 > e415_ponte_c2.tmp 2>&1
      py studies\\a15_expedito\\ponte_envolvente_a11.py --motor C2 --seco
          (uma celula, no motor pedido; so contagens e tempo, sem regressao, sem resultados e sem escrever)
"""
from __future__ import annotations

import json
import os
import random
import sys
import time
from fractions import Fraction
from itertools import product

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import regua_ocupacao_a11 as rg  # noqa: E402  (reutiliza margens, classes e custos)

p34 = rg.p34
from e4.extrapolacao import cidades  # noqa: E402
from e4.finance import avaliar_fin30  # noqa: E402
from e4.matriz_nacional import RB_SPECS  # noqa: E402
from e4.medidas import (AQS, AQUECIMENTO, ARREFECIMENTO, COBERTURA, JANELAS,  # noqa: E402
                        PAREDES, Pacote, usos_renovados)

ea = rg.ea
motor_a11 = ea.motor_a11
CAMINHO_SAIDA = os.path.join(p34.RESULTADOS, "ponte_envolvente_a11.json")
CAMINHO_SAIDA_C2 = os.path.join(p34.RESULTADOS, "ponte_envolvente_a11_C2.json")   # por extenso; conferido ao correr
PREREGISTO = "PREREGISTO_ponte_envolvente_2026-12-01.md"
N_SORTEIO = 4
TAU = 1e-9
USOS_ENV = ("aquecimento", "arrefecimento")
NOME = {"aqs": "AQS", "aquecimento": "Aquecimento", "arrefecimento": "Arrefecimento"}


def configuracoes() -> list[tuple[int, int, int]]:
    return list(product(range(len(COBERTURA)), range(len(PAREDES)), range(len(JANELAS))))


def simples(v) -> bool:
    return sum(1 for x in v if x) == 1


def necessidades(s, c, v) -> dict:
    p = Pacote(cobertura=v[0], paredes=v[1], janelas=v[2])
    u = {x.nome: x.util_kwh for x in usos_renovados(s, c, p, 1.0)}
    return {k: u[NOME[k]] for k in ("aqs", "aquecimento", "arrefecimento")}


def aqs_que_mudam(nec_por_v: dict, bau: dict) -> list:
    """Configuracoes em que a necessidade de AQS difere da de BAU (tem de ser nenhuma)."""
    return [v for v, nec in nec_por_v.items() if nec["aqs"] != bau["aqs"]]


def avaliar_celula(cel, custos, nec_por_v, nec_bau_forcada=None) -> dict:
    """Classes por uso, vencedor conjunto e perda, para cada configuracao v."""
    w = cel["vencedor"]
    area = Fraction(cel["area_util"])
    e0 = tuple(Fraction(cel[k]) for k in ("e_aqs", "e_aquecimento", "e_arrefecimento"))
    mg = rg.margens_exactas(custos, w, e0)
    saida = {}
    for v, nec in nec_por_v.items():
        if nec_bau_forcada is not None and v in nec_bau_forcada:
            nec = nec_bau_forcada[v]
        d = {u: Fraction(nec[u]) / e0[k] - 1 for k, u in enumerate(rg.USOS)}
        vals = rg.custo_em(custos, e0, d)
        x = rg.vencedor(vals)
        saida[v] = {"d_aqs": d["aqs"], "d": {u: d[u] for u in USOS_ENV},
                    "classe": {u: rg.classificar(d[u], mg[u]) for u in USOS_ENV},
                    "vencedor": x, "perda": (vals[w] - vals[x]) / area,
                    "gap": {j: (vals[j] - vals[w]) / area for j in vals}}
    return saida


def motor(s, c, v) -> dict:
    vals = {}
    for i, j, k in product(range(len(AQS)), range(len(AQUECIMENTO)), range(len(ARREFECIMENTO))):
        p = Pacote(aqs=i, aquecimento=j, arrefecimento=k, cobertura=v[0], paredes=v[1], janelas=v[2])
        vals[f"{i}-{j}-{k}"] = avaliar_fin30(s, c, p)["fin30_m2"]
    return vals


def confrontar(res_v, vals_motor, w) -> tuple[bool, float]:
    """Vencedor igual e diferencas para o vencedor de base iguais (rel. ao FIN30 de w)."""
    x_m = min(vals_motor, key=lambda x: (vals_motor[x], x))
    escala = abs(vals_motor[w])
    desvio = max(abs((vals_motor[j] - vals_motor[w]) - float(res_v["gap"][j])) / escala
                 for j in vals_motor)
    return (x_m == res_v["vencedor"] and desvio <= TAU), desvio


def _executar(motor_cfg: str, seco: bool, gravar: bool) -> tuple[int, dict | None]:
    """A ponte no motor ACTIVO (o chamador abre `motor_a11.motor(motor_cfg)`). Devolve (codigo, dados)."""
    fixadas = (ea.grelha(motor_cfg), (p34.CAMINHO_DECLIVES, p34.SHA_DECLIVES), (p34.CAMINHO_F0, p34.SHA_F0))
    mudaram = p34.entradas_que_mudaram(fixadas)
    if mudaram:
        for c, s, atual in mudaram:
            print(f"ABORTA: {c} mudou (fixado {s[:12]}, agora {atual[:12]})")
        return 1, None
    grelha = json.load(open(fixadas[0][0], encoding="utf-8"))
    motor_a11.exigir(grelha, motor_cfg, os.path.basename(fixadas[0][0]))
    declives = p34._carregar_declives(p34.EIXOS["fin30"]["campo_declive"])
    f0_tab = p34._carregar_f0(p34.EIXOS["fin30"]["campo_f0"])
    specs = {x.rb: x for x in RB_SPECS}
    cids = cidades("DGEG2025")
    confs = configuracoes()
    t0 = time.perf_counter()

    chaves = list(grelha)[:1] if seco else list(grelha)
    celulas, conf_motor, desvios, n_motor = {}, {}, [], 0
    cn2_ok = cn3_ok = True
    for chave in chaves:
        cel = grelha[chave]
        s, c = specs[cel["rb"]], cids[cel["cidade"]]
        custos = p34.custos_exactos(cel, declives, f0_tab)
        nec = {v: necessidades(s, c, v) for v in confs}
        bau = nec[(0, 0, 0)]
        for k in ("aqs", "aquecimento", "arrefecimento"):
            if abs(bau[k] - cel[f"e_{k}"]) > 1e-9 * abs(cel[f"e_{k}"]):
                print(f"ABORTA: {chave}: necessidade BAU de {k} != grelha (o motor mudou?)")
                return 1, None
        aqs_muda = aqs_que_mudam(nec, bau)
        res = avaliar_celula(cel, custos, nec)
        rnd = random.Random(f"2026|{chave}|ponte")
        compostas = [v for v in confs if v != (0, 0, 0) and not simples(v)]
        amostra = [(0, 0, 0)] + [v for v in confs if simples(v)] + rnd.sample(compostas, N_SORTEIO)
        n_motor += len(amostra)
        if seco:
            continue
        concorda = []
        for v in amostra:
            ok, dv = confrontar(res[v], motor(s, c, v), cel["vencedor"])
            desvios.append(dv)
            if not ok:
                concorda.append(list(v))
        conf_motor[chave] = {"estados": len(amostra), "falhas": concorda}
        # CN2 (uma celula): necessidade BAU no lugar da de uma medida simples
        if chave == chaves[0]:
            v_cn = next(v for v in confs if simples(v) and v[1])
            mau = avaliar_celula(cel, custos, {v_cn: nec[v_cn]}, {v_cn: bau})
            ok_cn, _ = confrontar(mau[v_cn], motor(s, c, v_cn), cel["vencedor"])
            cn2_ok = not ok_cn
            # CN3: uma AQS perturbada tem de ser apanhada pela mesma verificacao
            mexida = dict(nec)
            mexida[v_cn] = dict(nec[v_cn], aqs=nec[v_cn]["aqs"] * (1 + 1e-6))
            cn3_ok = (not aqs_que_mudam(nec, bau)) and aqs_que_mudam(mexida, bau) == [v_cn]
        trocas = [v for v in confs if res[v]["vencedor"] != cel["vencedor"]]
        venc = {}
        for v in confs:
            venc[res[v]["vencedor"]] = venc.get(res[v]["vencedor"], 0) + 1
        celulas[chave] = {
            "vencedor_base": cel["vencedor"],
            "aqs_muda_em": [list(v) for v in aqs_muda],
            "n_configuracoes": len(confs), "n_trocam": len(trocas),
            "vencedores": venc,
            "simples_que_trocam": [list(v) for v in confs if simples(v) and v in trocas],
            "configuracoes": [[*v, float(res[v]["d"]["aquecimento"]), float(res[v]["d"]["arrefecimento"]),
                               res[v]["classe"]["aquecimento"], res[v]["classe"]["arrefecimento"],
                               res[v]["vencedor"], float(res[v]["perda"])] for v in confs],
        }

    dur = time.perf_counter() - t0
    print(f"celulas: {len(chaves)}  configuracoes por celula: {len(confs)}  "
          f"estados para o motor: {n_motor}  ({dur:.1f} s)")
    if seco:
        print("--seco: resultados nao impressos nem escritos")
        return 0, None

    cn1 = all(celulas[k]["configuracoes"][0][7] == celulas[k]["vencedor_base"]
              and celulas[k]["configuracoes"][0][3] == 0.0 for k in celulas)
    aqs_fixa = all(not r["aqs_muda_em"] for r in celulas.values())
    falhas = {k: r["falhas"] for k, r in conf_motor.items() if r["falhas"]}
    valido = cn1 and cn2_ok and cn3_ok and aqs_fixa and not falhas
    tot_trocam = sum(r["n_trocam"] for r in celulas.values())
    print("=" * 88)
    print("Ponte da envolvente do A15 - 392 configuracoes x 24 celulas, FIN30, DGEG2025")
    print("=" * 88)
    for k, r in celulas.items():
        print(f"  {k:15s} base {r['vencedor_base']}  trocam {r['n_trocam']:3d}/392  "
              f"simples que trocam {len(r['simples_que_trocam'])}  vencedores {r['vencedores']}")
    print(f"  total: {tot_trocam}/{392 * len(celulas)} configuracoes trocam o sistema")
    print(f"  motor: {sum(r['estados'] for r in conf_motor.values())} estados, desvio max "
          f"{max(desvios):.2e}, falhas {falhas}")
    print(f"  CN1 identidade: {cn1} | CN2 motor ve necessidade errada: {cn2_ok} | "
          f"CN3: {cn3_ok} | AQS fixa nas 392: {aqs_fixa}")
    print(f"VALIDO: {valido}")
    if not valido:
        return 1, None
    meta = {"gerado_por": "studies/a15_expedito/ponte_envolvente_a11.py",
            "preregisto": PREREGISTO, "eixo": "fin30", "clima": "DGEG2025",
            "entradas": [{"caminho": c.replace("\\", "/"), "sha256_lf": s} for c, s in fixadas],
            "colunas_configuracoes": ["cobertura", "paredes", "janelas",
                                      "d_aquecimento", "d_arrefecimento",
                                      "classe_aquecimento", "classe_arrefecimento",
                                      "vencedor_conjunto", "perda_eur_m2"],
            "tau_motor": TAU, "n_sorteio_motor": N_SORTEIO}
    if motor_cfg != "C0":
        meta = {"motor": motor_a11.etiqueta(), **meta,
                "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    dados = {"meta": meta, "total_trocam": tot_trocam,
             "confronto_motor": {"estados": sum(r["estados"] for r in conf_motor.values()),
                                 "desvio_rel_max": max(desvios), "falhas": falhas},
             "controlos_negativos": {"CN1": cn1, "CN2": cn2_ok, "CN3": cn3_ok, "aqs_fixa": aqs_fixa},
             "celulas": celulas}
    if gravar:
        caminho = ea.saida(CAMINHO_SAIDA, motor_cfg)
        assert motor_cfg != "C2" or os.path.abspath(caminho) == os.path.abspath(CAMINHO_SAIDA_C2), caminho
        with open(caminho, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        print(f"escrito: {caminho}")
    return 0, dados


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    motor_cfg = motor_a11.motor_do_argv(argv)      # obrigatorio (DECISOES §35.13); aborta sem ele
    if "--seco" in motor_a11.argv_sem_motor(argv):
        with motor_a11.motor(motor_cfg):
            return _executar(motor_cfg, True, False)[0]
    # 1) Regressao: em C0, a ponte tem de ser a versionada (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        codigo, d0 = _executar("C0", False, False)
    if codigo:
        return codigo
    versionado = json.load(open(CAMINHO_SAIDA, encoding="utf-8"))
    # `desvio_rel_max` do confronto com o motor e' ruido de ambiente; o resto compara-se a 1e-12.
    dif = ea.diferencas(d0, versionado, rel=1e-12, ignorar=("desvio_rel_max",))
    print(f"\nREGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif:
        print("ABORTA: a ponte versionada nao se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor_cfg == "C0":
        print("--motor C0: so' conferencia; nada gravado.")
        return 0
    # 2) Producao em C2.
    with motor_a11.motor(motor_cfg):
        codigo, _ = _executar(motor_cfg, False, True)
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
