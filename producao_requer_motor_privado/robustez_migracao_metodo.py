"""
studies/a15_expedito/robustez_migracao_metodo.py — TAREFA T4 (parecer Fable 5, §4).

PERGUNTA
--------
O procedimento expedito assenta no motor sazonal (EN ISO 13790) do Artigo 11. Os
Artigos 13 e 14 mostram que a EN ISO 52016-1 (mensal e horaria) da' necessidades
materialmente diferentes. **A decisao de sistemas sobrevive a' migracao de metodo?**

Esta e' a fraqueza §4.6 do Guia de Auditoria. Este script converte-a de limitacao
declarada em RESULTADO MEDIDO.

DESENHO
-------
A envolvente inferior do expedito e' construida sobre o eixo da necessidade util
acumulada E = E_aqs + E_aq + E_ar, com ruturas em (E_aqs, E_aqs+E_aq). Migrar de
metodo desloca E_aq e E_ar — logo desloca simultaneamente o PONTO DE OPERACAO e as
RUTURAS. Duas leituras, ambas produzidas:

  (A) EXATA — reconstroi as 320 curvas com as ruturas novas e avalia em E'. E' a
      verdade. Da' o vencedor sob o metodo migrado e o ARREPENDIMENTO (regret): o
      custo, em EUR/m2, de manter a decisao sazonal quando o mundo e' 52016-1.

  (B) INGENUA / PREDITOR — mantem a envolvente sazonal e move so' o ponto de
      operacao. E' aqui, e so' aqui, que `margem_robustez` e' o preditor natural:
      |DeltaE| > margem => a decisao muda. Mede-se se acerta contra (A).
      ⚠️ A `margem_robustez` ja' falhou uma vez como preditor (r=0,054, calibracao
      do ramo da envolvente). Aqui e' testada, nao assumida.

  (C) DESLOCAMENTO CRITICO — independente de qualquer artefacto externo: qual e' a
      divergencia relativa MINIMA em N_ic que faria a decisao mudar? Da' o mapa
      "quanto e' que o metodo teria de estar errado para isto importar", que e' a
      leitura robusta a' lacuna de convencao documentada abaixo.

⛔ LACUNA DE CONVENCAO ENTRE ARTIGOS — medida, nao assumida (⚙ 03/08/2026)
--------------------------------------------------------------------------
O ramo 13790 do Artigo 13 e o motor do Artigo 11 NAO produzem as mesmas
necessidades: `e_aquecimento/area_util` (A11) sobre `nic_13790` (A13) varia entre
0,349 e 0,874 na grelha das 24 celulas. Sao implementacoes/configuracoes distintas
(o A13 reimplementou o sazonal para comparacao cientifica: GD18 SCE, termo de solo
ISO 13370, alfa canonico, base DGEG2025-A).

CONSEQUENCIA DE DESENHO, NAO NEGOCIAVEL: os valores absolutos do A13/A14 **nunca**
sao transplantados. So' se importam RAZOES calculadas DENTRO de um unico artefacto
(A13: 13790 -> 52016 mensal; A14: 52016 mensal -> 52016 horario). O cenario horario
compoe as duas razoes — composicao entre convencoes distintas, marcada 🔮 e
reportada como indicativa, nunca como exata.

⚠️ Armadilha operacional: o A14 grava cidades SEM acentos ("Braganca", "Evora"); o
A13 e o A11 COM acentos. A normalizacao e' explicita em `_chave()`.

CONTROLO NEGATIVO (aceitacao (ii) do parecer): um DeltaE artificial superior a'
margem numa celula classificada como invariante TEM de a tornar sensivel no ramo
(B). Se nao tornar, o script falha.

Nao toca em src/e4/. Escreve APENAS em studies/a15_expedito/resultados/.

Uso:  py studies\\a15_expedito\\robustez_migracao_metodo.py
      py studies\\a15_expedito\\robustez_migracao_metodo.py --a13-aceite

[30/11/2026, DECISOES_Artigo15 §33.1 (d)] O T4 de 03/08 (modo por omissao, guardado
como historico) leu `grelha_artigo13.json`, o estado submetido a' JBE, e nao os
`*_REVISAO` do A13 aceite; o braco horario le um A14 superado (N27). NAO SE USA.
`--a13-aceite` refaz SO' o braco mensal contra `grelha_artigo13_REVISAO.json`, com as
quatro entradas fixadas por SHA-256 (fins de linha normalizados) e a mesma familia de
coeficientes do T4 historico (commit 01b4431, 02/08): so' a entrada do A13 muda.
Escreve num ficheiro novo (`robustez_migracao_metodo_mensal_A13aceite.json`); nao
le o A14 e nao toca no artefacto historico. Aborta se alguma entrada mudar.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import unicodedata
from itertools import product

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from expedito import (  # noqa: E402
    CurvaExpedita, envolvente_inferior, margem_robustez, margens_por_uso,
    vencedor_em,
)
from grelha_expedito import (  # noqa: E402
    EIXOS, _b, _carregar_declives, _carregar_f0, _grupo_de, RB_SPECS,
)

from e4.medidas import AQS, AQUECIMENTO, ARREFECIMENTO  # noqa: E402

import entradas_a15 as ea  # noqa: E402  (grelha e saida por configuracao do motor; DECISOES §35.13)
motor_a11 = ea.motor_a11

RESULTADOS = os.path.join("studies", "a15_expedito", "resultados")
CAMINHO_GRELHA = os.path.join(RESULTADOS, "grelha_expedito.json")
CAMINHO_A13 = os.path.join("studies", "a13_iso52016_mensal", "resultados",
                           "grelha_artigo13.json")
CAMINHO_A14 = os.path.join("studies", "a14_iso52016_horario", "resultados",
                           "grelha_a14_canonica.json")
CAMINHO_SAIDA = os.path.join(RESULTADOS, "robustez_migracao_metodo.json")

# --a13-aceite (30/11/2026): o A13 aceite e as entradas fixadas.
CAMINHO_A13_ACEITE = os.path.join("studies", "a13_iso52016_mensal", "resultados",
                                  "grelha_artigo13_REVISAO.json")
CAMINHO_DECLIVES = os.path.join(RESULTADOS, "coeficientes_expedito_declives.csv")
CAMINHO_F0 = os.path.join(RESULTADOS, "coeficientes_expedito_f0.csv")
CAMINHO_SAIDA_ACEITE = os.path.join(RESULTADOS,
                                    "robustez_migracao_metodo_mensal_A13aceite.json")
# Em C2 (DECISOES §35.13): declarado por extenso para a guarda dos produtores; conferido contra `ea.saida` ao correr.
CAMINHO_SAIDA_ACEITE_C2 = os.path.join(RESULTADOS, "robustez_migracao_metodo_mensal_A13aceite_C2.json")
# SHA-256 com os fins de linha normalizados (\r\n -> \n), medidos a 30/11/2026 sobre e47e3f2.
SHA_GRELHA = "9b55d89a863d867fa8b4839682cceaa0428961c9bf50b77eb7918a900168dd36"
SHA_A13_ACEITE = "569aa441cea94c5525aa1953bba93cd37a76df8494179d1e9fcaad74284c5792"
SHA_DECLIVES = "b4bf8786d1354d50cacf37971875a2c627201e039cb048bd4f70c450429aff55"
SHA_F0 = "70e682dfeb3530e04c7ab7be77d3e32592a6616c0226f4328194038d457c8282"
FIXADAS = ((CAMINHO_GRELHA, SHA_GRELHA), (CAMINHO_A13_ACEITE, SHA_A13_ACEITE),
           (CAMINHO_DECLIVES, SHA_DECLIVES), (CAMINHO_F0, SHA_F0))

TOL = 1e-9
# varredura do deslocamento critico: fracao aplicada a E_aq (e a E_ar em modo par)
PASSO_CRITICO = 0.0025          # 0,25 pp
LIMITE_CRITICO = 3.0            # ate' +/-300%


def _sha256(caminho: str) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return h.hexdigest()


def _sha256_texto(caminho: str) -> str:
    """SHA-256 com os fins de linha normalizados: o checkout em Windows escreve CRLF."""
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def entradas_que_mudaram(fixadas=FIXADAS) -> list:
    """As entradas fixadas cujo conteudo ja' nao e' o do lock (vazio = tudo igual)."""
    return [(c, s, _sha256_texto(c) if os.path.exists(c) else "<falta>")
            for c, s in fixadas
            if not os.path.exists(c) or _sha256_texto(c) != s]


def _chave(rb: str, cidade: str) -> tuple:
    """Normaliza acentos: o A14 grava 'Braganca'/'Evora', o A13 e o A11 nao."""
    sem = "".join(ch for ch in unicodedata.normalize("NFD", cidade)
                  if unicodedata.category(ch) != "Mn")
    return (rb, sem)


def _curvas_da_celula(cel: dict, declives: dict, f0_tab: dict,
                      e_aqs: float, e_aq: float, e_ar: float) -> list:
    """As 320 curvas de sistemas, com as ruturas ditadas por (e_aqs, e_aq)."""
    rb = cel["rb"]
    grupo = _grupo_de(rb)
    area = cel["area_util"]
    curvas = []
    for i_aqs, i_aq, i_ar in product(range(len(AQS)), range(len(AQUECIMENTO)),
                                     range(len(ARREFECIMENTO))):
        curvas.append(CurvaExpedita(
            nome=f"{i_aqs}-{i_aq}-{i_ar}",
            f0=f0_tab[(rb, i_aqs, i_aq, i_ar)] * area,
            declives=(_b(declives, "aqs", i_aqs, grupo),
                      _b(declives, "aquecimento", i_aq, grupo),
                      _b(declives, "arrefecimento", i_ar, grupo)),
            ruturas=(e_aqs, e_aqs + e_aq),
        ))
    return curvas


def _avaliar(cel: dict, declives: dict, f0_tab: dict,
             r_h: float, r_c: float, com_envolvente: bool = True) -> dict:
    """Ramo (A) EXATO: reconstroi as curvas com as necessidades migradas.

    O vencedor e' o argmin no ponto de operacao — construir a envolvente completa
    e' equivalente mas custa ~2,5 s por celula; so' e' feito quando a margem de
    robustez sob o metodo migrado e' pedida (`com_envolvente`). A equivalencia dos
    dois caminhos e' verificada nos cenarios reportados.
    """
    e_aqs, e_aq, e_ar = cel["e_aqs"], cel["e_aquecimento"], cel["e_arrefecimento"]
    area = cel["area_util"]
    e_aq2, e_ar2 = e_aq * r_h, e_ar * r_c
    e_tot2 = e_aqs + e_aq2 + e_ar2

    curvas = _curvas_da_celula(cel, declives, f0_tab, e_aqs, e_aq2, e_ar2)
    por_nome = {c.nome: c for c in curvas}
    venc = min(curvas, key=lambda c: (c.valor(e_tot2), c.nome)).nome

    margem = None
    if com_envolvente:
        res = envolvente_inferior(curvas, e_tot2)
        venc_env = vencedor_em(res, e_tot2)
        assert venc_env == venc, (
            f"{cel['rb']}|{cel['cidade']}: argmin ({venc}) != envolvente ({venc_env})")
        margem = margem_robustez(res, e_tot2)

    fin_novo = por_nome[venc].valor(e_tot2) / area
    fin_base = por_nome[cel["vencedor"]].valor(e_tot2) / area
    return {
        "e_total": e_tot2,
        "delta_e": e_tot2 - cel["e_total"],
        "vencedor": venc,
        "mudou": venc != cel["vencedor"],
        "margem_robustez_kwh": margem,
        "fin30_vencedor_novo_m2": fin_novo,
        "fin30_decisao_sazonal_m2": fin_base,
        "arrependimento_eur_m2": fin_base - fin_novo,
    }


def _preditor_ingenuo(cel: dict, curvas_base: list, res_base, e_novo: float) -> dict:
    """Ramo (B): envolvente sazonal fixa, so' o ponto de operacao se move."""
    e_lim = max(c.ruturas[-1] for c in curvas_base)
    e_aval = min(max(e_novo, 0.0), e_lim)
    venc = vencedor_em(res_base, e_aval)
    delta = abs(e_novo - cel["e_total"])
    return {
        "vencedor": venc,
        "mudou": venc != cel["vencedor"],
        "delta_abs_kwh": delta,
        "margem_kwh": cel["margem_robustez_kwh"],
        "previsao_muda": delta > cel["margem_robustez_kwh"],
    }


