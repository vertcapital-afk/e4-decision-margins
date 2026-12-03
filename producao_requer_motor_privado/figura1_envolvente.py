"""A15 — Figura 1: a envolvente inferior e as margens dos dois lados, no caso público RB3|Coimbra (C2).

Plano das figuras do manuscrito (§2.3): «envolvente inferior e margens dos dois lados, com os coeficientes do caso
público RB3|Coimbra». Lê SÓ `resultados/caso_publico_RB3_Coimbra_C2.json` (o ficheiro do pacote de reprodução,
DECISOES_Artigo15 §33 (c) e §35.15); não corre o motor nem escreve fora de `figuras/`.

Antes de desenhar, recalcula tudo em aritmética exacta (fracções, a partir das cadeias do JSON):
  1. a etiqueta do motor é C2 (`motor_a11.exigir`);
  2. o vencedor e o FIN30 de base iguais aos `expected` do caso público;
  3. as margens dos três usos pela Eq. (4) do manuscrito, iguais às `expected` (12 casas, tolerância 5e-13);
  4. a envolvente do aquecimento em D = (−1, +3]: três troços, 3-0-1 | 3-6-1 | 3-1-1, com as fronteiras nas margens.
     Prova: o mínimo de funções afins é côncavo, e o conjunto em que cada triplo é o mínimo é um intervalo; basta
     confirmar o triplo mínimo nos dois extremos de cada troço (a 1e-9 das fronteiras).
Se alguma falhar, aborta sem desenhar.

Uso (raiz do repositório):  py studies\\a15_expedito\\figura1_envolvente.py [--lingua pt|en] [--png CAMINHO]
      grava `figuras/a15_fig1_envolvente_C2.svg` e `.txt` (a inglesa grava `a15_fig1_envolvente_C2_en.svg`)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction as F
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import entradas_a15 as ea  # noqa: E402  (configuração do motor)

RES = AQUI / "resultados"
FIG = AQUI / "figuras"
ENTRADA = RES / "caso_publico_RB3_Coimbra_C2.json"
SAIDA = FIG / "a15_fig1_envolvente_C2"

USO = "aquecimento"                       # o uso desenhado: o único com as duas margens finitas no caso público
SEGMENTOS = ["3-0-1", "3-6-1", "3-1-1"]   # a envolvente do aquecimento em D, da esquerda para a direita
TOL = F(5, 10**13)                        # a do confronto do caso público com a cadeia (chain_cross_check)
D_MIN, D_MAX = F(-1), F(3)                # D = (−1, +3]

ACENTO = "#C4411A"     # as mesmas cores da Figura 3 (validadas aí)
TINTA = "#1A1A1A"
CINZA_FEIXE = "#DDDDDD"
FUNDO_DESTAQUE = "#F3E3DD"

TXT = {
    "pt": {"eixo_x": "deslocamento da necessidade útil de aquecimento, d",
           "eixo_y": "custo global FIN30 (€/m²)",
           "mantem": "o vencedor\nmantém-se",
           "base": "base",
           "nota": ("RB3|Coimbra, caso público (C2); AQS e arrefecimento na base. A cinzento, os 320 triplos; "
                    "a vermelho, os dois rivais\nque fixam as margens; a negro, a envolvente inferior. Nas AQS, "
                    "$d^-$ = −0,806 e nenhuma troca acima;\nno arrefecimento, nenhuma troca em D = (−1, +3]."),
           "dec": ","},
    "en": {"eixo_x": "shift of the useful heating need, d",
           "eixo_y": "global cost FIN30 (€/m²)",
           "mantem": "winner\nholds",
           "base": "base",
           "nota": ("RB3|Coimbra, public case (C2); DHW and cooling at base. Grey: the 320 triples; red: the two "
                    "rivals\nthat set the margins; black: the lower envelope. DHW: $d^-$ = −0.806 and no switch "
                    "above;\ncooling: no switch in D = (−1, +3]."),
           "dec": "."},
}


def _sha_lf(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def carregar(caminho: Path = ENTRADA) -> dict:
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    ea.motor_a11.exigir(dados, "C2", caminho.name)
    ea.motor_a11.exigir_lambda(dados, caminho.name)
    return dados


def _modelo(caso: dict):
    usos = caso["uses_in_order"]
    a = F(caso["floor_area_m2"])
    e0 = [F(x) for x in caso["useful_demand_kwh_per_year"]]
    alt = {k: (F(v["f0"]), [F(s) for s in v["slopes"]]) for k, v in caso["alternatives"].items()}
    return usos, a, e0, alt


def custo(caso: dict, triplo: str, uso: str, d: F, m=None) -> F:
    usos, a, e0, alt = m or _modelo(caso)
    f0, b = alt[triplo]
    e = list(e0)
    i = usos.index(uso)
    e[i] = e[i] * (1 + d)
    return f0 + sum(bi * ei for bi, ei in zip(b, e)) / a


def vencedor(caso: dict, uso: str = USO, d: F = F(0), m=None) -> tuple[str, F]:
    """Triplo de menor custo; desempate pelo menor triplo (a regra do caso público)."""
    m = m or _modelo(caso)
    c = {k: custo(caso, k, uso, d, m) for k in caso["alternatives"]}
    w = min(c, key=lambda k: (c[k], tuple(int(x) for x in k.split("-"))))
    return w, c[w]


def margens(caso: dict, uso: str) -> tuple[F | None, F | None, str | None, str | None]:
    """Eq. (4) do manuscrito: d+ = min{d_j : beta_j < 0}, d- = max{d_j : beta_j > 0}; publicadas se d+ <= 3 e d- > -1."""
    m = _modelo(caso)
    usos, a, e0, alt = m
    i = usos.index(uso)
    w, cw = vencedor(caso, uso, F(0), m)
    pos, neg, rpos, rneg = None, None, None, None
    for j, (f0, b) in alt.items():
        if j == w:
            continue
        alfa = custo(caso, j, uso, F(0), m) - cw
        beta = (b[i] - alt[w][1][i]) * e0[i] / a
        if beta == 0:
            if alfa < 0:
                raise SystemExit(f"rival {j} vence em todo o D no uso {uso}")
            continue
        dj = -alfa / beta
        if beta < 0 and (pos is None or dj < pos):
            pos, rpos = dj, j
        if beta > 0 and (neg is None or dj > neg):
            neg, rneg = dj, j
    if pos is not None and pos > D_MAX:
        pos, rpos = None, None
    if neg is not None and neg <= D_MIN:
        neg, rneg = None, None
    return neg, pos, rneg, rpos


def envolvente(caso: dict, uso: str = USO) -> list[tuple[str, F, F]]:
    """Troços da envolvente inferior em D, a partir das margens; confirma o mínimo nos extremos de cada troço."""
    m = _modelo(caso)
    neg, pos, rneg, rpos = margens(caso, uso)
    w, _ = vencedor(caso, uso, F(0), m)
    eps = F(1, 10**9)
    trocos = []
    if neg is not None:
        trocos.append((rneg, D_MIN + eps, neg - eps))
    trocos.append((w, (D_MIN + eps) if neg is None else neg + eps, D_MAX if pos is None else pos - eps))
    if pos is not None:
        trocos.append((rpos, pos + eps, D_MAX))
    for t, lo, hi in trocos:
        for d in (lo, hi):
            v, _ = vencedor(caso, uso, d, m)
            if v != t:
                raise SystemExit(f"ENVOLVENTE: em d = {float(d):+.9f} o mínimo é {v}, não {t} ({uso})")
    return trocos


def verificar(caso: dict) -> dict:
    exp = caso["expected"]
    w, cw = vencedor(caso)
    if w != exp["winner"] or abs(cw - F(exp["fin30_eur_m2"])) > TOL:
        raise SystemExit(f"VENCEDOR DIFERENTE: {w} {float(cw):.12f} != {exp['winner']} {exp['fin30_eur_m2']}")
    res = {"vencedor": w, "fin30": cw, "margens": {}}
    for u in caso["uses_in_order"]:
        neg, pos, rneg, rpos = margens(caso, u)
        for lado, m in (("neg", neg), ("pos", pos)):
            e = exp["by_use"][u][lado]["margin"]
            if (m is None) != (e is None) or (m is not None and abs(m - F(e)) > TOL):
                raise SystemExit(f"MARGEM DIFERENTE: {u} {lado} {None if m is None else float(m)} != {e}")
        for lado, r in (("neg", rneg), ("pos", rpos)):
            e = exp["by_use"][u][lado].get("outside_winner")
            if r is not None and e is not None and r != e:
                raise SystemExit(f"RIVAL DIFERENTE: {u} {lado} {r} != {e}")
        res["margens"][u] = (neg, pos, rneg, rpos)
    trocos = envolvente(caso, USO)
    if [t for t, _, _ in trocos] != SEGMENTOS:
        raise SystemExit(f"ENVOLVENTE: troços {[t for t, _, _ in trocos]} != {SEGMENTOS}")
    res["trocos"] = trocos
    return res


def _num(x: float, casas: int, lingua: str, sinal: bool = True) -> str:
    s = f"{x:+.{casas}f}" if sinal else f"{x:.{casas}f}"
    return s.replace("-", "−").replace(".", TXT[lingua]["dec"])


def _pct(d: float, lingua: str) -> str:
    return "0" if d == 0 else f"{round(100 * d):+d} %".replace("-", "−")


def desenhar(caso: dict, res: dict, lingua: str, png: Path | None, saida: Path = SAIDA) -> Path:
    T = TXT[lingua]
    mod = _modelo(caso)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.5, "axes.linewidth": 0.6,
                         "svg.fonttype": "none", "svg.hashsalt": "a15-fig1"})   # ids fixos: o SVG confere-se por cmp
    fig, ax = plt.subplots(figsize=(5.2, 3.5))
    y_min, y_max = 80.0, 260.0
    xs = [-1.0, 3.0]

    neg, pos, rneg, rpos = res["margens"][USO]
    ax.axvspan(float(neg), float(pos), color=FUNDO_DESTAQUE, alpha=0.6, lw=0, zorder=2)   # por cima do feixe
    for k in sorted(caso["alternatives"]):                        # o feixe dos 320 triplos (afins em d)
        ys = [float(custo(caso, k, USO, F(x), mod)) for x in (-1, 3)]
        ax.plot(xs, ys, color=CINZA_FEIXE, lw=0.35, zorder=1)
    for k, cor in ((rneg, ACENTO), (res["vencedor"], TINTA), (rpos, ACENTO)):
        ys = [float(custo(caso, k, USO, F(x), mod)) for x in (-1, 3)]
        ax.plot(xs, ys, color=cor, lw=0.9, zorder=3)
    env_x, env_y = [], []
    for t, lo, hi in res["trocos"]:                               # a envolvente inferior, a cheio
        for d in (lo, hi):
            env_x.append(float(d))
            env_y.append(float(custo(caso, t, USO, d, mod)))
    ax.plot(env_x, env_y, color=TINTA, lw=2.2, zorder=4, solid_capstyle="butt")

    for mg in (neg, pos):
        ax.axvline(float(mg), color=TINTA, lw=0.7, ls=(0, (3, 2)), zorder=2)
    for m, nome in ((neg, "$d^-$"), (pos, "$d^+$")):
        ax.text(float(m) + 0.03, y_max - 5, f"{nome} = {_num(float(m), 3, lingua)}", ha="left", va="top",
                fontsize=7.2, color=TINTA, zorder=7, bbox={"fc": "white", "ec": "none", "pad": 0.8})
    ax.text(float((neg + pos) / 2), y_min + 8, T["mantem"], ha="center", va="bottom", fontsize=6.6,
            color="#555555", zorder=7)

    ax.plot([0.0], [float(res["fin30"])], marker="o", ms=4.6, mfc="white", mec=TINTA, mew=0.9, zorder=6)
    ax.annotate(f"{T['base']}: {_num(float(res['fin30']), 2, lingua, sinal=False)} €/m²",
                xy=(0.0, float(res["fin30"])), xytext=(0.32, float(res["fin30"]) - 28), fontsize=6.6,
                color=TINTA, arrowprops={"arrowstyle": "-", "lw": 0.5, "color": TINTA})

    def rotulo(k, d, dy, cor, ha="left"):
        ax.text(d, float(custo(caso, k, USO, F(d).limit_denominator(1000), mod)) + dy, k, fontsize=7.0, color=cor,
                ha=ha, va="center", fontweight="bold" if k == res["vencedor"] else "normal")
    rotulo(rneg, -0.97, -9, TINTA)
    rotulo(res["vencedor"], -0.36, -10, TINTA)
    rotulo(rpos, 2.95, -9, TINTA, ha="right")

    ax.set_xlim(-1.0, 3.0)
    ax.set_ylim(y_min, y_max)
    ticks = [-1.0, -0.5, 0.0, 0.5, 1.0, 2.0, 3.0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([_pct(t, lingua) for t in ticks], fontsize=6.6)
    ax.tick_params(axis="y", labelsize=6.6)
    ax.set_xlabel(T["eixo_x"], fontsize=7.5)
    ax.set_ylabel(T["eixo_y"], fontsize=7.5)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    ax.grid(axis="y", color="#EEEEEE", lw=0.5, zorder=0)
    fig.text(0.5, -0.06, T["nota"], ha="center", va="top", fontsize=6.0, color="#333333")
    fig.subplots_adjust(left=0.11, right=0.98, top=0.97, bottom=0.16)

    saida.parent.mkdir(exist_ok=True)
    svg = saida.with_suffix(".svg") if lingua == "pt" else saida.parent / f"{saida.name}_en.svg"
    fig.savefig(svg, bbox_inches="tight", metadata={"Date": None})
    if png:
        fig.savefig(png, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return svg


def escrever_txt(caso: dict, res: dict, saida: Path = SAIDA) -> Path:
    def f(x):
        return "—" if x is None else f"{float(x):+.12f}"
    linhas = [
        "A15 — Figura 1: envolvente inferior e margens, caso público RB3|Coimbra (C2)",
        f"entrada: resultados/{ENTRADA.name}  sha256_lf {_sha_lf(ENTRADA)}",
        f"vencedor de base: {res['vencedor']}  FIN30 {float(res['fin30']):.12f} €/m²",
        "",
        "margens (Eq. 4, aritmética exacta; iguais às expected do caso público a 5e-13):",
    ]
    for u, (neg, pos, rneg, rpos) in res["margens"].items():
        linhas.append(f"  {u:<14} d- {f(neg)} ({rneg or '—'})   d+ {f(pos)} ({rpos or '—'})")
    linhas += ["", f"envolvente do {USO} em D = (-1, +3] (mínimo confirmado nos extremos de cada troço):"]
    for t, lo, hi in res["trocos"]:
        linhas.append(f"  {t}  de d = {float(lo):+.9f} a {float(hi):+.9f}")
    linhas += ["", f"rectas do {USO} (custo em €/m² = a + b·d):"]
    for k in [t for t, _, _ in res["trocos"]]:
        a0 = custo(caso, k, USO, F(0))
        b1 = custo(caso, k, USO, F(1)) - a0
        linhas.append(f"  {k}  a = {float(a0):.6f}  b = {float(b1):.6f}")
    txt = saida.with_suffix(".txt")
    txt.parent.mkdir(exist_ok=True)
    txt.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return txt


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lingua", choices=["pt", "en"], default="pt")
    ap.add_argument("--png", type=Path, default=None)
    a = ap.parse_args(argv)
    caso = carregar()
    res = verificar(caso)
    svg = desenhar(caso, res, a.lingua, a.png)
    print(f"gravado: {svg.relative_to(AQUI.parents[1])}")
    if a.lingua == "pt":
        txt = escrever_txt(caso, res)
        print(f"gravado: {txt.relative_to(AQUI.parents[1])}")
    neg, pos, rneg, rpos = res["margens"][USO]
    print(f"{USO}: d- {float(neg):+.12f} ({rneg})  d+ {float(pos):+.12f} ({rpos}); troços "
          f"{' | '.join(t for t, _, _ in res['trocos'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
