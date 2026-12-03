"""studies/a15_expedito/r0_ensaio_motor.py — ensaio R0: as margens por uso
final contra a avaliacao DIRECTA pelo motor (divida 18; DECISOES_Artigo15 §23;
pre-registo PREREGISTO_R0_margens_contra_motor_2026-09-23.md).

⛔ PORQUE EXISTE. O `verificar_margens_por_uso.py` decide o vencedor «real» com
um argmin sobre os MESMOS declives que produzem a previsao — verifica a algebra,
nao a fidelidade da representacao ao motor (§23.1). Aqui o vencedor de cada
estado sai do motor congelado: `finance.avaliar_fin30` sobre os 320 triplos,
com a necessidade util do uso perturbado escalada por `lambda_occ[uso] = r`.

⛔ INDEPENDENCIA, verificada por guarda (`_guarda_independencia`): este ficheiro
nao importa `grelha_expedito`, nem le declives, `f0_tab` ou qualquer tabela da
camada das margens. Da camada das margens le APENAS o objecto em teste — os
limiares `margens_por_uso` de `robustez_migracao_metodo.json` — e da grelha
apenas a identidade da celula (rb, cidade, vencedor de base).

BLOCOS (todos declarados no pre-registo, antes de correr):
  B0  identidade: em r = 1 o motor devolve o vencedor de base (24/24).
  B1  sorteios: 24 celulas x 3 usos x 40 r em [0,40; 2,60], semente 2026 —
      os mesmos estados do `verificar_margens_por_uso.py`, agora com o motor.
  B2  bicondicional: cada limiar finito, r = 1 + d(1 -/+ 1e-4).
  B3  perturbacao conjunta (exploratorio, NAO refuta): r_u sorteado DENTRO do
      intervalo de cada uso, os tres ao mesmo tempo.
  CN  controlo negativo: limiares alargados 30% TEM de produzir falsos seguros.

Metrica: falso seguro = a margem declara permanencia e o motor encontra um
triplo estritamente melhor (V_alt < V_w - TAU_REL*|V_w|); perda = V_w - V_melhor,
em EUR/m2. Falso alarme = a margem preve troca e o motor mantem o vencedor.

Escreve APENAS studies/a15_expedito/resultados/r0_ensaio_motor.json.
Uso:  py studies\\a15_expedito\\r0_ensaio_motor.py > r0.tmp 2>&1
      py studies\\a15_expedito\\r0_ensaio_motor.py --seco   (uma celula; so contagens e tempo, sem veredictos)
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import random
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

from e4.extrapolacao import cidades  # noqa: E402
from e4.finance import avaliar_fin30  # noqa: E402
from e4.matriz_nacional import RB_SPECS as _RB_LISTA  # noqa: E402
from e4.medidas import AQS, AQUECIMENTO, ARREFECIMENTO, Pacote  # noqa: E402

if _AQUI not in sys.path:
    sys.path.insert(0, _AQUI)
import entradas_a15 as ea  # noqa: E402  (configuracao do motor; nao toca na camada das margens)
motor_a11 = ea.motor_a11

RESULTADOS = os.path.join(_RAIZ, "studies", "a15_expedito", "resultados")
CAMINHO_GRELHA = os.path.join(RESULTADOS, "grelha_expedito.json")
CAMINHO_MARGENS = os.path.join(RESULTADOS, "robustez_migracao_metodo.json")
CAMINHO_SAIDA = os.path.join(RESULTADOS, "r0_ensaio_motor.json")
CAMINHO_SAIDA_C2 = os.path.join(RESULTADOS, "r0_ensaio_motor_C2.json")   # declarado por extenso; conferido ao correr

# Hashes das entradas, fixados no pre-registo. Se nao baterem, aborta.
SHA_GRELHA = "b5b34a0800deed6ded1ced1b61387e5307332b6f5026cdb6245bbb096507aa29"
SHA_MARGENS = "b619cefc358f05aee93e1466ab118a8c30b9e26cb1c03888990bc1741fb8478b"
# 25/09/2026 - hashes com fins de linha normalizados (CRLF->LF): o checkout
# (`* text=auto`) muda os bytes dos .json e o hash dos bytes crus deixava de
# bater num clone limpo (achado da auditoria externa de 25/09, E2). As
# constantes SHA_* sem sufixo sao os bytes da arvore do decisor a data do
# pre-registo (so registo, gravadas no JSON de saida); a verificacao usa as _LF.
SHA_GRELHA_LF = "9b55d89a863d867fa8b4839682cceaa0428961c9bf50b77eb7918a900168dd36"
SHA_MARGENS_LF = "b619cefc358f05aee93e1466ab118a8c30b9e26cb1c03888990bc1741fb8478b"

USOS = {"aqs": "AQS", "aquecimento": "Aquecimento", "arrefecimento": "Arrefecimento"}
LAM_BASE = {"AQS": 1.0, "Aquecimento": 1.0, "Arrefecimento": 1.0,
            "Ventilacao": 1.0, "Iluminacao": 1.0}
N_SORTEIOS = 40
FAIXA = (0.40, 2.60)
SEMENTE = 2026
EPS_BIC = 1e-4
DESLOC_CN = 0.30
N_CONJUNTOS = 40
TAU_REL = 1e-9

_PROIBIDOS = ("grelha_expedito", "_carregar_declives", "_carregar_f0", "declives",
              "f0_tab", "coeficientes_expedito", "b_fin30")


def _guarda_independencia(caminho: str = __file__) -> None:
    """Falha se o codigo deste ficheiro importar ou nomear a camada das margens
    (as strings de documentacao e a tupla _PROIBIDOS nao contam)."""
    arv = ast.parse(open(os.path.abspath(caminho), encoding="utf-8").read())
    for no in ast.walk(arv):
        if isinstance(no, (ast.Import, ast.ImportFrom)):
            mod = getattr(no, "module", None) or ""
            nomes = [a.name for a in no.names]
            if any(p in mod or any(p in n for n in nomes) for p in _PROIBIDOS):
                raise SystemExit(f"FALHA de independencia: import de {mod or nomes}")
        if isinstance(no, ast.Name) and no.id in _PROIBIDOS:
            raise SystemExit(f"FALHA de independencia: nome {no.id}")


def _sha(caminho: str) -> str:
    """SHA-256 do conteudo com CRLF normalizado para LF."""
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def _lam(uso_fator: dict) -> dict:
    lam = dict(LAM_BASE)
    for u, r in uso_fator.items():
        lam[USOS[u]] = r
    return lam


def _motor(s, c, uso_fator: dict) -> list[tuple[float, str]]:
    """(FIN30/m2, 'i-j-l') para os 320 triplos, pelo motor, ordenados."""
    lam = _lam(uso_fator)
    vals = []
    for i, j, l in product(range(len(AQS)), range(len(AQUECIMENTO)), range(len(ARREFECIMENTO))):
        p = Pacote(aqs=i, aquecimento=j, arrefecimento=l)
        vals.append((avaliar_fin30(s, c, p, lambda_occ=lam)["fin30_m2"], f"{i}-{j}-{l}"))
    vals.sort()
    return vals


def _dentro(par, r: float, alarga: float = 0.0) -> bool:
    """A margem declara permanencia em r? Intervalo aberto (1+neg, 1+pos)."""
    if par is None:
        return True
    neg, pos = par.get("neg"), par.get("pos")
    if neg is not None and r <= 1.0 + neg * (1.0 + alarga):
        return False
    if pos is not None and r >= 1.0 + pos * (1.0 + alarga):
        return False
    return True


def _julgar(vals, vencedor_base: str, declara_permanencia: bool) -> dict:
    v_w = next(v for v, n in vals if n == vencedor_base)
    v_best, n_best = vals[0]
    melhor_estrito = v_best < v_w - TAU_REL * abs(v_w)
    tipo = "ok"
    if declara_permanencia and melhor_estrito:
        tipo = "falso_seguro"
    elif not declara_permanencia and not melhor_estrito:
        tipo = "falso_alarme"
    return {"tipo": tipo, "perda_eur_m2": (v_w - v_best) if melhor_estrito else 0.0,
            "vencedor_motor": n_best}


def entradas(motor: str) -> tuple[str, str, str, str]:
    """(grelha, SHA LF, margens, SHA LF) da configuracao, conferidos; aborta se algum nao bater.
    C0: os fixados no pre-registo do R0. C2 (DECISOES §35.13): a grelha e as margens fixadas em `entradas_a15`, e a
    etiqueta C2 das margens conferida. (Se o hash das margens estiver por fixar, None, regista-se o medido.)"""
    if motor == "C0":
        fixadas = ((CAMINHO_GRELHA, SHA_GRELHA_LF), (CAMINHO_MARGENS, SHA_MARGENS_LF))
    else:
        cam_m, sha_m = ea.margens(motor)
        if not os.path.exists(cam_m):
            raise SystemExit(f"ABORTA: falta {cam_m} — correr primeiro "
                             f"robustez_migracao_metodo.py --a13-aceite --motor {motor}")
        fixadas = (ea.grelha(motor), (cam_m, sha_m if sha_m is not None else _sha(cam_m)))
        motor_a11.exigir(json.load(open(cam_m, encoding="utf-8")), motor, os.path.basename(cam_m))
    for cam, sha in fixadas:
        if _sha(cam) != sha:
            raise SystemExit(f"ABORTA: {os.path.basename(cam)} mudou desde o pre-registo")
    motor_a11.exigir(json.load(open(fixadas[0][0], encoding="utf-8")), motor, os.path.basename(fixadas[0][0]))
    return fixadas[0][0], fixadas[0][1], fixadas[1][0], fixadas[1][1]


def _executar(motor: str, seco: bool, gravar: bool) -> tuple[int, dict | None]:
    """O ensaio no motor ACTIVO (o chamador abre `motor_a11.motor(motor)`). Devolve (codigo, dados)."""
    _guarda_independencia()
    cam_g, sha_g, cam_m, sha_m = entradas(motor)
    grelha = json.load(open(cam_g, encoding="utf-8"))
    margens = json.load(open(cam_m, encoding="utf-8"))["celulas"]
    specs = {s.rb: s for s in _RB_LISTA}
    cids = cidades("DGEG2025")

    t0 = time.perf_counter()
    registos = {"B0": [], "B1": [], "B2": [], "B3": [], "CN": []}
    celulas = list(grelha.items())[:1] if seco else list(grelha.items())
    for chave, cel in celulas:
        s, c, w = specs[cel["rb"]], cids[cel["cidade"]], cel["vencedor"]
        mu = margens[chave]["margens_por_uso"]

        vals = _motor(s, c, {})
        registos["B0"].append({"celula": chave, **_julgar(vals, w, True)})

        for uso in USOS:
            rnd = random.Random(SEMENTE)          # mesmos r do verificar_margens_por_uso
            # o verificar_ reinicia a semente por USO e percorre as celulas por
            # ordem; para reproduzir os seus estados, avanca-se o gerador pelas
            # celulas anteriores a esta.
            for _ in range(list(grelha).index(chave) * N_SORTEIOS):
                rnd.uniform(*FAIXA)
            for _ in range(N_SORTEIOS):
                r = rnd.uniform(*FAIXA)
                vals = _motor(s, c, {uso: r})
                j = _julgar(vals, w, _dentro(mu[uso], r))
                registos["B1"].append({"celula": chave, "uso": uso, "r": r, **j})
                jc = _julgar(vals, w, _dentro(mu[uso], r, DESLOC_CN))
                registos["CN"].append({"celula": chave, "uso": uso, "r": r, **jc})

            par = mu[uso]
            for lado in ("neg", "pos"):
                d = None if par is None else par.get(lado)
                if d is None:
                    continue
                for eps in (-EPS_BIC, +EPS_BIC):
                    r = 1.0 + d * (1.0 + eps)
                    if r <= 0.0:
                        continue
                    vals = _motor(s, c, {uso: r})
                    j = _julgar(vals, w, _dentro(par, r))
                    registos["B2"].append({"celula": chave, "uso": uso, "lado": lado,
                                           "r": r, **j})

        rnd3 = random.Random(SEMENTE + 3)
        for _ in range(N_CONJUNTOS):
            fat = {}
            for uso in USOS:
                par = mu[uso]
                lo = FAIXA[0] if (par is None or par.get("neg") is None) else max(FAIXA[0], 1 + par["neg"])
                hi = FAIXA[1] if (par is None or par.get("pos") is None) else min(FAIXA[1], 1 + par["pos"])
                fat[uso] = rnd3.uniform(lo, hi)
            vals = _motor(s, c, fat)
            registos["B3"].append({"celula": chave, "fatores": fat, **_julgar(vals, w, True)})

    dur = time.perf_counter() - t0
    n = {k: len(v) for k, v in registos.items()}
    print(f"estados avaliados: {n}  ({sum(n.values())} no total, {dur:.1f} s)")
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
    print("R0 — margens por uso contra o motor (FIN30, DGEG2025)")
    print("=" * 88)
    for b, rs in resumo.items():
        print(f"  {b}: {rs}")
    for b in ("B0", "B1", "B2"):
        for x in [x for x in registos[b] if x["tipo"] != "ok"][:8]:
            print(f"    {b} {x}")

    ok_b0 = resumo["B0"]["falso_seguro"] == 0
    refuta = resumo["B1"]["falso_seguro"] + resumo["B2"]["falso_seguro"]
    exacto = refuta + resumo["B1"]["falso_alarme"] + resumo["B2"]["falso_alarme"]
    cn_ve = resumo["CN"]["falso_seguro"] > 0
    print("-" * 88)
    print(f"B0 identidade em r=1: {'PASS' if ok_b0 else 'FALHA'}")
    print(f"CN (limiares +30% tem de dar falsos seguros): {'PASS' if cn_ve else 'FALHA - o ensaio e cego'}")
    if not (ok_b0 and cn_ve):
        veredicto = "INVALIDO (identidade ou controlo negativo falhou)"
    elif refuta:
        veredicto = f"REFUTADA a garantia no dominio declarado ({refuta} falsos seguros)"
    elif exacto:
        veredicto = "SEGURA mas NAO EXACTA (so falsos alarmes)"
    else:
        veredicto = "EXACTA E SEGURA no dominio declarado"
    print(f"VEREDICTO: {veredicto}")

    meta = {"gerado_por": "studies/a15_expedito/r0_ensaio_motor.py",
            "preregisto": "PREREGISTO_R0_margens_contra_motor_2026-09-23.md",
            "sha_grelha": SHA_GRELHA, "sha_margens": SHA_MARGENS,
            "faixa": FAIXA, "semente": SEMENTE, "eps_bic": EPS_BIC,
            "tau_rel": TAU_REL, "desloc_cn": DESLOC_CN,
            "duracao_s": dur, "veredicto": veredicto}
    if motor != "C0":
        meta.update({"motor": motor_a11.etiqueta(), "sha_grelha": None, "sha_margens": None,
                     "grelha": cam_g.replace(os.sep, "/"), "sha_grelha_lf": sha_g,
                     "margens": cam_m.replace(os.sep, "/"), "sha_margens_lf": sha_m,
                     "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"})
    dados = {"meta": meta, "resumo": resumo, "registos": registos}
    if gravar:
        caminho = ea.saida(CAMINHO_SAIDA, motor)
        assert motor != "C2" or os.path.abspath(caminho) == os.path.abspath(CAMINHO_SAIDA_C2), caminho
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        print(f"escrito: {os.path.relpath(os.path.abspath(caminho), _RAIZ)}")
    return 0, dados


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)          # obrigatorio (02/12/2026, DECISOES §35.13)
    seco = "--seco" in motor_a11.argv_sem_motor(argv)
    if seco:
        with motor_a11.motor(motor):
            return _executar(motor, True, False)[0]
    # 1) Regressao: em C0, o R0 tem de ser o versionado (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        codigo, d0 = _executar("C0", False, False)
    if codigo:
        return codigo
    versionado = json.load(open(CAMINHO_SAIDA, encoding="utf-8"))
    dif = ea.diferencas(d0, versionado, rel=1e-12, ignorar=("duracao_s",))
    print(f"REGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif:
        print("ABORTA: o R0 versionado nao se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so' conferencia; nada gravado.")
        return 0
    with motor_a11.motor(motor):
        codigo, _ = _executar(motor, False, True)
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
