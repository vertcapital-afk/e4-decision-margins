"""A15 — Figura 2: o ensaio D1 por célula (vencedor sob L, perda de L sob E, contraste Dp).

Decisões: DECISOES_Artigo15 §35.9 (forma aprovada a 02/12/2026): barras horizontais, uma por célula,
agrupadas por edifício; comprimento = perda de decidir com L, avaliada sob E (€/m², equação (2) da §2.2);
cor = vencedor sob L; marcadas as células em que a regra de contraste Dp difere de L.
Só lê artefactos; não corre o motor nem escreve fora de `figuras/`.

Entradas (em `resultados/`):
  d1_regra_do_equipamento.json   ensaio D1 (24/09/2026): vencedores sob L e sob E, FIN30 sob E, perda
  R2_E3_resultado.txt            reimplementação independente do auditor externo (ronda 2, 25/09/2026),
                                 com a regra Dp; cópia byte a byte do original (commit f3599dc)

Proveniência verificada antes de desenhar:
  - o ficheiro do auditor tem o SHA-256 do original (fixado abaixo);
  - o JSON do D1 é o que o auditor leu: o SHA-256 que o auditor registou, calculado com fins de linha
    CRLF, como na máquina Windows; a regra vale também num clone com LF;
  - as colunas L, E, FIN30_L e FIN30_E do auditor batem com o D1 célula a célula, o que confirma a
    leitura das colunas, a do Dp incluída.

Configuração do motor (03/12/2026; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 13; DECISOES_Artigo15 §35.13):
`--motor C0|C2` é obrigatório. Primeiro a regressão em C0, numa pasta temporária: o TXT tem de ser igual ao
versionado e o SVG também, quando a versão do matplotlib é a que o gravou (senão, diz-se e não se compara). Em C0
nada se grava; em C2 lê `d1_regra_do_equipamento_C2.json` e `R2_E3_resultado_C2.txt` (o auditor corrido pela cadeia
com o código dele, §4 linha 5 e §8) e grava `figuras/a15_fig2_d1_C2.svg` e `.txt`. As contagens esperadas em C2 são
as do registo da migração (§9, passos 4 e 5), recontadas à parte a 03/12.

Uso (raiz do repositório):  py studies\\a15_expedito\\figura2_d1.py --motor C2 [--lingua pt|en] [--png CAMINHO]
      (a versão inglesa grava `<nome>_en.svg`; a portuguesa não é substituída; o texto inglês não pode levar
      rótulos internos da série, A10–A15 — revisão duplamente anónima, DECISOES_Artigo15 §35.24)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
import tempfile
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import entradas_a15 as ea  # noqa: E402  (configuração do motor)
motor_a11 = ea.motor_a11
RES = AQUI / "resultados"
FIG = AQUI / "figuras"
SAIDA = FIG / "a15_fig2_d1"
F_D1 = RES / "d1_regra_do_equipamento.json"
F_AUD = RES / "R2_E3_resultado.txt"

SHA_AUDITOR = "a79fa0050f596f4f1c2eb993a47035a117d06eecbbbef30e42094c5a9ed8d2fa"
TOL = 1e-9

RBS = [f"RB{i}" for i in range(1, 9)]
CIDADES = ["Coimbra", "Bragança", "Évora"]

# Publicado na §3.1 do manuscrito (aprovada, DECISOES §35.9). A figura só se desenha se o que
# ela mostra bater com isto.
ESPERADO = {
    "L": {"3-1-1": 19, "3-6-1": 5},
    "E": {"6-1-1": 24},
    "dp_igual_L": 17,
    "dp_igual_E": ["RB7|Évora", "RB8|Évora"],
    "dp_outro": {"RB3|Coimbra": "3-3-1", "RB4|Coimbra": "6-3-1", "RB4|Évora": "3-1-1",
                 "RB7|Coimbra": "6-3-1", "RB8|Coimbra": "6-3-1"},
    "perda_min": ("RB4|Bragança", 25.485),
    "perda_max": ("RB8|Évora", 98.667),
    "perda_mediana": 58.193,
}
# C2: PREREGISTO_migracao_C2 §9 (passos 4 e 5: L 19/5, E 24, Dp 16/4/4, perda 25,485-97,592, mediana 58,193);
# as células recontadas à parte nos artefactos C2 a 03/12, antes de adaptar este script.
ESPERADO_C2 = {
    "L": {"3-1-1": 19, "3-6-1": 5},
    "E": {"6-1-1": 24},
    "dp_igual_L": 16,
    "dp_igual_E": ["RB7|Coimbra", "RB7|Évora", "RB8|Bragança", "RB8|Évora"],
    "dp_outro": {"RB3|Coimbra": "6-3-1", "RB4|Coimbra": "6-3-1", "RB4|Évora": "3-1-1", "RB8|Coimbra": "6-3-1"},
    "perda_min": ("RB4|Bragança", 25.485),
    "perda_max": ("RB8|Évora", 97.592),
    "perda_mediana": 58.193,
}
# Entradas e saídas por configuração. O resultado C2 do auditor confere-se com os fins de linha normalizados (não
# é `-text` no .gitattributes; SHA-256 LF = o registado na proveniência dele, 02/12).
CONFIG = {
    "C0": {"d1": F_D1, "aud": F_AUD, "sha_aud": SHA_AUDITOR, "aud_lf": False, "saida": SAIDA, "esperado": ESPERADO},
    "C2": {"d1": RES / "d1_regra_do_equipamento_C2.json", "aud": RES / "R2_E3_resultado_C2.txt",
           "sha_aud": "7bbfa38d276ec49412529219ce2f7294df9f7130e4388290bcc6455d6d814380", "aud_lf": True,
           "saida": FIG / "a15_fig2_d1_C2", "esperado": ESPERADO_C2},
}

# Categórica, ordem fixa (paleta de referência, posições 1 e 2). Validada a 02/12/2026
# (validate_palette.js, fundo branco): CVD ΔE 26,6; visão normal 35,2. O laranja fica a 2,88:1
# do branco: leva tracejado e legenda, e a tabela vai no .txt.
COR_L = {"3-1-1": "#257de0", "3-6-1": "#f47230"}
TRACADO_L = {"3-1-1": None, "3-6-1": "////"}
TINTA = "#1A1A1A"
TINTA_2 = "#333333"
CINZA_LINHA = "#9A9A9A"

X_MAX = 110.0                       # €/m²; a maior perda publicada é 98,667
TICKS = [0, 20, 40, 60, 80, 100]
ROTULO_INTERNO = re.compile(r"\bA1[0-5]\b")   # rotulos internos da serie: fora da versao inglesa (§35.24)

TXT = {
    "pt": {
        "eixo": "perda de decidir com L, avaliada sob E (€/m², equação 2)",
        "venc": "vencedor sob L: {t} ({n} células)",
        "dp": "Dp escolhe outro triplo (rótulo: o vencedor sob Dp)",
        "igual_E": "= E",
        "mediana": "mediana {v} €/m²",
        "nota": "Sob E, o vencedor é 6-1-1 nas 24 células. Dp: regra de contraste do auditor externo (§2.2).",
    },
    "en": {
        "eixo": "loss of deciding with L, evaluated under E (€/m², Eq. 2)",
        "venc": "winner under L: {t} ({n} cells)",
        "dp": "Dp picks another triple (label: winner under Dp)",
        "igual_E": "= E",
        "mediana": "median {v} €/m²",
        "nota": "Under E, the winner is 6-1-1 in all 24 cells. Dp: contrast rule of the external auditor (Section 2.2).",
    },
}


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _sha_crlf(b: bytes) -> str:
    """SHA-256 com fins de linha CRLF: a forma que o auditor leu e registou na máquina Windows."""
    return _sha(b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))


def _perto(a: float, b: float) -> bool:
    return abs(a - b) <= TOL * max(1.0, abs(a), abs(b))


def _num(v: float, lingua: str, casas: int = 1) -> str:
    s = f"{v:.{casas}f}"
    return s.replace(".", ",") if lingua == "pt" else s


def ler_bytes(motor: str = "C0") -> tuple[bytes, bytes]:
    return CONFIG[motor]["d1"].read_bytes(), CONFIG[motor]["aud"].read_bytes()


def _ler_auditor(b_aud: bytes) -> tuple[dict, dict]:
    """Entradas registadas pelo auditor e a tabela por célula.
    Colunas: celula (RBi|cidade) | L | E | Dp | quota combi AQS | FIN30_L | FIN30_E | FIN30_Dp | erro E | folga Dp."""
    entradas, celulas = {}, {}
    for linha in b_aud.decode("utf-8").splitlines():
        if linha.startswith("SHA256 entrada "):
            _, _, nome, h = linha.split()
            entradas[nome] = h
            continue
        p = [s.strip() for s in linha.split("|")]
        if len(p) == 11 and p[0].startswith("RB"):
            celulas[f"{p[0]}|{p[1]}"] = {"L": p[2], "E": p[3], "Dp": p[4],
                                         "fin30_L": float(p[6]), "fin30_E": float(p[7]),
                                         "folga_dp": float(p[10])}
    return entradas, celulas


def carregar(b_d1: bytes, b_aud: bytes, motor: str = "C0") -> list[dict]:
    """Proveniência das duas entradas; devolve uma linha por célula, RB1|Coimbra primeiro."""
    cfg = CONFIG[motor]
    if _sha(b_aud.replace(b"\r\n", b"\n") if cfg["aud_lf"] else b_aud) != cfg["sha_aud"]:
        raise SystemExit(f"HASH DO AUDITOR MUDOU: {cfg['aud'].name} não é o registado"
                         + (" (cópia do original de 25/09)" if motor == "C0" else " (02/12, PREREGISTO_migracao_C2 §9)"))
    entradas, aud = _ler_auditor(b_aud)
    h = entradas.get("d1_regra_do_equipamento.json")
    if h is None or _sha_crlf(b_d1) != h:
        raise SystemExit("D1 DIFERENTE DO QUE O AUDITOR LEU: d1_regra_do_equipamento.json mudou desde 25/09")
    d1_dados = json.loads(b_d1.decode("utf-8"))
    motor_a11.exigir(d1_dados, motor, cfg["d1"].name)
    d1 = d1_dados["celulas"]
    esperadas = [f"{rb}|{cid}" for rb in RBS for cid in CIDADES]
    if sorted(d1) != sorted(esperadas) or sorted(aud) != sorted(esperadas):
        raise SystemExit("CELULAS DIFERENTES entre o D1, o auditor e a grelha 8 x 3")
    linhas = []
    for c in esperadas:
        x, a = d1[c], aud[c]
        linhas.append({"celula": c, "L": x["vencedor_L"], "E": x["vencedor_E"], "Dp": a["Dp"],
                       "perda": x["perda_L_sob_E_eur_m2"],
                       "fin30_E_L": x["fin30_E_do_vencedor_L"], "fin30_E_E": x["fin30_E_do_vencedor_E"],
                       "fin30_L_L": x["fin30_L_do_vencedor_L"],
                       "aud_L": a["L"], "aud_E": a["E"], "aud_fin30_L": a["fin30_L"],
                       "aud_fin30_E": a["fin30_E"], "folga_dp": a["folga_dp"]})
    return linhas


def verificar(linhas: list[dict], motor: str = "C0") -> dict:
    """Recontagem do que a figura desenha, contra o publicado. Pára à primeira regra quebrada."""
    for l in linhas:
        if not _perto(l["perda"], l["fin30_E_L"] - l["fin30_E_E"]):
            raise SystemExit(f"IDENTIDADE DA PERDA falhou em {l['celula']}: "
                             f"{l['perda']:.9f} != {l['fin30_E_L'] - l['fin30_E_E']:.9f}")
    for l in linhas:
        dif = [k for k, a, b in (("L", l["L"], l["aud_L"]), ("E", l["E"], l["aud_E"])) if a != b]
        dif += [k for k, a, b in (("FIN30_L", l["fin30_L_L"], l["aud_fin30_L"]),
                                  ("FIN30_E", l["fin30_E_E"], l["aud_fin30_E"])) if not _perto(a, b)]
        if dif:
            raise SystemExit(f"AUDITOR != D1 em {l['celula']}: {', '.join(dif)}")
    # nada do que se desenha pode cair fora do eixo: o matplotlib corta em silêncio (Figura 3, 01/12)
    for l in linhas:
        if not (0 < l["perda"] <= X_MAX):
            raise SystemExit(f"FORA DO EIXO: {l['celula']} perda = {l['perda']:.3f} €/m²")

    pmin = min(linhas, key=lambda l: l["perda"])
    pmax = max(linhas, key=lambda l: l["perda"])
    cont = {"L": dict(Counter(l["L"] for l in linhas)),
            "E": dict(Counter(l["E"] for l in linhas)),
            "dp_igual_L": sum(l["Dp"] == l["L"] for l in linhas),
            "dp_igual_E": [l["celula"] for l in linhas if l["Dp"] == l["E"]],
            "dp_outro": {l["celula"]: l["Dp"] for l in linhas if l["Dp"] not in (l["L"], l["E"])},
            "perda_min": (pmin["celula"], round(pmin["perda"], 3)),
            "perda_max": (pmax["celula"], round(pmax["perda"], 3)),
            "perda_mediana": round(statistics.median(l["perda"] for l in linhas), 3)}
    erros = [f"{k}: desenho {cont[k]} != publicado {v}" for k, v in CONFIG[motor]["esperado"].items() if cont[k] != v]
    if erros:
        raise SystemExit("VERIFICACAO FALHOU:\n  " + "\n  ".join(erros))
    cont["marcadas"] = [l["celula"] for l in linhas if l["Dp"] != l["L"]]
    return cont


def conferir_anonimato(T: dict) -> None:
    """A versao inglesa vai para revisao duplamente anonima: nenhum rotulo interno da serie (A10-A15) no desenho;
    os estudos de origem citam-se como Tadeu (2026a) e Tadeu (2026b) (DECISOES_Artigo15 §35.24). Aborta antes de
    desenhar, para que nada se grave."""
    def cadeias(v):
        if isinstance(v, dict):
            for w in v.values():
                yield from cadeias(w)
        else:
            yield str(v)
    achados = sorted({m for s in cadeias(T) for m in ROTULO_INTERNO.findall(s)})
    if achados:
        raise SystemExit(f"ANONIMATO: rotulo interno {', '.join(achados)} no texto ingles da figura")


def desenhar(linhas: list[dict], cont: dict, lingua: str, png: Path | None, saida: Path = SAIDA) -> Path:
    T = TXT[lingua]
    if lingua == "en":                                 # revisao duplamente anonima (DECISOES §35.24)
        conferir_anonimato(T)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.5,
                         "axes.linewidth": 0.6, "svg.fonttype": "none",
                         "svg.hashsalt": "a15-fig2",            # ids fixos: o SVG confere-se por cmp
                         "hatch.color": "white", "hatch.linewidth": 0.7})
    fig, ax = plt.subplots(figsize=(5.0, 5.6))
    n = len(linhas)
    ys = list(range(n))[::-1]          # RB1|Coimbra no topo, como na Figura 3

    for y, l in zip(ys, linhas):
        ax.barh(y, l["perda"], height=0.62, color=COR_L[l["L"]], hatch=TRACADO_L[l["L"]],
                lw=0, zorder=2)
        if l["Dp"] != l["L"]:
            xm = l["perda"] + 2.2
            ax.plot(xm, y, marker="D", ms=4.0, mfc="white", mec=TINTA, mew=0.8, zorder=3, clip_on=False)
            rot = l["Dp"] + (f" ({T['igual_E']})" if l["Dp"] == l["E"] else "")
            ax.text(xm + 2.4, y, rot, va="center", ha="left", fontsize=6.4, color=TINTA_2, clip_on=False)

    med = statistics.median(l["perda"] for l in linhas)
    ax.axvline(med, color=CINZA_LINHA, lw=0.6, ls=(0, (2, 2)), zorder=1)
    ax.text(med, n - 0.25, T["mediana"].format(v=_num(med, lingua)), ha="center", va="bottom",
            fontsize=6.2, color=TINTA_2)
    for k in range(3, n, 3):
        ax.axhline(n - k - 0.5, color="#BBBBBB", lw=0.4, zorder=0)

    ax.set_xlim(0, X_MAX)
    ax.set_ylim(-0.7, n - 0.3)
    ax.set_xticks(TICKS)
    ax.set_xticklabels([str(t) for t in TICKS], fontsize=6.6)
    ax.set_yticks(ys)
    ax.set_yticklabels([l["celula"].replace("|", " ") for l in linhas], fontsize=6.6)
    ax.tick_params(axis="y", length=0)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    ax.set_xlabel(T["eixo"], fontsize=7.5)

    leg = [Patch(facecolor=COR_L[t], hatch=TRACADO_L[t], lw=0, label=T["venc"].format(t=t, n=cont["L"][t]))
           for t in COR_L]
    leg.append(Line2D([], [], marker="D", ls="", ms=4.5, mfc="white", mec=TINTA, mew=0.8, label=T["dp"]))
    fig.legend(handles=leg, loc="lower center", ncol=1, frameon=False, fontsize=6.6,
               bbox_to_anchor=(0.5, 0.0), handlelength=1.8)
    fig.text(0.5, -0.03, T["nota"], ha="center", fontsize=6.0, color=TINTA_2)
    fig.subplots_adjust(left=0.17, right=0.86, top=0.95, bottom=0.165)

    saida.parent.mkdir(exist_ok=True)
    svg = saida.with_suffix(".svg") if lingua == "pt" else saida.parent / f"{saida.name}_en.svg"
    fig.savefig(svg, bbox_inches="tight", metadata={"Date": None})
    if png:
        fig.savefig(png, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return svg


def escrever_txt(linhas: list[dict], cont: dict, b_d1: bytes, saida: Path = SAIDA, motor: str = "C0") -> None:
    cfg = CONFIG[motor]
    if motor == "C0":
        cab = ["A15 — Figura 2: o ensaio D1 por celula (gerado por figura2_d1.py; DECISOES §35.9)",
               f"Entradas: d1_regra_do_equipamento.json (SHA-256 em CRLF {_sha_crlf(b_d1)[:16]}…, o que o auditor leu);",
               f"          R2_E3_resultado.txt (SHA-256 {SHA_AUDITOR[:16]}…, auditor externo, ronda 2, 25/09/2026)."]
    else:
        cab = [f"A15 — Figura 2: o ensaio D1 por celula, configuracao {motor} do A11 (gerado por figura2_d1.py --motor "
               f"{motor}; DECISOES §35.9 e §35.13)",
               f"Entradas: {cfg['d1'].name} (SHA-256 em CRLF {_sha_crlf(b_d1)[:16]}…, o que o auditor leu);",
               f"          {cfg['aud'].name} (SHA-256 LF {cfg['sha_aud'][:16]}…, codigo do auditor externo, ronda 2, "
               "corrido pela cadeia sem alteracao a 02/12/2026)."]
    out = cab + [
           "perda = FIN30_E(vencedor sob L) - FIN30_E(vencedor sob E), €/m² (equacao 2); % sobre FIN30_E do vencedor sob E.",
           "folga Dp = 2.º menos 1.º triplo sob Dp (auditor). * = Dp difere de L (marcada na figura).", "",
           f"{'celula':16} {'L':>6} {'E':>6} {'Dp':>6}  {'perda':>8} {'perda %':>8} {'folga Dp':>9}"]
    for l in linhas:
        m = "*" if l["Dp"] != l["L"] else " "
        out.append(f"{l['celula']:16} {l['L']:>6} {l['E']:>6} {l['Dp']:>6}{m} {l['perda']:>8.3f} "
                   f"{100 * l['perda'] / l['fin30_E_E']:>8.3f} {l['folga_dp']:>9.4f}")
    out += ["", "Contagens (conferidas contra a §3.1 antes de desenhar):" if motor == "C0" else
            "Contagens (conferidas contra o registo da migracao, PREREGISTO_migracao_C2 §9, antes de desenhar):"]
    for k in cfg["esperado"]:
        out.append(f"  {k}: {cont[k]}")
    out.append(f"  marcadas (Dp != L): {len(cont['marcadas'])} — {', '.join(cont['marcadas'])}")
    with open(saida.with_suffix(".txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


def gerar(motor: str, lingua: str, png: Path | None, saida: Path) -> tuple[Path, dict]:
    b_d1, b_aud = ler_bytes(motor)
    linhas = carregar(b_d1, b_aud, motor)
    cont = verificar(linhas, motor)
    svg = desenhar(linhas, cont, lingua, png, saida)
    escrever_txt(linhas, cont, b_d1, saida, motor)
    return svg, cont


def _lf(p: Path) -> bytes:
    return p.read_bytes().replace(b"\r\n", b"\n")


def _versao_mpl(svg: Path) -> str | None:
    m = re.search(rb"Matplotlib v([0-9.]+)", svg.read_bytes())
    return m.group(1).decode() if m else None


def regressao_c0() -> bool:
    """Refaz a figura C0 numa pasta temporária e compara com a versionada (PREREGISTO_migracao_C2 §5, regra 3)."""
    with tempfile.TemporaryDirectory() as t:
        nova = Path(t) / SAIDA.name
        gerar("C0", "pt", None, nova)
        txt = _lf(nova.with_suffix(".txt")) == _lf(SAIDA.with_suffix(".txt"))
        v_ver = _versao_mpl(SAIDA.with_suffix(".svg"))
        svg = (_lf(nova.with_suffix(".svg")) == _lf(SAIDA.with_suffix(".svg"))) if v_ver == matplotlib.__version__ else None
    print(f"REGRESSAO C0: TXT {'IGUAL' if txt else 'DIFERENTE'}; SVG "
          + ({True: "IGUAL", False: "DIFERENTE"}[svg] if svg is not None
             else f"não comparado (versionado com o matplotlib {v_ver}; aqui {matplotlib.__version__})"))
    return txt and svg is not False


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)            # obrigatório (DECISOES §35.13); aborta sem ele
    ap = argparse.ArgumentParser()
    ap.add_argument("--lingua", choices=["pt", "en"], default="pt")
    ap.add_argument("--png", type=Path, default=None)
    a = ap.parse_args(motor_a11.argv_sem_motor(argv))
    if not regressao_c0():
        print("ABORTA: a Figura 2 versionada não se refaz em C0 — nada se grava.")
        return 1
    if motor == "C0":
        print("--motor C0: só conferência; nada gravado.")
        return 0
    svg, cont = gerar(motor, a.lingua, a.png, CONFIG[motor]["saida"])
    print(f"FIGURA 2 ({motor}): contagens conferidas — L {cont['L']}, E {cont['E']}, Dp = L {cont['dp_igual_L']}, "
          f"marcadas {len(cont['marcadas'])}; gravado {svg.name} e {svg.with_suffix('.txt').name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
