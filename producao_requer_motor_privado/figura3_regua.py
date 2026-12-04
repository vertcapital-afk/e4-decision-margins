"""A15 — Figura 3: a régua das margens com as perturbações da série.

Decisões: DECISOES_Artigo15 §35 (a) (a Figura 3 é a régua do §14, ponto 1, da memória),
§35.7 (forma aprovada) e §35.5 (arrefecimento provisório, com nota; trocas por *rebound* à parte das trocas
para baixo). Só lê artefactos; não corre o motor nem escreve fora de `figuras/`.

Entradas (todas em `resultados/`):
  regua_ocupacao_a11.json                     margens d-/d+ por uso, em D = (-1, +3], e o lambda do A11
  robustez_migracao_metodo_mensal_A13aceite.json   degrau do A13 (razoes mensais r_h, r_c; d = r - 1)
  ponte_envolvente_a11.json                   d de aquecimento e arrefecimento das 392 configuracoes

Eixo horizontal: o factor sobre a necessidade util, 1 + d, em escala logaritmica
(as perturbacoes sao multiplicativas); as marcas leem-se em d.

Configuração do motor (03/12/2026; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 13; DECISOES_Artigo15 §35.13):
`--motor C0|C2` é obrigatório. Primeiro a regressão em C0, numa pasta temporária: o TXT tem de ser igual ao
versionado e o SVG também, quando a versão do matplotlib é a que o gravou (senão, diz-se e não se compara). Em C0
nada se grava; em C2 lê os três artefactos `_C2` (etiqueta conferida) e grava `figuras/a15_fig3_regua_C2.svg` e
`.txt`. As contagens esperadas em C2 são as do registo da migração (§9, passos 6 a 8), recontadas à parte a 03/12.

Uso (raiz do repositório):  py studies\\a15_expedito\\figura3_regua.py --motor C2 [--lingua pt|en] [--png CAMINHO]
      (a versão inglesa grava `<nome>_en.svg`; a portuguesa não é substituída; o texto inglês não pode levar
      rótulos internos da série, A10–A15 — revisão duplamente anónima, DECISOES_Artigo15 §35.24)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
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
SAIDA = FIG / "a15_fig3_regua"

RBS = [f"RB{i}" for i in range(1, 9)]
CIDADES = ["Coimbra", "Bragança", "Évora"]
USOS = ["aqs", "aquecimento", "arrefecimento"]
DESTAQUE = "RB3|Coimbra"

# Contagens ja' publicadas no handoff §64.60 e nos DECISOES §35.4 e §35.6. A figura
# so' se desenha se o que ela mostra bater com elas.
ESPERADO = {
    "a13_trocas": ["RB3|Coimbra", "RB8|Évora"],
    "ocup_cruza_aquec": 14, "ocup_cruza_aquec_baixo": 10, "ocup_cruza_aquec_rebound": 4,
    "ocup_cruza_aqs": 0, "ocup_cruza_arref": 0,
    "ponte_celulas_que_trocam": 12,
}
# C2: PREREGISTO_migracao_C2 §9 (passo 6: o T4 mensal muda só RB3|Coimbra; passo 7: o aquecimento cruza em 14/24, as
# mesmas de C0, AQS e arrefecimento 0/24; passo 8: a ponte); o desdobramento 10/4 e as 12 células da ponte
# recontados à parte nos artefactos C2 a 03/12, antes de adaptar este script.
ESPERADO_C2 = {
    "a13_trocas": ["RB3|Coimbra"],
    "ocup_cruza_aquec": 14, "ocup_cruza_aquec_baixo": 10, "ocup_cruza_aquec_rebound": 4,
    "ocup_cruza_aqs": 0, "ocup_cruza_arref": 0,
    "ponte_celulas_que_trocam": 12,
}
CONFIG = {
    "C0": {"regua": "regua_ocupacao_a11.json", "a13": "robustez_migracao_metodo_mensal_A13aceite.json",
           "ponte": "ponte_envolvente_a11.json", "saida": SAIDA, "esperado": ESPERADO, "x_min": 0.02, "x_max": 4.0,   # = X_MIN, X_MAX
           "sem_rotulo": (2.0,), "nota_extra": {"pt": "", "en": ""}, "texto": {"pt": {}, "en": {}}},
    # Eixo ate' d = +4 so' em C2 (decisor, 03/12/2026): o lambda de aquecimento do A11 aceite em RB4|Évora (4,13) poe
    # a ocupacao em d = +3,13, alem do tecto de D; a troca da-se em d = +0,35, dentro de D. Fim de D a tracejado.
    # Do lado esquerdo, 0,015: o lambda de arrefecimento de RB5|Évora (0,0207) encostava-se ao eixo em 0,02.
    "C2": {"regua": "regua_ocupacao_a11_C2.json", "a13": "robustez_migracao_metodo_mensal_A13aceite_C2.json",
           "ponte": "ponte_envolvente_a11_C2.json", "saida": FIG / "a15_fig3_regua_C2", "esperado": ESPERADO_C2,
           "x_min": 0.015, "x_max": 5.0,
           # -80 % so' com o traco em C2: a etiqueta encostava-se a -50 % (DECISOES §35.15 (c), passagem final)
           "sem_rotulo": (2.0, 0.2),
           "nota_extra": {"pt": "\nA tracejado em +300 %: fim de D; RB4|Évora, aquecimento: ocupação em +313 %, "
                                "troca já em +35 %.",
                          "en": "\nDashed at +300 %: end of D; RB4|Évora, heating: occupancy at +313 %, "
                                "switch already at +35 %."},
           # So' em C2 (DECISOES §35.14, decisor 03/12/2026): o A11 aceite (R2corr, l. 107) nao chama «rebound» aos
           # lambda > 1 de RB4 e RB8 e le os resultados nesses factores como condicionais a' eficiencia do BAU; e e'
           # o A11 que da' o lambda do arrefecimento como provisorio. C0 fica com o texto da figura versionada.
           # Parecer 44 do Astra (DECISOES §35.29): a nota deixa de citar o estudo de origem (o ano pode mudar com o
           # volume, e a mascara da copia anonima trocava o nome por XXXX) e «BAU» passa a «unidade instalada» (§3.3).
           "texto": {"pt": {"reb": "ocupação do A11, λ > 1 (condicional à unidade instalada)",
                            "nota": ("† λ do arrefecimento provisório no estudo de origem; dentro das margens nas 24 células. "
                                     "Margem ausente de um lado: nenhuma troca em D = (−1, +3].")},
                     "en": {"reb": "occupancy, λ > 1 (conditional on the installed unit)",
                            "nota": ("† Cooling λ provisional in the source study; inside the margins in all 24 cells. "
                                     "No margin on one side: no switch in D = (−1, +3].")}}},
}

ACENTO = "#C4411A"   # cruza a margem (validado: CVD dE 10,3 contra o cinzento; contraste >= 3:1)
TINTA = "#1A1A1A"
CINZA_FAIXA = "#DCDCDC"
CINZA_LINHA = "#4D4D4D"
FUNDO_DESTAQUE = "#F3E3DD"

X_MIN, X_MAX = 0.02, 4.0          # 1 + d; X_MAX = 4 e' o tecto de D (d = +3)
D_TECTO = 4.0                     # 1 + d no tecto de D: uma margem ausente acaba aqui, seja qual for o eixo
TICKS = [0.05, 0.2, 0.5, 1.0, 2.0, 4.0]
ROTULO_INTERNO = re.compile(r"\bA1[0-5]\b")   # rotulos internos da serie: fora da versao inglesa (§35.24)

TXT = {
    "pt": {
        "usos": {"aqs": "AQS", "aquecimento": "Aquecimento", "arrefecimento": "Arrefecimento †"},
        "eixo": "deslocamento da necessidade útil, d (escala do factor 1 + d)",
        "faixa": "o vencedor mantém-se (margens $d^-_u$, $d^+_u$)",
        "a13": "degrau do A13 (13790 → 52016 mensal)",
        "ocup": "ocupação do A11 (λ − 1)",
        "reb": "ocupação do A11, λ > 1 (rebound)",
        "env": "envolvente do A11 (392 configurações)",
        "cruza": "a cheio: cruza a margem",
        "nota": ("† λ do arrefecimento provisório no motor; dentro das margens nas 24 células. "
                 "Margem ausente de um lado: nenhuma troca em D = (−1, +3]."),
    },
    # Em ingles, a legenda nao cita: a legenda da figura no manuscrito atribui cada marca a Tadeu (2026a) ou
    # Tadeu (2026b); com a citacao em quatro entradas, a legenda ficava mais larga do que os paineis (§35.24).
    "en": {
        "usos": {"aqs": "DHW", "aquecimento": "Heating", "arrefecimento": "Cooling †"},
        "eixo": "shift of the useful need, d (scale of the factor 1 + d)",
        "faixa": "winner holds (margins $d^-_u$, $d^+_u$)",
        "a13": "method step (13790 → 52016 monthly)",
        "ocup": "occupancy (λ − 1)",
        "reb": "occupancy, λ > 1 (rebound)",
        "env": "envelope (392 configurations)",
        "cruza": "filled: crosses the margin",
        "nota": ("† Cooling λ provisional in the engine; inside the margins in all 24 cells. "
                 "No margin on one side: no switch in D = (−1, +3]."),
    },
}


def _sha_lf(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _ler(nome: str) -> dict:
    return json.loads((RES / nome).read_text(encoding="utf-8"))


def _pct(f: float, lingua: str) -> str:
    d = round(100 * (f - 1))
    s = "0" if d == 0 else f"{d:+d} %"
    return s.replace("-", "−")


def carregar(motor: str = "C0") -> tuple[list[dict], dict]:
    cfg = CONFIG[motor]
    regua, a13, ponte = _ler(cfg["regua"]), _ler(cfg["a13"]), _ler(cfg["ponte"])
    for nome, dados in ((cfg["regua"], regua), (cfg["a13"], a13), (cfg["ponte"], ponte)):
        motor_a11.exigir(dados, motor, nome)

    # a regua e a ponte tem de assentar nas mesmas entradas
    ent_r = {e["caminho"]: e["sha256_lf"] for e in regua["meta"]["entradas"]}
    ent_p = {e["caminho"]: e["sha256_lf"] for e in ponte["meta"]["entradas"]}
    if ent_r != ent_p:
        raise SystemExit("ENTRADAS DIFERENTES entre a regua e a ponte")
    raiz = AQUI.parents[1]
    for cam, h in ent_r.items():
        if _sha_lf(raiz / cam) != h:
            raise SystemExit(f"HASH MUDOU: {cam}")

    i_dq = ponte["meta"]["colunas_configuracoes"].index("d_aquecimento")
    i_dr = ponte["meta"]["colunas_configuracoes"].index("d_arrefecimento")

    linhas = []
    for rb in RBS:
        for cid in CIDADES:
            c = f"{rb}|{cid}"
            r = regua["celulas"][c]
            t = a13["celulas"][c]
            p = ponte["celulas"][c]
            cfg = p["configuracoes"]
            raz = t["razoes"]
            linha = {"celula": c, "vencedor": r["vencedor_base"],
                     "a13_mudou": t["cenarios"]["mensal_52016"]["mudou"],
                     "ponte_trocam": p["n_trocam"], "usos": {}}
            for u in USOS:
                pu = r["por_uso"][u]
                if u == "aqs":
                    d13, env = None, None          # o A13 e a envolvente nao mexem nas AQS
                    if p["aqs_muda_em"]:
                        raise SystemExit(f"a envolvente mexe nas AQS em {c}")
                else:
                    d13 = raz["r_h_mensal" if u == "aquecimento" else "r_c_mensal"] - 1
                    col = i_dq if u == "aquecimento" else i_dr
                    ds = [x[col] for x in cfg]
                    env = (min(ds), max(ds))
                linha["usos"][u] = {"neg": pu["margem_neg"], "pos": pu["margem_pos"],
                                    "lambda": pu["lambda"], "d_ocup": pu["d"],
                                    "classe_ocup": pu["classe"], "d_a13": d13, "env": env}
            linhas.append(linha)
    return linhas, regua


def fora(d, u) -> bool:
    return d is not None and ((u["neg"] is not None and d < u["neg"])
                              or (u["pos"] is not None and d > u["pos"]))


def verificar(linhas: list[dict], motor: str = "C0") -> dict:
    """Recontagem do que a figura desenha, contra o publicado."""
    a13 = [l["celula"] for l in linhas
           if fora(l["usos"]["aquecimento"]["d_a13"], l["usos"]["aquecimento"])
           or fora(l["usos"]["arrefecimento"]["d_a13"], l["usos"]["arrefecimento"])]
    a13_motor = [l["celula"] for l in linhas if l["a13_mudou"]]
    cont = {"a13_trocas": a13}
    for u, k in (("aqs", "ocup_cruza_aqs"), ("aquecimento", "ocup_cruza_aquec"),
                 ("arrefecimento", "ocup_cruza_arref")):
        cont[k] = sum(fora(l["usos"][u]["d_ocup"], l["usos"][u]) for l in linhas)
        # a classe registada pela regua tem de coincidir com o que se desenha
        for l in linhas:
            x = l["usos"][u]
            if (x["classe_ocup"] == "cruza") != fora(x["d_ocup"], x):
                raise SystemExit(f"classe da regua != desenho em {l['celula']} {u}")
    aq = [l["usos"]["aquecimento"] for l in linhas]
    cont["ocup_cruza_aquec_baixo"] = sum(fora(x["d_ocup"], x) and x["d_ocup"] < 0 for x in aq)
    cont["ocup_cruza_aquec_rebound"] = sum(fora(x["d_ocup"], x) and x["d_ocup"] > 0 for x in aq)
    env_cruza = [l["celula"] for l in linhas
                 if any(x["env"] and ((x["neg"] is not None and x["env"][0] < x["neg"])
                                      or (x["pos"] is not None and x["env"][1] > x["pos"]))
                        for x in (l["usos"]["aquecimento"], l["usos"]["arrefecimento"]))]
    ponte_trocam = [l["celula"] for l in linhas if l["ponte_trocam"] > 0]
    cont["ponte_celulas_que_trocam"] = len(ponte_trocam)

    erros = []
    for k, v in CONFIG[motor]["esperado"].items():
        if cont[k] != v:
            erros.append(f"{k}: desenho {cont[k]} != publicado {v}")
    if sorted(a13) != sorted(a13_motor):
        erros.append(f"degrau do A13: margens {a13} != reavaliacao exaustiva {a13_motor}")
    if sorted(env_cruza) != sorted(ponte_trocam):
        erros.append(f"envolvente: faixas cruzadas {env_cruza} != ponte {ponte_trocam}")
    if erros:
        raise SystemExit("VERIFICACAO FALHOU:\n  " + "\n  ".join(erros))
    # nada do que se desenha pode cair fora do eixo: o matplotlib corta em silencio
    # (01/12, rascunho 1: tres marcas da ocupacao abaixo de d = -0,96 nao apareceram)
    for l in linhas:
        for u, x in l["usos"].items():
            for v in (x["neg"], x["pos"], x["d_ocup"], x["d_a13"], *(x["env"] or ())):
                if v is not None and not (CONFIG[motor]["x_min"] < 1 + v <= CONFIG[motor]["x_max"]):
                    raise SystemExit(f"FORA DO EIXO: {l['celula']} {u} d = {v:+.4f}")
    cont["env_celulas"] = env_cruza
    return cont


def textos(motor: str, lingua: str) -> dict:
    """Texto comum (TXT) com o que a configuracao muda por cima (CONFIG[motor]["texto"])."""
    return {**TXT[lingua], **CONFIG[motor]["texto"][lingua]}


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


def desenhar(linhas: list[dict], lingua: str, png: Path | None, saida: Path = SAIDA, motor: str = "C0") -> Path:
    T = textos(motor, lingua)
    if lingua == "en":                                 # revisao duplamente anonima (DECISOES §35.24)
        conferir_anonimato({**T, "nota_extra": CONFIG[motor]["nota_extra"][lingua]})
    x_min, x_max = CONFIG[motor]["x_min"], CONFIG[motor]["x_max"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.5,
                         "axes.linewidth": 0.6, "svg.fonttype": "none",
                         "svg.hashsalt": "a15-fig3"})   # ids fixos: o SVG confere-se por cmp
    fig, eixos = plt.subplots(1, 3, figsize=(7.2, 6.4), sharey=True)
    n = len(linhas)
    ys = list(range(n))[::-1]          # RB1|Coimbra no topo

    for ax, u in zip(eixos, USOS):
        ax.set_xscale("log")
        ax.set_xlim(x_min, x_max)
        ax.set_ylim(-0.7, n - 0.3)
        for y, l in zip(ys, linhas):
            x = l["usos"][u]
            if l["celula"] == DESTAQUE:
                ax.axhspan(y - 0.5, y + 0.5, color=FUNDO_DESTAQUE, lw=0, zorder=0)
            lo = x_min if x["neg"] is None else 1 + x["neg"]
            hi = D_TECTO if x["pos"] is None else 1 + x["pos"]
            ax.fill_between([lo, hi], y - 0.34, y + 0.34, color=CINZA_FAIXA, lw=0, zorder=1)
            for m in (x["neg"], x["pos"]):
                if m is not None:
                    ax.plot([1 + m, 1 + m], [y - 0.38, y + 0.38], color=TINTA, lw=1.0, zorder=3)
            if x["env"]:
                ax.plot([1 + x["env"][0], 1 + x["env"][1]], [y + 0.2, y + 0.2],
                        color=CINZA_LINHA, lw=1.6, solid_capstyle="butt", zorder=2)
            if x["d_a13"] is not None:
                c = fora(x["d_a13"], x)
                ax.plot(1 + x["d_a13"], y - 0.2, marker="^", ms=4.2, mew=0.7,
                        mfc=ACENTO if c else "white", mec=ACENTO if c else TINTA, zorder=4)
            c = fora(x["d_ocup"], x)
            reb = c and x["d_ocup"] > 0
            ax.plot(1 + x["d_ocup"], y + (0.2 if x["env"] else 0.0), marker="o", ms=4.0, mew=0.7,
                    mfc=ACENTO if c else "white", mec=ACENTO if c else TINTA,
                    fillstyle="left" if reb else "full", zorder=5)
        for k in range(3, n, 3):
            ax.axhline(n - k - 0.5, color="#BBBBBB", lw=0.4, zorder=0)
        ax.axvline(1.0, color="#9A9A9A", lw=0.5, ls=(0, (2, 2)), zorder=0)
        if x_max > D_TECTO:                                  # fim de D (so' quando o eixo passa dele)
            ax.axvline(D_TECTO, color="#9A9A9A", lw=0.5, ls=(0, (5, 2)), zorder=0)
        ax.minorticks_off()
        ax.set_xticks(TICKS)
        # so' com o traco: +100 % (entre 2 e 4 nao cabem duas etiquetas no painel) e, em C2, -80 % (CONFIG)
        ax.set_xticklabels(["" if t in CONFIG[motor]["sem_rotulo"] else _pct(t, lingua) for t in TICKS], fontsize=6.3)
        ax.set_title(T["usos"][u], fontsize=8.5, pad=4)
        ax.tick_params(axis="y", length=0)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)

    eixos[0].set_yticks(ys)
    eixos[0].set_yticklabels([l["celula"].replace("|", " ") for l in linhas], fontsize=6.6)
    for lab in eixos[0].get_yticklabels():
        if lab.get_text() == DESTAQUE.replace("|", " "):
            lab.set_fontweight("bold")
    fig.supxlabel(T["eixo"], fontsize=7.5, y=0.085)

    leg = [Patch(color=CINZA_FAIXA, label=T["faixa"]),
           Line2D([], [], marker="^", ls="", ms=4.5, mfc="white", mec=TINTA, label=T["a13"]),
           Line2D([], [], marker="o", ls="", ms=4.5, mfc="white", mec=TINTA, label=T["ocup"]),
           Line2D([], [], marker="o", ls="", ms=4.5, mfc=ACENTO, mec=ACENTO, fillstyle="left",
                  label=T["reb"]),
           Line2D([], [], color=CINZA_LINHA, lw=1.6, label=T["env"]),
           Line2D([], [], marker="o", ls="", ms=4.5, mfc=ACENTO, mec=ACENTO, label=T["cruza"])]
    fig.legend(handles=leg, loc="lower center", ncol=3, frameon=False, fontsize=6.6,
               bbox_to_anchor=(0.5, 0.0), handlelength=1.6, columnspacing=1.2)
    fig.text(0.5, -0.025, T["nota"] + CONFIG[motor]["nota_extra"][lingua], ha="center", fontsize=6.0,
             color="#333333")
    fig.subplots_adjust(left=0.13, right=0.98, top=0.95, bottom=0.17, wspace=0.14)

    saida.parent.mkdir(exist_ok=True)
    svg = saida.with_suffix(".svg") if lingua == "pt" else saida.parent / f"{saida.name}_en.svg"
    fig.savefig(svg, bbox_inches="tight", metadata={"Date": None})
    if png:
        fig.savefig(png, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return svg


def escrever_txt(linhas: list[dict], cont: dict, saida: Path = SAIDA, motor: str = "C0") -> None:
    def f(v):
        return "—" if v is None else f"{v:+.4f}"
    cfg = CONFIG[motor]
    titulo = ("A15 — Figura 3: a regua das margens (gerado por figura3_regua.py; DECISOES §35 (a), §35.5, §35.7)"
              if motor == "C0" else
              f"A15 — Figura 3: a regua das margens, configuracao {motor} do A11 (gerado por figura3_regua.py --motor "
              f"{motor}; DECISOES §35 (a), §35.5, §35.7, §35.13); entradas {cfg['regua']}, {cfg['a13']}, {cfg['ponte']}")
    out = [titulo,
           "d = factor - 1 sobre a necessidade util; margens em D = (-1, +3]; '—' = sem troca em D.",
           "env = [min, max] de d nas 392 configuracoes de envolvente do A11.", ""]
    for u in USOS:
        out.append(f"== {u}")
        out.append(f"{'celula':16} {'d-':>9} {'d+':>9} {'d_A13':>9} {'lambda':>7} {'d_ocup':>9}  env")
        for l in linhas:
            x = l["usos"][u]
            env = "—" if not x["env"] else f"[{x['env'][0]:+.3f}, {x['env'][1]:+.3f}]"
            out.append(f"{l['celula']:16} {f(x['neg']):>9} {f(x['pos']):>9} {f(x['d_a13']):>9} "
                       f"{x['lambda']:>7.4f} {f(x['d_ocup']):>9}  {env}")
        out.append("")
    out.append("Contagens (conferidas contra o publicado antes de desenhar):" if motor == "C0" else
               "Contagens (conferidas contra o registo da migracao, PREREGISTO_migracao_C2 §9, antes de desenhar):")
    for k in cfg["esperado"]:
        out.append(f"  {k}: {cont[k]}")
    out.append(f"  celulas em que a envolvente cruza: {', '.join(cont['env_celulas'])}")
    with open(saida.with_suffix(".txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")


def gerar(motor: str, lingua: str, png: Path | None, saida: Path) -> tuple[Path, dict]:
    linhas, _ = carregar(motor)
    cont = verificar(linhas, motor)
    svg = desenhar(linhas, lingua, png, saida, motor)
    escrever_txt(linhas, cont, saida, motor)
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
        print("ABORTA: a Figura 3 versionada não se refaz em C0 — nada se grava.")
        return 1
    if motor == "C0":
        print("--motor C0: só conferência; nada gravado.")
        return 0
    svg, cont = gerar(motor, a.lingua, a.png, CONFIG[motor]["saida"])
    print(f"FIGURA 3 ({motor}): contagens conferidas —",
          {k: cont[k] for k in CONFIG[motor]["esperado"] if k != "a13_trocas"}, "A13:", cont["a13_trocas"],
          f"; gravado {svg.name} e {svg.with_suffix('.txt').name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
