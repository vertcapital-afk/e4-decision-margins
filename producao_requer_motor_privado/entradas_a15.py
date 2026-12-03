"""studies/a15_expedito/entradas_a15.py — entradas e saídas do A15 por configuração do motor.

PREREGISTO_migracao_C2_2026-12-02.md §5 (DECISOES_Artigo15 §35.13). O A15 passa para a configuração C2 do A11, que
se aplica só por `motor_a11.motor("C2")`. Os módulos antigos mantêm as constantes de C0 (os testes de regras lêem-nas);
os scripts migrados pedem aqui a grelha da configuração e o nome de saída. Caminhos relativos à raiz do repositório,
de onde os scripts correm, como sempre.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

_AQUI = os.path.dirname(os.path.abspath(__file__))
_A11 = os.path.join(_AQUI, "..", "a11_custo_otimo")
if _A11 not in sys.path:
    sys.path.insert(0, _A11)
import motor_a11  # noqa: E402,F401  (os scripts usam ea.motor_a11)

RESULTADOS = os.path.join("studies", "a15_expedito", "resultados")
CONFIGURACOES = ("C0", "C2")

# (caminho, SHA-256 com os fins de linha normalizados). C0: o versionado desde 02/08 (`01b4431`);
# C2: gravado no Windows a 02/12/2026 (16:54) e recontado na VM (PREREGISTO_migracao_C2 §9).
GRELHA = {
    "C0": (os.path.join(RESULTADOS, "grelha_expedito.json"),
           "9b55d89a863d867fa8b4839682cceaa0428961c9bf50b77eb7918a900168dd36"),
    "C2": (os.path.join(RESULTADOS, "grelha_expedito_C2.json"),
           "20f287cbee4df22faf370fe8be63361c501b5b051b60a8b166767caff1a8d8d3"),
}


# Margens por uso lidas pelo R0 e pelo R0-D. C0: o ficheiro do T4 historico, fixado no pre-registo do R0 (as margens
# sao identicas as do T4 mensal do A13 aceite em 24/24 celulas, ⚙ 02/12). C2: as do T4 mensal do A13 aceite em C2,
# produzido no Windows a 02/12 (regressao C0 IGUAL) e recontado na VM (24/24 celulas a rel 1e-12, com a censura da
# borda d = -1; commit c00cc59); hash fixado depois de recontado, como o da grelha C2.
MARGENS = {
    "C0": (os.path.join(RESULTADOS, "robustez_migracao_metodo.json"),
           "b619cefc358f05aee93e1466ab118a8c30b9e26cb1c03888990bc1741fb8478b"),
    "C2": (os.path.join(RESULTADOS, "robustez_migracao_metodo_mensal_A13aceite_C2.json"),
           "085568eeab7bc66b2055f0ebfc1f6d8febaf3858ae64fe53b700f721bd32f3c9"),
}


def margens(motor: str) -> tuple[str, str | None]:
    """(caminho, SHA-256 LF fixado ou None) do ficheiro de margens por uso da configuracao."""
    return MARGENS[_validar(motor)]


def _validar(motor: str) -> str:
    if motor not in CONFIGURACOES:
        raise ValueError(f"entradas_a15: configuração desconhecida {motor!r} (conhecidas: {CONFIGURACOES})")
    return motor


def sha_lf(caminho: str) -> str:
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def grelha(motor: str) -> tuple[str, str]:
    """(caminho, SHA-256 LF) da grelha da configuração."""
    return GRELHA[_validar(motor)]


def ler_grelha(motor: str) -> dict:
    """A grelha da configuração, depois de conferir o hash e a etiqueta (aborta se não baterem)."""
    caminho, sha = grelha(motor)
    if sha_lf(caminho) != sha:
        raise SystemExit(f"ABORTA: {caminho} mudou (fixado {sha[:12]}, agora {sha_lf(caminho)[:12]})")
    with open(caminho, encoding="utf-8") as f:
        dados = json.load(f)
    motor_a11.exigir(dados, motor, caminho)
    return dados


def saida(caminho_c0: str, motor: str) -> str:
    """O nome de saída depende da configuração: C0 é o nome histórico; C2 leva `_C2` antes da extensão."""
    if _validar(motor) == "C0":
        return caminho_c0
    base, ext = os.path.splitext(caminho_c0)
    return f"{base}_{motor}{ext}"


def perto(a: float, b: float, rel: float) -> bool:
    return abs(a - b) <= rel * max(1.0, abs(a), abs(b))


def diferencas(a, b, rel: float = 1e-9, caminho: str = "", ignorar: tuple = ()) -> list[str]:
    """Diferenças entre duas estruturas JSON: chaves, tipos, textos e inteiros exactos; reais a `rel` (relativo)."""
    if caminho.split("/")[-1] in ignorar:
        return []
    if isinstance(a, bool) or isinstance(b, bool) or isinstance(a, str) or a is None:
        return [] if a == b else [f"{caminho}: {a!r} != {b!r}"]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return [] if perto(float(a), float(b), rel) else [f"{caminho}: {a!r} != {b!r}"]
    if isinstance(a, tuple):            # no JSON gravado, um tuplo e' uma lista
        a = list(a)
    if isinstance(b, tuple):
        b = list(b)
    if type(a) is not type(b):
        return [f"{caminho}: tipo {type(a).__name__} != {type(b).__name__}"]
    if isinstance(a, dict):
        if set(a) != set(b):
            return [f"{caminho}: chaves {sorted(set(a) ^ set(b))}"]
        return [d for k in a for d in diferencas(a[k], b[k], rel, f"{caminho}/{k}", ignorar)]
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{caminho}: {len(a)} != {len(b)} elementos"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diferencas(x, y, rel, f"{caminho}[{i}]", ignorar)]
    return [] if a == b else [f"{caminho}: {a!r} != {b!r}"]