def _margens_por_uso(cel: dict, declives: dict, f0_tab: dict) -> dict:
    """⭐ MARGEM DE ROBUSTEZ POR USO FINAL, em forma fechada.

    A `margem_robustez` do nucleo mede a distancia ao IP mais proximo **ao longo do
    eixo acumulado**, o que equivale a supor que toda a perturbacao entra pelo
    ULTIMO uso (arrefecimento). Se a perturbacao entrar pelo aquecimento — que e'
    exatamente o que a migracao de metodo faz — a margem correta e' outra, porque
    as curvas concorrentes tambem se deslocam, cada uma com o seu b_aq.

    Com o ponto de operacao no ultimo troco, V_x e' afim em cada E_u:
        V_x = F0_x + sum_u b_u,x · E_u
    logo o limiar de troca face ao concorrente j e'
        d_j = (V_w - V_j) / ((b_u,j - b_u,w) · E_u)

    ⛔ 04/08/2026 — a forma fechada vive agora no NUCLEO (`expedito.margens_por_uso`).
    Esta funcao so' monta as 320 curvas e traduz os indices de uso para nomes. A
    duplicacao anterior foi removida: uma so' fonte de verdade.

    ⛔ CORRECAO DE 04/08/2026 — LIMIAR BILATERAL.
    A versao de 03/08 guardava um so' limiar assinado (o de menor modulo) e o
    preditor testava apenas esse lado. Isso esta' errado: o vencedor `w` cai
    assim que QUALQUER concorrente o ultrapassa, e os concorrentes distribuem-se
    pelos DOIS lados de r=1. A regiao onde `w` se mantem e' a INTERSECCAO dos
    semi-eixos, ou seja o intervalo aberto

        1 + d_neg  <  r  <  1 + d_pos

    com `d_neg` = maior dos limiares negativos e `d_pos` = menor dos positivos.
    Guardar so' um dos dois deixa o lado oposto sem previsao — e' a causa das 62
    falhas de AQS de 03/08 (⚙ RB1|Coimbra: d_neg=-0,7731 guardado, d_pos=+1,1751
    descartado; todas as falhas em r>2,175).

    Devolve, por uso, `{"neg":…, "pos":…, "min_abs":…}` (None onde nao houver
    limiar fisico). `min_abs` reproduz exatamente o escalar da versao anterior e
    serve de regressao.
    """
    rb, area, grupo = cel["rb"], cel["area_util"], _grupo_de(cel["rb"])
    e = {"aqs": cel["e_aqs"], "aquecimento": cel["e_aquecimento"],
         "arrefecimento": cel["e_arrefecimento"]}
    ordem = ("aqs", "aquecimento", "arrefecimento")
    e_por_uso = tuple(e[u] for u in ordem)
    ruturas = (e_por_uso[0], e_por_uso[0] + e_por_uso[1])

    curvas = []
    for i_aqs, i_aq, i_ar in product(range(len(AQS)), range(len(AQUECIMENTO)),
                                     range(len(ARREFECIMENTO))):
        curvas.append(CurvaExpedita(
            nome=f"{i_aqs}-{i_aq}-{i_ar}",
            f0=f0_tab[(rb, i_aqs, i_aq, i_ar)] * area,
            declives=(_b(declives, "aqs", i_aqs, grupo),
                      _b(declives, "aquecimento", i_aq, grupo),
                      _b(declives, "arrefecimento", i_ar, grupo)),
            ruturas=ruturas))

    bruto = margens_por_uso(curvas, e_por_uso)
    if bruto["vencedor"] != cel["vencedor"]:
        raise AssertionError(
            f"{cel['rb']}|{cel['cidade']}: vencedor do nucleo "
            f"{bruto['vencedor']} != vencedor da grelha {cel['vencedor']}")
    return {u: {"neg": bruto[k]["neg"], "pos": bruto[k]["pos"],
                "min_abs": bruto[k]["min_abs"]}
            for k, u in enumerate(ordem)}


