"""studies/a15_expedito/caso_publico_rb3_coimbra.py — o caso público RB3|Coimbra (§2.4) numa configuração do motor,
com o código do auditor externo sem alteração.

PREREGISTO_migracao_C2_2026-12-02.md §4, linha 12, com o princípio do §8 (aprovado a 02/12/2026, 16:44, para o Dp):
o código do auditor corre-o a cadeia sem alteração; a reprodução pelo próprio auditor pede-se na próxima ronda.
DECISOES_Artigo15 §34 (caso público de 30/11) e §35.13 (migração para C2).

O caso público de 30/11 (`caso_publico_RB3_Coimbra.json`, C0) e o script que o gera e o confere só com a biblioteca
padrão (`margens_independentes_p39.py`) são do auditor (Sol, pedido 39) e ficam fora do repositório, em
`C:\\workspace\\e4-auditorias\\2026-11-30-A15-margens\\`. O script lê a grelha e os dois CSV de coeficientes de
`<pasta do script>/clone/studies/a15_expedito/resultados/`. Este produtor:
  1. confere o SHA-256 (LF) do script do auditor e o do caso C0 arquivado ao lado dele;
  2. monta uma pasta temporária com uma cópia do script, byte a byte igual, e, nos caminhos que ele lê, a grelha da
     configuração (hash e etiqueta por `entradas_a15`) e os dois CSV da geração `01b4431` (hash conferido);
  3. importa a cópia e chama `source_case` e `calculate` sem alteração (sem o motor: aritmética exacta);
  4. REGRESSÃO em C0: o caso reconstruído tem de ser igual, texto a texto (LF), ao arquivado pelo auditor;
  5. em C2: confere o vencedor e o FIN30 contra a grelha C2 e as margens contra as da cadeia (T4 mensal C2, as que o
     R0 lê), em RB3|Coimbra e RB1|Coimbra, a 5,1e-13, como o `confrontar_cadeia_p39.py` do auditor fez em C0; uma
     margem fora do domínio d <= +3 confere-se com o domínio alargado a +4, como lá;
  6. corrige SÓ os metadados que o script do auditor fixa para o caso de 30/11 e que em C2 seriam falsos (`commit`,
     `provenance` e o nome da grelha em `source_sha256_lf`), regista a correcção no próprio ficheiro
     (`chain_provenance`) e acrescenta a etiqueta do motor da grelha (`motor`); os dados e o `expected` ficam como o
     script do auditor os deu;
  7. confere o ficheiro final com o modo `--check` do script do auditor, num processo à parte, como um terceiro faria.
Escreve: em C0 nada (só conferência); em C2 `resultados/caso_publico_RB3_Coimbra_C2.json`.

Uso:  py studies\\a15_expedito\\caso_publico_rb3_coimbra.py --motor C2 --script C:\\workspace\\e4-auditorias\\2026-11-30-A15-margens\\margens_independentes_p39.py > e416_caso_c2.tmp 2>&1
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction

_AQUI = os.path.dirname(os.path.abspath(__file__))
_RAIZ = os.path.dirname(os.path.dirname(_AQUI))
for _p in (_AQUI, os.path.join(_RAIZ, "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import entradas_a15 as ea  # noqa: E402  (configuração do motor; grelha, margens e nomes por configuração)
motor_a11 = ea.motor_a11

CASO = "RB3|Coimbra"
CONFRONTO = ("RB3|Coimbra", "RB1|Coimbra")          # as duas células que o auditor confrontou em C0 (§34)
NOME_SCRIPT = "margens_independentes_p39.py"
SHA_SCRIPT = "ebb5f8a74bb2f0b3033f04f7c393bfc6af8e43ef0983fc2cff97688e1b062afd"
NOME_CASO_C0 = "caso_publico_RB3_Coimbra.json"
SHA_CASO_C0 = "b7bf88c396603a02e93f0c14a9823e019b8679c9471d596286ab59cf83878132"
CSV = {"coeficientes_expedito_declives.csv": "b4bf8786d1354d50cacf37971875a2c627201e039cb048bd4f70c450429aff55",
       "coeficientes_expedito_f0.csv": "70e682dfeb3530e04c7ab7be77d3e32592a6616c0226f4328194038d457c8282"}
# O commit que trouxe a grelha C2 (d4f87d4); os CSV são os da geração 01b4431, iguais nele (hash conferido).
COMMIT_FONTES_C2 = "d4f87d40c7b5f63132216732435b26a8bf55ccf2"
TOL_CADEIA = 5.1e-13                                 # 12 casas decimais (o `expected` mostra 12); a do auditor em C0
SAIDA_C2 = os.path.join(_AQUI, "resultados", "caso_publico_RB3_Coimbra_C2.json")   # por extenso; conferido ao correr


def _sha_lf(dados: bytes) -> str:
    return hashlib.sha256(dados.replace(b"\r\n", b"\n")).hexdigest()


def preparar(script: str, motor: str, pasta: str) -> tuple[str, dict]:
    """Monta a pasta temporária; devolve (cópia do script, grelha da configuração). Aborta se algo não conferir."""
    original = open(script, "rb").read()
    if _sha_lf(original) != SHA_SCRIPT:
        raise SystemExit(f"ABORTA: {script} não é o script do auditor de 30/11 (SHA-256 diferente)")
    grelha = ea.ler_grelha(motor)                    # confere o hash e a etiqueta
    destino = os.path.join(pasta, "clone", "studies", "a15_expedito", "resultados")
    os.makedirs(destino)
    shutil.copyfile(ea.grelha(motor)[0], os.path.join(destino, "grelha_expedito.json"))
    for nome, sha in CSV.items():
        origem = os.path.join(_AQUI, "resultados", nome)
        if ea.sha_lf(origem) != sha:
            raise SystemExit(f"ABORTA: {nome} não é o da geração 01b4431 (SHA-256 diferente)")
        shutil.copyfile(origem, os.path.join(destino, nome))
    copia = os.path.join(pasta, NOME_SCRIPT)
    with open(copia, "wb") as f:
        f.write(original)                            # byte a byte igual
    return copia, grelha


def importar(copia: str):
    spec = importlib.util.spec_from_file_location("margens_independentes_auditor", copia)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _caso(mod, chave: str) -> dict:
    caso = mod.source_case(chave)
    caso["expected"] = mod.calculate(caso)
    return caso


def _texto(caso: dict) -> str:
    return json.dumps(caso, ensure_ascii=False, indent=2) + "\n"   # a forma do `--out` do auditor


def _alargado(mod, caso: dict, uso: str) -> dict:
    """A margem positiva com o domínio alargado a d <= +4 (como no `confrontar_cadeia_p39.py`); repõe o domínio."""
    antes = mod.HIGH
    try:
        mod.HIGH = Fraction(4)
        return mod.calculate(caso)["by_use"][uso]["pos"]
    finally:
        mod.HIGH = antes


def _comparar(by_use: dict, margens_cadeia: dict, alargar) -> tuple[list[str], float, list[str]]:
    """Margens do auditor contra as da cadeia. Devolve (falhas, maior erro, margens fora do domínio conferidas)."""
    maus, pior, fora = [], 0.0, []
    for uso, lados in by_use.items():
        for lado, e in lados.items():
            ref = margens_cadeia[uso][lado]
            if e["margin"] is None:
                if ref is None:
                    continue
                if lado == "pos" and ref > 3:
                    ext = alargar(uso)
                    if ext["margin"] is None or abs(float(ext["margin"]) - ref) >= TOL_CADEIA:
                        maus.append(f"{uso} {lado}: fora do domínio, alargado {ext['margin']} != cadeia {ref!r}")
                    else:
                        fora.append(f"{uso} {lado} = {ext['margin']}")
                        pior = max(pior, abs(float(ext["margin"]) - ref))
                else:
                    maus.append(f"{uso} {lado}: auditor sem margem, cadeia {ref!r}")
            elif ref is None:
                maus.append(f"{uso} {lado}: auditor {e['margin']}, cadeia sem margem")
            else:
                err = abs(float(e["margin"]) - ref)
                pior = max(pior, err)
                if err >= TOL_CADEIA:
                    maus.append(f"{uso} {lado}: auditor {e['margin']} != cadeia {ref!r} (erro {err:.3e})")
    return maus, pior, fora


def _metadados(caso: dict, etiqueta: dict, nome_grelha: str, sha_grelha: str, confronto: dict) -> dict:
    """Corrige só os metadados fixados para o caso de 30/11; os dados e o `expected` não se tocam."""
    fontes = caso["source_sha256_lf"]
    if set(fontes) != {"grelha_expedito.json", *CSV} or fontes["grelha_expedito.json"] != sha_grelha:
        raise SystemExit(f"ABORTA: as fontes do caso não são as esperadas: {fontes}")
    prov = ("Source values extracted by the chain with the independent audit's script, unchanged, from the "
            "configuration grid named in source_sha256_lf; see chain_provenance")
    novo = {}
    for k, v in caso.items():
        if k == "commit":
            novo[k] = COMMIT_FONTES_C2
        elif k == "provenance":
            novo[k] = prov
        elif k == "source_sha256_lf":
            novo[k] = {(nome_grelha if n == "grelha_expedito.json" else n): s for n, s in v.items()}
        else:
            novo[k] = v
    novo["motor"] = etiqueta
    novo["chain_provenance"] = {
        "configuration": ("C2 of the accepted A11: wall absorptance 0.40, no added loft resistance, empirical "
                          "occupancy factors recalculated for C2; it changes the useful demands only, not the "
                          "coefficients"),
        "migration": "PREREGISTO_migracao_C2_2026-12-02.md, section 4, line 12 (DECISOES_Artigo15 35.13)",
        "audit_script": {"name": NOME_SCRIPT, "sha256_lf": SHA_SCRIPT, "run": "copied byte for byte; source_case "
                         "and calculate called unchanged"},
        "audit_case_C0": {"name": NOME_CASO_C0, "sha256_lf": SHA_CASO_C0,
                          "regression": "rebuilt by the same script from the C0 grid, identical text"},
        "metadata_changed_from_audit_script_output": {
            "commit": [caso["commit"], COMMIT_FONTES_C2],
            "provenance": [caso["provenance"], prov],
            "source_sha256_lf": f"key grelha_expedito.json renamed to {nome_grelha}"},
        "chain_cross_check": confronto,
        "check": f"{NOME_SCRIPT} --check reproduces this file",
    }
    return novo


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)            # obrigatório (DECISOES §35.13); aborta sem ele
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True, help=f"caminho do {NOME_SCRIPT} do auditor")
    args = ap.parse_args(motor_a11.argv_sem_motor(argv))
    caminho_c0 = os.path.join(os.path.dirname(os.path.abspath(args.script)), NOME_CASO_C0)
    arquivado = open(caminho_c0, "rb").read()
    if _sha_lf(arquivado) != SHA_CASO_C0:
        raise SystemExit(f"ABORTA: {caminho_c0} não é o caso de 30/11 do auditor (SHA-256 diferente)")
    # 1) Regressão: em C0, o mesmo script com a grelha C0 refaz o caso arquivado (PREREGISTO_migracao_C2 §5, regra 3).
    with tempfile.TemporaryDirectory() as pasta:
        copia, _ = preparar(args.script, "C0", pasta)
        texto0 = _texto(_caso(importar(copia), CASO))
    igual = texto0.encode("utf-8") == arquivado.replace(b"\r\n", b"\n")
    print(f"REGRESSAO C0 contra {NOME_CASO_C0} do auditor: {'IGUAL' if igual else 'DIFERENTE'}")
    if not igual:
        print("ABORTA: o caso público de 30/11 não se refaz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: só conferência; nada gravado.")
        return 0
    # 2) Produção na configuração pedida.
    caminho_m, sha_m = ea.margens(motor)
    if ea.sha_lf(caminho_m) != sha_m:
        raise SystemExit(f"ABORTA: {caminho_m} mudou desde o pré-registo")
    t4 = json.load(open(caminho_m, encoding="utf-8"))
    motor_a11.exigir(t4, motor, os.path.basename(caminho_m))
    with tempfile.TemporaryDirectory() as pasta:
        copia, grelha = preparar(args.script, motor, pasta)
        mod = importar(copia)
        caso = _caso(mod, CASO)
        maus, pior, fora = [], 0.0, []
        for chave in CONFRONTO:
            ck = caso if chave == CASO else _caso(mod, chave)
            res, cel_t4, cel_g = ck["expected"], t4["celulas"][chave], grelha[chave]
            if not (res["winner"] == cel_t4["vencedor_sazonal"] == cel_g["vencedor"]):
                maus.append(f"{chave}: vencedor {res['winner']} / T4 {cel_t4['vencedor_sazonal']} / grelha {cel_g['vencedor']}")
            erro_fin30 = abs(float(res["fin30_eur_m2"]) - cel_g["top3"][0]["fin30_expedito_m2"])
            if erro_fin30 >= TOL_CADEIA:
                maus.append(f"{chave}: FIN30 {res['fin30_eur_m2']} != grelha {cel_g['top3'][0]['fin30_expedito_m2']!r}")
            m, p, f_ = _comparar(res["by_use"], cel_t4["margens_por_uso"], lambda uso, ck=ck: _alargado(mod, ck, uso))
            maus += [f"{chave} {x}" for x in m]
            pior = max(pior, p, erro_fin30)
            fora += [f"{chave} {x}" for x in f_]
            print(f"{chave}: vencedor {res['winner']}, FIN30 {res['fin30_eur_m2']} €/m²; margens "
                  + "; ".join(f"{u} {s['neg']['margin']} / {s['pos']['margin']}" for u, s in res["by_use"].items()))
        print(f"CONFRONTO com a cadeia ({os.path.basename(caminho_m)}): maior erro {pior:.3e}; fora do domínio: {fora}")
        if maus:
            print("ABORTA: o caso público não bate com a cadeia — nada gravado.\n  " + "\n  ".join(maus))
            return 1
        confronto = {"against": f"{os.path.basename(caminho_m)} (margens_por_uso, vencedor_sazonal) and the "
                     f"{os.path.basename(ea.grelha(motor)[0])} winner and FIN30",
                     "against_sha256_lf": sha_m, "cells": list(CONFRONTO), "max_abs_error": pior,
                     "tolerance": TOL_CADEIA, "outside_domain_checked_with_d_up_to_4": fora}
        etiqueta = grelha[CASO]["motor"]
        final = _metadados(caso, etiqueta, os.path.basename(ea.grelha(motor)[0]), ea.grelha(motor)[1], confronto)
        texto = _texto(final)
        provisorio = os.path.join(pasta, "caso_final.json")
        with open(provisorio, "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        proc = subprocess.run([sys.executable, "-I", copia, "--check", provisorio], capture_output=True,
                              text=True, encoding="utf-8", cwd=pasta)
        if proc.returncode != 0 or f"Reproduced: {CASO}" not in proc.stdout:
            print(proc.stdout, proc.stderr)
            print("ABORTA: o --check do auditor não reproduz o ficheiro final — nada gravado.")
            return 1
        print(f"--check do auditor (processo à parte): {proc.stdout.strip()}")
    motor_a11.exigir(final, motor, "caso público")
    caminho = ea.saida(os.path.join(_AQUI, "resultados", NOME_CASO_C0), motor)
    assert motor != "C2" or os.path.abspath(caminho) == os.path.abspath(SAIDA_C2), caminho
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    print(f"gravado: {os.path.relpath(caminho, _RAIZ)} (SHA-256 {_sha_lf(texto.encode('utf-8'))[:12]}…)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
