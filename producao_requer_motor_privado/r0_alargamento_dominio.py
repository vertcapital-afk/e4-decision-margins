"""studies/a15_expedito/r0_alargamento_dominio.py - R0-D: o comparador R0 alargado
ao dominio publicado das margens (A15, DECISOES_Artigo15 §35.3).

PORQUE EXISTE. O R0 de 23/09 amostrou o motor em r em [0,40; 2,60] (d de -60 % a
+160 %). As margens publicam-se em d em (-1, +3], isto e', r em (0; 4] (§34 (a)).
O B2 do R0 testou os dois lados de cada margem finita, mas o interior entre -60 %
e as 39 margens negativas fora da faixa, e os sentidos censurados acima de +160 %,
ficaram sem amostra do motor. Este ensaio amostra essa diferenca.

O QUE REUTILIZA, SEM COPIA. Importa do `r0_ensaio_motor.py` o oraculo (`_motor`),
a regra de permanencia (`_dentro`), o juiz (`_julgar`, TAU_REL), a guarda de
independencia, os hashes das entradas e o alargamento do controlo negativo
(DESLOC_CN). A guarda corre sobre os DOIS ficheiros antes de qualquer avaliacao.

BLOCOS (pre-registo `PREREGISTO_R0_alargamento_dominio_2026-12-01.md`):
  B0  identidade em r = 1 (24 estados).
  B4  por celula e uso, 20 sorteios uniformes de r em (0; 0,40).
  B5  por celula e uso, 20 sorteios uniformes de r em (2,60; 4,00) e r = 4,00.
  CN  os estados de B4 e B5 julgados com as margens alargadas 30 % TEM de dar
      falsos seguros (sem avaliacoes novas do motor).
Semente por celula, uso e faixa: "2026|<celula>|<uso>|<faixa>" - nao depende
da ordem das celulas.

Escreve APENAS studies/a15_expedito/resultados/r0_alargamento_dominio.json.
Uso:  py studies\\a15_expedito\\r0_alargamento_dominio.py > e412_r0d.tmp 2>&1
      py studies\\a15_expedito\\r0_alargamento_dominio.py --seco
          (uma celula; so contagens e tempo, sem veredictos e sem escrever)
"""
from __future__ import annotations

import json
import os
import random
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_AQUI = os.path.dirname(os.path.abspath(__file__))
if _AQUI not in sys.path:
    sys.path.insert(0, _AQUI)

import r0_ensaio_motor as r0  # noqa: E402  (insere src/ no sys.path)

CAMINHO_SAIDA = os.path.join(r0.RESULTADOS, "r0_alargamento_dominio.json")
CAMINHO_SAIDA_C2 = os.path.join(r0.RESULTADOS, "r0_alargamento_dominio_C2.json")   # por extenso; conferido ao correr
PREREGISTO = "PREREGISTO_R0_alargamento_dominio_2026-12-01.md"

SEMENTE = 2026
N_POR_FAIXA = 20
FAIXA_BAIXA = (0.0, 0.40)     # aberta nos dois extremos
FAIXA_ALTA = (2.60, 4.00)     # aberta; o extremo r = 4,00 entra a parte
R_EXTREMO = 4.00              # d = +3, incluido em D = (-1, +3]


def estados_de(celula: str, uso: str) -> list[tuple[str, float]]:
    """[(bloco, r)] de uma celula e um uso: 20 em B4, 20 em B5 e o extremo."""
    saida = []
    for bloco, (lo, hi) in (("B4", FAIXA_BAIXA), ("B5", FAIXA_ALTA)):
        rnd = random.Random(f"{SEMENTE}|{celula}|{uso}|{bloco}")
        k = 0
        while k < N_POR_FAIXA:
            r = rnd.uniform(lo, hi)
            if lo < r < hi:                  # extremos abertos
                saida.append((bloco, r))
                k += 1
    saida.append(("B5", R_EXTREMO))
    return saida