def _deslocamento_critico(cel: dict, declives: dict, f0_tab: dict,
                          par: bool) -> float | None:
    """Ramo (C) em FORMA FECHADA — menor |fracao| em N_ic (e em N_vc, se `par`)
    que muda a decisao.

    ⭐ Propriedade que torna isto exato e instantaneo: o ponto de operacao esta'
    SEMPRE no ultimo troco, porque E' - (E_aqs + E_aq') = E_ar > 0 qualquer que
    seja o deslocamento. Logo o valor de cada curva no ponto de operacao e'

        V_x(d) = F0_x + b_aqs,x·E_aqs + b_aq,x·E_aq·(1+d) + b_ar,x·E_ar·(1+d·par)

    — AFIM em d, com declive s_x = b_aq,x·E_aq (+ b_ar,x·E_ar se `par`). O limiar
    de troca face ao vencedor w e' d* = (V_w(0) - V_j(0)) / (s_j - s_w), e o
    deslocamento critico e' o d* de menor modulo entre os 319 concorrentes.
    As ruturas nao entram: so' afetam os IPs, nao o ponto de operacao.
    """
    rb, area = cel["rb"], cel["area_util"]
    grupo = _grupo_de(rb)
    e_aqs, e_aq, e_ar = cel["e_aqs"], cel["e_aquecimento"], cel["e_arrefecimento"]

    v0, decl = {}, {}
    for i_aqs, i_aq, i_ar in product(range(len(AQS)), range(len(AQUECIMENTO)),
                                     range(len(ARREFECIMENTO))):
        nome = f"{i_aqs}-{i_aq}-{i_ar}"
        b_aqs = _b(declives, "aqs", i_aqs, grupo)
        b_aq = _b(declives, "aquecimento", i_aq, grupo)
        b_ar = _b(declives, "arrefecimento", i_ar, grupo)
        v0[nome] = (f0_tab[(rb, i_aqs, i_aq, i_ar)] * area
                    + b_aqs * e_aqs + b_aq * e_aq + b_ar * e_ar)
        decl[nome] = b_aq * e_aq + (b_ar * e_ar if par else 0.0)

    w = cel["vencedor"]
    melhor = None
    for nome in v0:
        if nome == w:
            continue
        ds = decl[nome] - decl[w]
        if abs(ds) <= TOL:
            continue
        d = (v0[w] - v0[nome]) / ds
        if abs(d) <= TOL or abs(d) > LIMITE_CRITICO:
            continue
        # so' conta se a razao permanecer fisica (1+d > 0)
        if 1.0 + d <= 0.0:
            continue
        if melhor is None or abs(d) < abs(melhor):
            melhor = d
    return melhor


