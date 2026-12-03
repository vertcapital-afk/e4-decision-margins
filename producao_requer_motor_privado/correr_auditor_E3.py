"""studies/a15_expedito/correr_auditor_E3.py — corre a reimplementação independente do auditor externo (E3, ronda 2,
25/09/2026; regra de contraste Dp) numa configuração do motor, sem alterar o cálculo dele.

PREREGISTO_migracao_C2_2026-12-02.md §4, linha 5, e §8 (aprovado pelo decisor a 02/12/2026, 16:44): Dp em C2 corrido
pela cadeia com o código do auditor sem alteração; a reprodução pelo próprio auditor pede-se na próxima ronda.

O script do auditor (`R2_E3_independente.py`, SHA-256 `35ae1f3e…`) fixa no código a raiz do clone dele
(`ROOT = Path(r'C:\\Users\\sftadeu\\e4-auditoria-2')`) e lê de lá a grelha e o D1. Este invólucro:
  1. confere o SHA-256 do original e aborta se não for o do registo;
  2. cria uma pasta temporária com a grelha e o D1 da configuração pedida nos caminhos que o script lê
     (`studies/a15_expedito/resultados/grelha_expedito.json` e `d1_regra_do_equipamento.json`), depois de conferir
     o hash da grelha e a etiqueta do motor de cada um;
  3. copia o script para lá substituindo SÓ a linha do `ROOT` (exactamente uma ocorrência; a substituição fica
     registada) — o resto do texto, e portanto o cálculo, fica byte a byte igual;
  4. corre-o dentro de `motor_a11.motor(<motor>)` com `motor_a11.executar` (o executor do A11 para produtores que não
     se editam), com o motor da plataforma (`src/e4`), e guarda a saída dele tal e qual.
Saídas: `resultados/R2_E3_resultado_<motor>.txt` (o stdout do auditor, sem nada acrescentado) e
`resultados/R2_E3_resultado_<motor>_proveniencia.json`. Só C2 grava: C0 é o original de 25/09, já no repositório.

Uso:  py studies\\a15_expedito\\correr_auditor_E3.py --motor C2 --script C:\\Users\\sftadeu\\auditorias\\R2_E3_independente.py
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile

_AQUI = os.path.dirname(os.path.abspath(__file__))
_RAIZ = os.path.dirname(os.path.dirname(_AQUI))
for _p in (_AQUI, os.path.join(_RAIZ, "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import entradas_a15 as ea  # noqa: E402
motor_a11 = ea.motor_a11

SHA_SCRIPT = "35ae1f3e0c3e030857f6aa7238f1f2f351ff136ef49ba2a8dc8f7f8a0dbd9df5"
LINHA_ROOT = "ROOT = Path(r'C:\\Users\\sftadeu\\e4-auditoria-2')"
CAMINHO_D1_C0 = os.path.join(ea.RESULTADOS, "d1_regra_do_equipamento.json")
CAMINHO_RESULTADO_C0 = os.path.join(ea.RESULTADOS, "R2_E3_resultado.txt")
# Em C2, declarados por extenso para a guarda dos produtores; conferidos ao correr.
CAMINHO_RESULTADO_C2 = os.path.join(ea.RESULTADOS, "R2_E3_resultado_C2.txt")
CAMINHO_PROVENIENCIA_C2 = os.path.join(ea.RESULTADOS, "R2_E3_resultado_C2_proveniencia.json")


def preparar(script: str, motor: str, pasta: str) -> dict:
    """Monta a pasta temporária e devolve a proveniência; aborta se alguma conferência falhar."""
    original = open(script, "rb").read()
    # SHA-256 com os fins de linha normalizados (regra de tests/test_hashes_de_texto_normalizam_fins_de_linha.py);
    # ⚙ 02/12: o original nao tem CR, e o hash normalizado e' o do registo de 25/09 (35ae1f3e…).
    if hashlib.sha256(original.replace(b"\r\n", b"\n")).hexdigest() != SHA_SCRIPT:
        raise SystemExit(f"ABORTA: {script} não é o script do auditor de 25/09 (SHA-256 diferente)")
    texto = original.decode("utf-8")
    if texto.count(LINHA_ROOT) != 1:
        raise SystemExit("ABORTA: a linha do ROOT não aparece exactamente uma vez no script do auditor")
    grelha = ea.ler_grelha(motor)                                   # confere hash e etiqueta
    caminho_d1 = ea.saida(CAMINHO_D1_C0, motor)
    d1 = json.load(open(caminho_d1, encoding="utf-8"))
    motor_a11.exigir(d1, motor, os.path.basename(caminho_d1))
    destino = os.path.join(pasta, "studies", "a15_expedito", "resultados")
    os.makedirs(destino)
    shutil.copyfile(ea.grelha(motor)[0], os.path.join(destino, "grelha_expedito.json"))
    shutil.copyfile(caminho_d1, os.path.join(destino, "d1_regra_do_equipamento.json"))
    linha_nova = f"ROOT = Path(r'{pasta}')"
    copia = os.path.join(pasta, "R2_E3_independente.py")
    with open(copia, "wb") as f:
        f.write(texto.replace(LINHA_ROOT, linha_nova).encode("utf-8"))
    return {"script_original": os.path.abspath(script), "sha256_script_original": SHA_SCRIPT,
            "substituicao": {"antes": LINHA_ROOT, "depois": "ROOT = Path(r'<pasta temporária>')", "ocorrencias": 1},
            "grelha": {"caminho": ea.grelha(motor)[0].replace(os.sep, "/"), "sha256_lf": ea.grelha(motor)[1],
                       "celulas": len(grelha)},
            "d1": {"caminho": caminho_d1.replace(os.sep, "/"), "sha256_lf": ea.sha_lf(caminho_d1)},
            "copia": copia}


def correr(motor: str, copia: str) -> tuple[str, dict]:
    """Corre a cópia dentro de `motor_a11.motor(motor)`; devolve (stdout do auditor, etiqueta)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        motor_a11.executar(motor, copia)
    return buf.getvalue(), motor_a11.etiqueta()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True, help="caminho do R2_E3_independente.py do auditor")
    args = ap.parse_args(motor_a11.argv_sem_motor(argv))
    if motor == "C0":
        print(f"--motor C0: o resultado C0 é o original do auditor, {CAMINHO_RESULTADO_C0}; nada a gravar.")
        return 0
    with tempfile.TemporaryDirectory() as pasta:
        prov = preparar(args.script, motor, pasta)
        saida, etiqueta_depois = correr(motor, prov.pop("copia"))
    if "CONTROLOS PASS: L 24/24; E 24/24" not in saida:
        print(saida)
        print("ABORTA: os controlos do auditor não passaram — nada gravado.")
        return 1
    if etiqueta_depois["nome"] != "C0":
        raise SystemExit(f"ABORTA: o motor não foi reposto: {etiqueta_depois}")
    caminho_txt = ea.saida(CAMINHO_RESULTADO_C0, motor)
    with open(caminho_txt, "w", encoding="utf-8", newline="\n") as f:
        f.write(saida)
    prov.update({"motor_pedido": motor, "migracao": "PREREGISTO_migracao_C2_2026-12-02.md §4, linha 5, e §8",
                 "resultado": {"caminho": caminho_txt.replace(os.sep, "/"),
                               "sha256": hashlib.sha256(saida.encode("utf-8")).hexdigest()}})
    caminho_prov = caminho_txt.replace(".txt", "_proveniencia.json")
    assert motor != "C2" or (caminho_txt, caminho_prov) == (CAMINHO_RESULTADO_C2, CAMINHO_PROVENIENCIA_C2)
    with open(caminho_prov, "w", encoding="utf-8", newline="\n") as f:
        json.dump(prov, f, ensure_ascii=False, indent=1)
        f.write("\n")
    for linha in saida.splitlines():
        if linha.startswith(("CONTROLOS", "Dp iguais", "SHA256 entrada", "TEMPO_S")):
            print(linha)
    print(f"escrito: {caminho_txt}\nescrito: {caminho_prov}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
