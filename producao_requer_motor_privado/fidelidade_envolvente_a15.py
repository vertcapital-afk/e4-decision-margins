"""A15 — fidelidade em custo da envolvente inferior ao motor, nas 24 células (§2.1 do manuscrito; sessão «e4 13»).

Mede, para o vencedor de base de cada célula da grelha (`resultados/grelha_expedito.json`, eixo FIN30), a diferença
entre o FIN30 da envolvente inferior (Eq. 1, gravado na grelha) e o FIN30 do motor (`e4.finance.avaliar_fin30`, a mesma
chamada de `grelha_expedito._avaliar_motor`), em €/m² e em termos relativos, e põe-na ao lado da folga entre o 1.º e
o 2.º triplo da célula. Reconta também as duas verificações de aceitação gravadas pela grelha (reconstrução contra o
motor; vencedor igual ao mínimo da enumeração directa dos 320 triplos).

Controlo negativo: o valor da envolvente perturbado em +1e-6 €/m² numa célula tem de ser detectado pela tolerância da
grelha (`grelha_expedito.TOL` = 1e-9 €/m²).

24 avaliações do motor (uma por célula): não é um varrimento.

Configuração do motor (03/12/2026; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 11; DECISOES_Artigo15 §35.13):
`--motor C0|C2` é obrigatório (também com `--seco`). Em C2: primeiro a regressão em C0 contra
`fidelidade_envolvente_a15.json` (versionado), depois a medição dentro de `motor_a11.motor("C2")`, com a grelha C2
(hash e etiqueta conferidos por `entradas_a15`). Escreve: em C0 nada (só conferência); em C2 só
`resultados/fidelidade_envolvente_a15_C2.json`.
Uso (raiz do repositório):  py studies\\a15_expedito\\fidelidade_envolvente_a15.py --motor C2 [--seco] > e416_fid_c2.tmp 2>&1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import grelha_expedito as GE  # noqa: E402
import entradas_a15 as ea  # noqa: E402  (configuração do motor; grelha e nomes por configuração)
motor_a11 = ea.motor_a11
from e4.medidas import Pacote  # noqa: E402

GRELHA = os.path.join(GE.RESULTADOS, "grelha_expedito.json")
SAIDA = os.path.join(GE.RESULTADOS, "fidelidade_envolvente_a15.json")
SAIDA_C2 = os.path.join(GE.RESULTADOS, "fidelidade_envolvente_a15_C2.json")   # por extenso; conferido ao correr


def _sha_lf(caminho: str) -> str:
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def medir(grelha: dict) -> dict:
    celulas = {}
    for chave, x in grelha.items():
        a, b, c = (int(v) for v in x["vencedor"].split("-"))
        s, cid = GE.RB_SPECS[x["rb"]], GE.CIDADES[x["cidade"]]
        motor = GE._avaliar_motor("fin30", s, cid, Pacote(aqs=a, aquecimento=b, arrefecimento=c))
        top = x["top3"]
        if top[0]["triplo"] != x["vencedor"]:
            raise SystemExit(f"{chave}: o 1.º do top3 não é o vencedor")
        env = top[0]["fin30_expedito_m2"]
        celulas[chave] = {"vencedor": x["vencedor"], "fin30_envolvente_m2": env, "fin30_motor_m2": motor,
                          "desvio_abs_m2": abs(env - motor), "desvio_rel": abs(env - motor) / abs(motor),
                          "folga_2o_m2": top[1]["fin30_expedito_m2"] - env,
                          "verificacoes": x["verificacao"]}
    v = list(celulas.values())
    return {
        "celulas": celulas,
        "resumo": {
            "n": len(v),
            "verificacao_i_ok": sum(c["verificacoes"]["i_reconstrucao_ok"] for c in v),
            "verificacao_ii_ok": sum(c["verificacoes"]["ii_enumeracao_ok"] for c in v),
            "desvio_abs_max_m2": max(c["desvio_abs_m2"] for c in v),
            "desvio_rel_max": max(c["desvio_rel"] for c in v),
            "folga_2o_min_m2": min(c["folga_2o_m2"] for c in v),
            "tolerancia_grelha_m2": GE.TOL,
        },
    }


def _executar(motor: str, seco: bool, gravar: bool) -> tuple[int, dict]:
    """A medição no motor ACTIVO (o chamador abre `motor_a11.motor(motor)`), com a grelha de `motor`."""
    caminho_grelha = ea.grelha(motor)[0]
    grelha = ea.ler_grelha(motor)                    # confere o hash e a etiqueta
    r = medir(grelha)
    # controlo negativo: +1e-6 €/m² no valor da envolvente de uma célula
    k = next(iter(grelha))
    pert = json.loads(json.dumps(grelha))
    pert[k]["top3"][0]["fin30_expedito_m2"] += 1e-6
    cn = medir({k: pert[k]})["resumo"]["desvio_abs_max_m2"]
    r["controlo_negativo"] = {"celula": k, "perturbacao_m2": 1e-6, "desvio_detectado_m2": cn, "ok": cn > GE.TOL}
    r["meta"] = {"gerado_por": "studies/a15_expedito/fidelidade_envolvente_a15.py",
                 "entradas": {caminho_grelha.replace(os.sep, "/"): _sha_lf(caminho_grelha)}}
    if motor != "C0":
        r["meta"] = {"motor": motor_a11.etiqueta(), **r["meta"],
                     "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    s = r["resumo"]
    valido = (s["n"] == 24 and s["verificacao_i_ok"] == 24 and s["verificacao_ii_ok"] == 24
              and s["desvio_abs_max_m2"] < GE.TOL and r["controlo_negativo"]["ok"])
    r["valido"] = valido
    print(f"FIDELIDADE ({motor}): n={s['n']}; verificações i {s['verificacao_i_ok']}/24, ii {s['verificacao_ii_ok']}/24; "
          f"desvio máx {s['desvio_abs_max_m2']:.3e} €/m² (rel {s['desvio_rel_max']:.3e}); "
          f"folga mín ao 2.º {s['folga_2o_min_m2']:.4f} €/m²; CN {'ok' if r['controlo_negativo']['ok'] else 'FALHOU'}; "
          f"VALIDO: {valido}")
    if seco:
        print("SECO: nada gravado")
    elif gravar:
        caminho = ea.saida(SAIDA, motor)
        assert motor != "C2" or os.path.abspath(caminho) == os.path.abspath(SAIDA_C2), caminho
        with open(caminho, "w", encoding="utf-8", newline="\n") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"gravado: {caminho}")
    return (0 if valido else 1), r


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)            # obrigatório (DECISOES §35.13); aborta sem ele
    ap = argparse.ArgumentParser()
    ap.add_argument("--seco", action="store_true", help="mede e imprime na configuração pedida, sem regressão nem escrita")
    a = ap.parse_args(motor_a11.argv_sem_motor(argv))
    if a.seco:
        with motor_a11.motor(motor):
            return _executar(motor, True, False)[0]
    # 1) Regressão: em C0, a medição tem de ser a versionada (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        codigo, r0 = _executar("C0", False, False)
    with open(SAIDA, encoding="utf-8") as f:
        versionado = json.load(f)
    dif = ea.diferencas(r0, versionado, rel=1e-12)
    print(f"\nREGRESSAO C0 contra {os.path.basename(SAIDA)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif or codigo:
        print("ABORTA: a fidelidade versionada não se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: só conferência; nada gravado.")
        return 0
    # 2) Produção em C2.
    with motor_a11.motor(motor):
        return _executar(motor, False, True)[0]


if __name__ == "__main__":
    sys.exit(main())