def _executar(motor: str, aceite: bool, gravar: bool) -> tuple[int, dict | None]:
    """O T4 no motor ACTIVO (o chamador abre `motor_a11.motor(motor)`). Devolve (codigo, dados)."""
    caminho_grelha = ea.grelha(motor)[0]
    fixadas = ((caminho_grelha, ea.grelha(motor)[1]), (CAMINHO_A13_ACEITE, SHA_A13_ACEITE),
               (CAMINHO_DECLIVES, SHA_DECLIVES), (CAMINHO_F0, SHA_F0))
    caminho_a13 = CAMINHO_A13_ACEITE if aceite else CAMINHO_A13
    caminho_saida = ea.saida(CAMINHO_SAIDA_ACEITE, motor) if aceite else CAMINHO_SAIDA
    assert motor != "C2" or not aceite or caminho_saida == CAMINHO_SAIDA_ACEITE_C2, caminho_saida
    fontes = ((caminho_grelha, caminho_a13) if aceite
              else (caminho_grelha, CAMINHO_A13, CAMINHO_A14))
    for p in fontes:
        if not os.path.exists(p):
            print(f"ABORTA: falta {p}")
            return 1, None
    if aceite:
        mudaram = entradas_que_mudaram(fixadas)
        if mudaram:
            for c, s, atual in mudaram:
                print(f"ABORTA: {c} mudou (fixado {s[:12]}, agora {atual[:12]})")
            return 1, None

    grelha = json.load(open(caminho_grelha, encoding="utf-8"))
    motor_a11.exigir(grelha, motor, os.path.basename(caminho_grelha))
    bruto13 = json.load(open(caminho_a13, encoding="utf-8"))
    a13 = {_chave(c["rb"], c["cidade"]): c for c in bruto13["celulas"]}
    if aceite:
        bruto14, a14 = None, {}
    else:
        bruto14 = json.load(open(CAMINHO_A14, encoding="utf-8"))
        a14 = {_chave(c["rb"], c["cidade"]): c for c in bruto14["celulas"]}
    declives = _carregar_declives(EIXOS["fin30"]["campo_declive"])
    f0_tab = _carregar_f0(EIXOS["fin30"]["campo_f0"])

    print("=" * 100)
    print("TAREFA T4 — robustez da decisao de sistemas a' migracao de metodo de calculo")
    print("=" * 100)
    print(f"\nfontes (SHA256 nos 12 primeiros digitos):")
    for p in fontes:
        print(f"  {_sha256(p)[:12]}  {p}")
    if aceite:
        print("\n  MODO --a13-aceite: braco mensal contra o A13 aceite; entradas conferidas "
              "contra o lock (fins de linha normalizados); sem braco horario.")
    print(f"\n  A13 meta: base_climatica={bruto13['meta'].get('base_climatica')}")
    if not aceite:
        print(f"  A14 meta: alfa_parede={bruto14['meta'].get('alfa_parede_ambos_bracos')} "
              f"alfa_cobertura={bruto14['meta'].get('alfa_cobertura_ambos_bracos')} "
              f"paridade_mensal={bruto14['meta'].get('paridade_mensal')}")

    # ---- lacuna de convencao entre o sazonal do A11 e o sazonal do A13 -------
    razoes_base = []
    for chave, cel in grelha.items():
        k = _chave(cel["rb"], cel["cidade"])
        razoes_base.append(cel["e_aquecimento"] / cel["area_util"] / a13[k]["nic_13790"])
    print(f"\n⛔ LACUNA DE CONVENCAO (medida): N_ic(A11)/N_ic(A13) varia entre "
          f"{min(razoes_base):.3f} e {max(razoes_base):.3f} nas 24 celulas.")
    print("   => so' RAZOES internas a cada artefacto sao importadas. Nunca absolutos.")

    saida, linhas = {}, []
    for chave, cel in grelha.items():
        k = _chave(cel["rb"], cel["cidade"])
        x13 = a13[k]
        r_h_m = x13["nh_52016"] / x13["nic_13790"]
        r_c_m = x13["nc_52016"] / x13["nvc_13790"]
        if aceite:
            r_h_hm = r_c_hm = None
        else:
            x14 = a14[k]
            r_h_hm = x14["nh_hor"] / x14["nh_men"]
            r_c_hm = x14["nc_hor"] / x14["nc_men"]

        curvas_base = _curvas_da_celula(cel, declives, f0_tab, cel["e_aqs"],
                                        cel["e_aquecimento"], cel["e_arrefecimento"])
        res_base = envolvente_inferior(curvas_base, cel["e_total"])
        assert vencedor_em(res_base, cel["e_total"]) == cel["vencedor"], \
            f"{chave}: reconstrucao da envolvente base nao reproduz o vencedor da grelha"

        cenarios = {}
        pares = {"mensal_52016": (r_h_m, r_c_m)}
        if not aceite:
            pares["horario_52016"] = (r_h_m * r_h_hm, r_c_m * r_c_hm)
        for nome, (rh, rc) in pares.items():
            ex = _avaliar(cel, declives, f0_tab, rh, rc)
            ex["razao_h"], ex["razao_c"] = rh, rc
            ex["ingenuo"] = _preditor_ingenuo(cel, curvas_base, res_base, ex["e_total"])
            cenarios[nome] = ex

        crit_h = _deslocamento_critico(cel, declives, f0_tab, par=False)
        crit_par = _deslocamento_critico(cel, declives, f0_tab, par=True)

        # BICONDICIONAL da forma fechada: logo acima do limiar TEM de mudar,
        # logo abaixo TEM de nao mudar. Sem isto o ramo (C) e' decoracao.
        crit_ok = None
        if crit_h is not None:
            acima = _avaliar(cel, declives, f0_tab, 1.0 + crit_h * 1.0001, 1.0, False)
            abaixo = _avaliar(cel, declives, f0_tab, 1.0 + crit_h * 0.9999, 1.0, False)
            crit_ok = acima["mudou"] and not abaixo["mudou"]
            if not crit_ok:
                print(f"  ⚠️ {chave}: forma fechada do deslocamento critico FALHA "
                      f"(acima={acima['mudou']}, abaixo={abaixo['mudou']})")

        saida[chave] = {
            "rb": cel["rb"], "cidade": cel["cidade"],
            "vencedor_sazonal": cel["vencedor"],
            "e_total_sazonal": cel["e_total"],
            "margem_robustez_sazonal_kwh": cel["margem_robustez_kwh"],
            "razoes": {"r_h_mensal": r_h_m, "r_c_mensal": r_c_m,
                       "r_h_horario_dado_mensal": r_h_hm,
                       "r_c_horario_dado_mensal": r_c_hm},
            "cenarios": cenarios,
            "deslocamento_critico_nic": crit_h,
            "deslocamento_critico_par": crit_par,
            "deslocamento_critico_biconditional_ok": crit_ok,
            "margens_por_uso": _margens_por_uso(cel, declives, f0_tab),
        }
        linhas.append((chave, cel, cenarios, crit_h))

    # ---------------------------- relatorio ---------------------------------
    print(f"\n{'celula':<15}{'venc.saz':>9}{'r_h^M':>7}{'r_c^M':>7}"
          f"{'venc.M':>9}{'reg.M':>8}{'venc.H':>9}{'reg.H':>8}{'|d|crit N_ic':>13}")
    print("-" * 100)
    n_m = n_h = 0
    for chave, cel, cen, crit in linhas:
        m = cen["mensal_52016"]
        h = cen.get("horario_52016")
        n_m += m["mudou"]
        n_h += bool(h and h["mudou"])
        crit_txt = f"{100 * crit:+.1f}%" if crit is not None else ">±300%"
        hor = (f"{h['vencedor']:>9}{h['arrependimento_eur_m2']:>8.2f}" if h
               else f"{'—':>9}{'—':>8}")
        print(f"{chave:<15}{cel['vencedor']:>9}{m['razao_h']:>7.3f}{m['razao_c']:>7.3f}"
              f"{m['vencedor']:>9}{m['arrependimento_eur_m2']:>8.2f}"
              f"{hor}{crit_txt:>13}")
    print("-" * 100)

    regs_m = [c["mensal_52016"]["arrependimento_eur_m2"] for _, _, c, _ in linhas]
    print(f"\nRESULTADO")
    print(f"  decisao INVARIANTE ao metodo (52016-1 mensal)  : {24 - n_m}/24")
    print(f"  arrependimento maximo (mensal)                 : {max(regs_m):.2f} EUR/m2")
    mudam_m = [ch for ch, _, c, _ in linhas if c["mensal_52016"]["mudou"]]
    print(f"  celulas que mudam (mensal)                     : {', '.join(mudam_m) or 'nenhuma'}")
    if not aceite:
        regs_h = [c["horario_52016"]["arrependimento_eur_m2"] for _, _, c, _ in linhas]
        print(f"  decisao INVARIANTE ao metodo (52016-1 horario) : {24 - n_h}/24  🔮 razoes compostas")
        print(f"  arrependimento maximo (horario)                : {max(regs_h):.2f} EUR/m2")
    print(f"\n  MARGENS POR USO FINAL (forma fechada) — perturbacao relativa minima que troca a decisao")
    print(f"    {'celula':<15}{'AQS':>10}{'aquecimento':>13}{'arrefecimento':>15}"
          f"{'margem acumulada (kWh)':>25}")
    for chave, v in saida.items():
        m = v["margens_por_uso"]
        f = lambda x: (f"{100 * x:+.1f}%" if x is not None else "  —")
        print(f"    {chave:<15}{f(m['aqs']['min_abs']):>10}"
              f"{f(m['aquecimento']['min_abs']):>13}"
              f"{f(m['arrefecimento']['min_abs']):>15}"
              f"{v['margem_robustez_sazonal_kwh']:>25.0f}")

    print(f"\n  INTERVALO BILATERAL de invariancia por uso (r admissivel: 1+d_neg < r < 1+d_pos)")
    print(f"    {'celula':<15}{'AQS':>22}{'aquecimento':>22}{'arrefecimento':>22}")
    for chave, v in saida.items():
        m = v["margens_por_uso"]
        def g(par):
            lo = f"{1 + par['neg']:.2f}" if par["neg"] is not None else "0"
            hi = f"{1 + par['pos']:.2f}" if par["pos"] is not None else "inf"
            return f"({lo}, {hi})"
        print(f"    {chave:<15}{g(m['aqs']):>22}{g(m['aquecimento']):>22}"
              f"{g(m['arrefecimento']):>22}")

    crits = [abs(c) for _, _, _, c in linhas if c is not None]
    print(f"  deslocamento critico de N_ic: mediana {100 * sorted(crits)[len(crits) // 2]:.0f}% "
          f"· minimo {100 * min(crits):.1f}%  ({len(crits)}/24 com limiar dentro de ±300%)")

    # ---- (B) o preditor `margem_robustez` acerta? matriz de confusao ---------
    vp = vn = fp = fn = 0
    for chave, cel, cen, _ in linhas:
        for nome in cen:
            prev = cen[nome]["ingenuo"]["previsao_muda"]
            real = cen[nome]["mudou"]
            vp += prev and real
            vn += (not prev) and (not real)
            fp += prev and (not real)
            fn += (not prev) and real
    tot = vp + vn + fp + fn
    print(f"\n  PREDITOR |DeltaE| > margem_robustez  ({tot} casos = 24 celulas x "
          f"{tot // 24} cenario(s))")
    print(f"    acertos {vp + vn}/{tot} ({100 * (vp + vn) / tot:.1f}%) · "
          f"falsos positivos {fp} · falsos negativos {fn}")

    bics = [v["deslocamento_critico_biconditional_ok"] for v in saida.values()
            if v["deslocamento_critico_biconditional_ok"] is not None]
    ok_bic = bool(bics) and all(bics)
    print(f"\n  BICONDICIONAL da forma fechada do deslocamento critico: "
          f"{sum(bics)}/{len(bics)} celulas  {'PASS' if ok_bic else 'FAIL'}")

    # ---- controlo negativo ---------------------------------------------------
    print(f"\n{'=' * 100}\nCONTROLO NEGATIVO")
    alvo = next((c for _, c, cen, _ in linhas
                 if not cen["mensal_52016"]["mudou"]
                 and c["margem_robustez_kwh"] < float("inf")), None)
    if alvo is None:
        print("  SEM ALVO: nenhuma celula invariante com margem finita — teste vazio.")
        ok_cn = False
    else:
        curvas_base = _curvas_da_celula(alvo, declives, f0_tab, alvo["e_aqs"],
                                        alvo["e_aquecimento"], alvo["e_arrefecimento"])
        res_base = envolvente_inferior(curvas_base, alvo["e_total"])
        alvo_ip = min(res_base.ips, key=lambda ip: abs(ip - alvo["e_total"]))
        e_art = alvo_ip - 1.0 if alvo_ip < alvo["e_total"] else alvo_ip + 1.0
        venc_art = vencedor_em(res_base, e_art)
        ok_cn = venc_art != alvo["vencedor"]
        print(f"  celula {alvo['rb']}|{alvo['cidade']} (invariante, margem "
              f"{alvo['margem_robustez_kwh']:.0f} kWh): DeltaE artificial de "
              f"{e_art - alvo['e_total']:+.0f} kWh atravessa o IP -> vencedor "
              f"{alvo['vencedor']} -> {venc_art}   {'PASS' if ok_cn else 'FAIL'}")

    meta = {
        "tarefa": "T4 — robustez a' migracao de metodo (parecer Fable 5 §4)",
        "gerado": "2026-08-03",
        "fontes": {p: _sha256(p) for p in fontes},
        "lacuna_convencao_nic_a11_sobre_a13": {"min": min(razoes_base),
                                               "max": max(razoes_base)},
        "aviso_composicao_horaria": ("razoes do A13 e do A14 compostas; os ramos "
                                     "mensais dos dois artigos NAO partilham "
                                     "convencao — cenario horario e' indicativo"),
        "preditor_margem": {"acertos": vp + vn, "total": tot,
                            "falsos_positivos": fp, "falsos_negativos": fn},
        "controlo_negativo_ok": bool(ok_cn),
        "biconditional_forma_fechada_ok": bool(ok_bic),
    }
    if aceite:
        import datetime
        meta.update({
            "tarefa": "T4 mensal contra o A13 aceite (DECISOES_Artigo15 §33.1 (d))",
            "gerado": datetime.date.today().isoformat(),
            "modo": "a13_aceite_so_mensal",
            # caminhos com «/» em qualquer sistema: o ficheiro nao depende de onde correu
            "fontes": {c.replace(os.sep, "/"): s for c, s in fixadas},
            "fontes_hash": "SHA-256 com fins de linha normalizados (\\r\\n -> \\n); conferido antes de correr",
            "familia_coeficientes": "a do T4 historico (commit 01b4431, 02/08): so' a entrada do A13 muda",
            "celulas_que_mudam_mensal": mudam_m,
            "historico_nao_usar": "robustez_migracao_metodo.json (03/08): A13 do estado JBE; A14 superado (N27)",
        })
        meta.pop("aviso_composicao_horaria")
    if motor != "C0":
        meta = {"motor": motor_a11.etiqueta(), **meta,
                "migracao": "PREREGISTO_migracao_C2_2026-12-02.md (DECISOES_Artigo15 §35.13)"}
    dados = {"meta": meta, "celulas": saida}
    if gravar:
        os.makedirs(RESULTADOS, exist_ok=True)
        with open(caminho_saida, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        print(f"\nescrito: {caminho_saida}")
    print("=" * 100)
    print("T4 CONCLUIDA" if (ok_cn and ok_bic) else "T4 FALHOU — nao usar")
    return (0 if (ok_cn and ok_bic) else 1), dados


def _censurar_borda(dados: dict, tol: float = 1e-9) -> dict:
    """Copia de `dados` com as margens a menos de `tol` de d = -1 postas a None, so' para a regressao.

    ⚙ 02/12/2026: tres margens negativas de arrefecimento (RB4|Bragança, RB8|Bragança, RB8|Évora) caem em d = -1 em
    aritmetica exacta (a fronteira aberta de D, onde a necessidade se anula); em virgula flutuante saem -1 +/- 1e-14
    conforme o ambiente (Windows a 30/11: duas fora de D, None; VM a 02/12: as tres dentro). A regua, em aritmetica
    exacta, da-as como censuradas. A comparacao trata-as como censuradas; o calculo nao muda."""
    import copy
    d = copy.deepcopy(dados)
    for cel in d.get("celulas", {}).values():
        for m in (cel.get("margens_por_uso") or {}).values():
            if isinstance(m, dict) and isinstance(m.get("neg"), float) and abs(m["neg"] + 1.0) <= tol:
                m["neg"] = None
                if isinstance(m.get("min_abs"), float) and abs(m["min_abs"] + 1.0) <= tol:
                    m["min_abs"] = None
    return d


def main(argv=None) -> int:
    # [30/11/2026] Com a saida redirigida para ficheiro, o Windows usa cp1252 e o
    # «⛔» do relatorio rebentou a corrida (e410_t4.tmp). So' no script, nao no import.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)          # obrigatorio (02/12/2026, DECISOES §35.13)
    aceite = "--a13-aceite" in motor_a11.argv_sem_motor(argv)
    if not aceite:
        if motor != "C0":
            print("ABORTA: o T4 historico (A13 do estado JBE, A14 superado) nao se usa; em C2 so' --a13-aceite.")
            return 1
        with motor_a11.motor("C0"):
            return _executar("C0", False, True)[0]
    # 1) Regressao: em C0, o T4 mensal tem de ser o versionado (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        codigo, d0 = _executar("C0", True, False)
    if codigo:
        return codigo
    versionado = json.load(open(CAMINHO_SAIDA_ACEITE, encoding="utf-8"))
    dif = ea.diferencas(_censurar_borda(d0), _censurar_borda(versionado), rel=1e-12, ignorar=("gerado",))
    print(f"\nREGRESSAO C0 contra {os.path.basename(CAMINHO_SAIDA_ACEITE)}: {'IGUAL' if not dif else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif:
        print("ABORTA: o T4 mensal versionado nao se reproduz em C0 — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so' conferencia; nada gravado.")
        return 0
    # 2) Producao em C2.
    with motor_a11.motor(motor):
        codigo, _ = _executar(motor, True, True)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