def _executar(motor: str, seco: bool, gravar: bool) -> tuple[int, dict | None]:
    """O ensaio no motor ACTIVO (o chamador abre `r0.motor_a11.motor(motor)`). Devolve (codigo, dados)."""
    r0._guarda_independencia(os.path.join(_AQUI, "r0_ensaio_motor.py"))
    r0._guarda_independencia(os.path.abspath(__file__))
    cam_g, sha_g, cam_m, sha_m = r0.entradas(motor)
    grelha = json.load(open(cam_g, encoding="utf-8"))
    margens = json.load(open(cam_m, encoding="utf-8"))["celulas"]
    specs = {s.rb: s for s in r0._RB_LISTA}
    cids = r0.cidades("DGEG2025")

    t0 = time.perf_counter()
    registos = {"B0": [], "B4": [], "B5": [], "CN": []}
    celulas = list(grelha.items())[:1] if seco else list(grelha.items())
    for chave, cel in celulas:
        s, c, w = specs[cel["rb"]], cids[cel["cidade"]], cel["vencedor"]
        mu = margens[chave]["margens_por_uso"]
        vals = r0._motor(s, c, {})
        registos["B0"].append({"celula": chave, **r0._julgar(vals, w, True)})
        for uso in r0.USOS:
            par = mu[uso]
            for bloco, r in estados_de(chave, uso):
                vals = r0._motor(s, c, {uso: r})
                j = r0._julgar(vals, w, r0._dentro(par, r))
                registos[bloco].append({"celula": chave, "uso": uso, "r": r, **j})
                jc = r0._julgar(vals, w, r0._dentro(par, r, r0.DESLOC_CN))
                registos["CN"].append({"celula": chave, "uso": uso, "bloco": bloco,
                                       "r": r, **jc})

    dur = time.perf_counter() - t0
    n = {k: len(v) for k, v in registos.items()}
    print(f"estados avaliados: {n}  ({n['B0'] + n['B4'] + n['B5']} pelo motor, {dur:.1f} s)")
    if seco:
        print("--seco: veredictos nao impressos nem escritos")
        return 0, None

    def conta(bloco, tipo):
        return sum(1 for x in registos[bloco] if x["tipo"] == tipo)

    resumo = {b: {"estados": n[b], "falso_seguro": conta(b, "falso_seguro"),
                  "falso_alarme": conta(b, "falso_alarme"),
                  "perda_max_eur_m2": max([x["perda_eur_m2"] for x in registos[b]
                                           if x["tipo"] == "falso_seguro"], default=0.0)}
              for b in registos}
    print("=" * 88)
    print("R0-D - margens por uso contra o motor, fora da faixa do B1 (FIN30, DGEG2025)")
    print("=" * 88)
    for b, rs in resumo.items():
        print(f"  {b}: {rs}")
    for b in ("B0", "B4", "B5"):
        for x in [x for x in registos[b] if x["tipo"] != "ok"][:8]:
            print(f"    {b} {x}")

    ok_b0 = resumo["B0"]["falso_seguro"] == 0
    cn_ve = resumo["CN"]["falso_seguro"] > 0
    refuta = resumo["B4"]["falso_seguro"] + resumo["B5"]["falso_seguro"]
    exacto = refuta + resumo["B4"]["falso_alarme"] + resumo["B5"]["falso_alarme"]
    print("-" * 88)
    print(f"B0 identidade em r=1: {'PASS' if ok_b0 else 'FALHA'}")
    print(f"CN (margens +30% tem de dar falsos seguros): {'PASS' if cn_ve else 'FALHA - o ensaio e cego'}")
    if not (ok_b0 and cn_ve):
        veredicto = "INVALIDO (identidade ou controlo negativo falhou)"
    elif refuta:
        veredicto = f"REFUTADA a garantia fora da faixa do B1 ({refuta} falsos seguros)"
    elif exacto:
        veredicto = "SEGURA mas NAO EXACTA fora da faixa do B1 (so falsos alarmes)"
    else:
        veredicto = "EXACTA E SEGURA em D, contra o motor"
    print(f"VEREDICTO: {veredicto}")

    meta = {"gerado_por": "studies/a15_expedito/r0_alargamento_dominio.py",
            "preregisto": PREREGISTO,
            "sha_grelha_lf": sha_g, "sha_margens_lf": sha_m,
            "faixa_baixa": FAIXA_BAIXA, "faixa_alta": FAIXA_ALTA,
            "r_extremo": R_EXTREMO, "n_por_faixa": N_POR_FAIXA,
            "semente": SEMENTE, "tau_rel": r0.TAU_REL,
            "desloc_cn": r0.DESLOC_CN, "duracao_s": dur,
            "veredicto": veredicto}
    if motor != "C0":
        meta = {"motor": r0.motor_a11.etiqueta(), **meta, "grelha": cam_g.replace(os.sep, "/"),
                "margens": cam_m.replace(os.sep, "/"),
                "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    dados = {"meta": meta, "resumo": resumo, "registos": registos}
    if gravar:
        caminho = r0.ea.saida(CAMINHO_SAIDA, motor)
        assert motor != "C2" or os.path.abspath(caminho) == os.path.abspath(CAMINHO_SAIDA_C2), caminho
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        print(f"escrito: {os.path.relpath(os.path.abspath(caminho), r0._RAIZ)}")
    return 0, dados


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = r0.motor_a11.motor_do_argv(argv)       # obrigatorio (02/12/2026, DECISOES §35.13)
    seco = "--seco" in r0.motor_a11.argv_sem_motor(argv)
    if seco:
        with r0.motor_a11.motor(motor):
            return _executar(motor, True, False)[0]
    # 1) Regressao: em C0, o R0-D tem de ser o versionado (PREREGISTO_migracao_C2 §5, regra 3).
    with r0.motor_a11.motor("C0"):
        codigo, d0 = _executar("C0", False, False)
    if codigo:
        return codigo
    versionado = json.load(open(CAMINHO_SAIDA, encoding="utf-8"))
    dif = r0.ea.diferencas(d0, versionado, rel=1e-12, ignorar=("duracao_s",))
    print(f"REGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif:
        print("ABORTA: o R0-D versionado nao se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so' conferencia; nada gravado.")
        return 0
    with r0.motor_a11.motor(motor):
        codigo, _ = _executar(motor, False, True)
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
