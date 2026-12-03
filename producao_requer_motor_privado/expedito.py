"""
Protótipo autónomo do NÚCLEO do procedimento expedito — e4-platform.

NÃO importa nada de `e4`. Existe para provar o algoritmo da envolvente inferior
antes de o ligar ao motor congelado do Artigo 11.

Modelo
------
Para um conjunto de sistemas x = (AQS, aquecimento, arrefecimento), qualquer dos
dois objetivos do Artigo 11 (FIN30 em EUR/m2, LC-GWP30 em kgCO2eq/m2) e' uma
funcao CONTINUA e AFIM POR TROCOS da necessidade de energia util acumulada E:

    F_x(E) = F0_x                          + b1_x * E                 , 0 <= E <= Ew
           = F_x(Ew)                       + b2_x * (E - Ew)          , Ew < E <= Ew+Eh
           = F_x(Ew+Eh)                    + b3_x * (E - Ew - Eh)     , E > Ew+Eh

onde F0_x e' a parcela fixa (investimento - valor residual + manutencao, em VAL;
ou carbono incorporado) e b_k = coeficiente de custo/impacto por kWh util do uso k,
ja' descontado e integrado no horizonte -> b_k = (soma_t D_t (1+g)^t C_k) / eta_k.

A curva otima para cada nivel de E e' a ENVOLVENTE INFERIOR das curvas de todos os
conjuntos candidatos. Os seus vertices sao os pontos de intersecao (IP).

Este ficheiro implementa a envolvente inferior de forma EXATA e verifica-a contra
uma varredura densa (controlo negativo incluido).
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field

TOL = 1e-9


@dataclass(frozen=True)
class CurvaExpedita:
    """Curva afim por trocos de um conjunto de sistemas, num dos eixos.

    GENERALIZADA (02/08, tarefa T2): `ruturas` e `declives` tem comprimento
    arbitrario (k ruturas, k+1 declives), ORDENADAS E CRESCENTES. O caso de dois
    pontos de rutura (Ew, Ew+Eh) do Artigo 11 e' o caso k=2; a nao-linearidade do
    solar termico (`res_aqs = min(prod_termica, n_aqs)`, Fase 0 §3.3) acrescenta
    UM ponto de rutura dentro do primeiro troco (o "joelho"), dando k=3 — sem
    alterar a logica do algoritmo, so' o comprimento das tuplas.
    """

    nome: str
    f0: float                 # parcela fixa (EUR/m2 ou kgCO2eq/m2)
    declives: tuple           # (b_0, b_1, ..., b_k) — k+1 declives
    ruturas: tuple            # (r_1, ..., r_k) — k pontos de rutura, crescentes

    def __post_init__(self) -> None:
        if len(self.declives) != len(self.ruturas) + 1:
            raise ValueError(
                f"{self.nome}: declives tem de ter len(ruturas)+1 elementos "
                f"({len(self.ruturas)} ruturas -> {len(self.ruturas) + 1} declives, "
                f"recebeu {len(self.declives)})"
            )
        if list(self.ruturas) != sorted(self.ruturas):
            raise ValueError(f"{self.nome}: ruturas tem de estar ordenadas e crescentes")

    def valor(self, e: float) -> float:
        idx = bisect.bisect_right(self.ruturas, e)
        v = self.f0
        prev = 0.0
        for i in range(idx):
            v += self.declives[i] * (self.ruturas[i] - prev)
            prev = self.ruturas[i]
        v += self.declives[idx] * (e - prev)
        return v

    def declive_em(self, e: float) -> float:
        idx = bisect.bisect_right(self.ruturas, e)
        return self.declives[idx]


@dataclass
class Trecho:
    """Um troco da envolvente inferior: [e_ini, e_fim] pertence a `vencedor`."""

    e_ini: float
    e_fim: float
    vencedor: str


@dataclass
class ResultadoExpedito:
    envolvente: list = field(default_factory=list)   # list[Trecho]
    ips: list = field(default_factory=list)          # abcissas dos vertices


def _intersecoes(a: CurvaExpedita, b: CurvaExpedita, e_max: float) -> list:
    """Abcissas onde duas curvas afins por trocos se cruzam, em (0, e_max)."""
    cortes = sorted({0.0, e_max, *a.ruturas, *b.ruturas})
    cortes = [c for c in cortes if 0.0 <= c <= e_max]
    saida = []
    for lo, hi in zip(cortes, cortes[1:]):
        if hi - lo <= TOL:
            continue
        m = 0.5 * (lo + hi)
        # dentro do intervalo ambas sao afins: d(e) = a(e) - b(e) e' afim
        da, db = a.declive_em(m), b.declive_em(m)
        d_lo = a.valor(lo) - b.valor(lo)
        decl = da - db
        if abs(decl) <= TOL:
            continue
        e = lo - d_lo / decl
        if lo + TOL < e < hi - TOL:
            saida.append(e)
    return saida


def envolvente_inferior(curvas: list, e_max: float) -> ResultadoExpedito:
    """Envolvente inferior exata de um conjunto de curvas afins por trocos.

    Complexidade O(n^2) em candidatos + O(n) por candidato. Para n na ordem das
    centenas de conjuntos de sistemas e' instantaneo.
    """
    if not curvas:
        raise ValueError("nenhuma curva fornecida")
    candidatos = {0.0, e_max}
    for c in curvas:
        candidatos.update(r for r in c.ruturas if 0.0 < r < e_max)
    for i, a in enumerate(curvas):
        for b in curvas[i + 1:]:
            candidatos.update(_intersecoes(a, b, e_max))
    pontos = sorted(candidatos)

    trechos = []
    for lo, hi in zip(pontos, pontos[1:]):
        if hi - lo <= TOL:
            continue
        m = 0.5 * (lo + hi)
        vencedor = min(curvas, key=lambda c: (c.valor(m), c.nome)).nome
        if trechos and trechos[-1].vencedor == vencedor:
            trechos[-1].e_fim = hi
        else:
            trechos.append(Trecho(lo, hi, vencedor))
    ips = [t.e_ini for t in trechos[1:]]
    return ResultadoExpedito(envolvente=trechos, ips=ips)


def vencedor_em(res: ResultadoExpedito, e: float) -> str:
    for t in res.envolvente:
        if t.e_ini - TOL <= e <= t.e_fim + TOL:
            return t.vencedor
    raise ValueError(f"E={e} fora do dominio da envolvente")


def margem_robustez(res: ResultadoExpedito, e: float) -> float:
    """Distancia, em kWh/m2.a de energia util, ate ao IP mais proximo.

    E' a metrica que diz se a escolha de sistemas e' robusta a incerteza na
    estimativa das necessidades (envolvente, ocupacao, clima). Margem grande =
    a escolha nao muda mesmo que E se desloque muito.
    """
    if not res.ips:
        return float("inf")
    return min(abs(e - ip) for ip in res.ips)


def margens_por_uso(curvas: list, e_por_uso: tuple) -> dict:
    """⭐ MARGEM DE ROBUSTEZ POR USO FINAL, BILATERAL, em forma fechada.

    `margem_robustez` mede a distancia ao IP mais proximo **ao longo do eixo
    acumulado**, o que equivale a supor que toda a perturbacao entra pelo ULTIMO
    uso. Se a perturbacao entrar por um uso intermedio — que e' o caso realista
    (erro na estimativa das necessidades de aquecimento, migracao de metodo de
    calculo, ocupacao diferente) — a margem correta e' outra, porque as curvas
    concorrentes tambem se deslocam, cada uma com o seu declive nesse uso.

    Com um troco por uso, o ponto de operacao esta' SEMPRE no ultimo troco (a
    energia do ultimo uso e' positiva), logo o valor de cada curva e'

        V_x = F0_x + sum_u b_u,x * E_u                       — AFIM em cada E_u

    e o limiar de troca face ao concorrente j, quando E_u e' escalado por r, e'

        d_j = (V_w - V_j) / ((b_u,j - b_u,w) * E_u)

    ⛔ O LIMIAR E' BILATERAL. O vencedor `w` cai assim que QUALQUER concorrente o
    ultrapassa, e os concorrentes distribuem-se pelos DOIS lados de r=1. A regiao
    onde `w` se mantem e' a INTERSECCAO dos semi-eixos:

        1 + d_neg  <  r  <  1 + d_pos

    com `d_neg` = maior dos limiares negativos e `d_pos` = menor dos positivos.
    Guardar so' um deles deixa o lado oposto sem previsao — foi o defeito de
    03/08/2026, que custou 62 falsas invariancias no eixo do AQS.

    Parametros
    ----------
    curvas     : list[CurvaExpedita] com nomes distintos, todas com UM troco por
                 uso (`len(declives) == len(e_por_uso)`) e as mesmas ruturas,
                 iguais aos acumulados de `e_por_uso[:-1]`.
    e_por_uso  : tuple de energias uteis por uso, na ordem dos trocos.

    Devolve
    -------
    {u: {"neg", "pos", "min_abs", "intervalo"}} para cada indice de uso u.
    `min_abs` e' o limiar de menor modulo (a leitura escalar antiga);
    `intervalo` e' (1+d_neg, 1+d_pos), com 0.0 e math.inf onde nao houver limiar.

    ⚠️ Levanta ValueError se alguma curva tiver mais trocos do que usos — e' o
    caso do "joelho" do solar termico, em que V_x deixa de ser afim no eixo desse
    uso e a forma fechada precisa de verificacao de pertenca ao segmento. Falhar
    alto e' deliberado: dar um numero errado em silencio seria pior.
    """
    if not curvas:
        raise ValueError("nenhuma curva fornecida")
    n = len(e_por_uso)
    if n < 1 or any(e <= 0.0 for e in e_por_uso):
        raise ValueError("e_por_uso tem de ter energias estritamente positivas")
    nomes = [c.nome for c in curvas]
    if len(set(nomes)) != len(nomes):
        raise ValueError("as curvas tem de ter nomes distintos")

    acumulado, corte = [], 0.0
    for e in e_por_uso[:-1]:
        corte += e
        acumulado.append(corte)
    for c in curvas:
        if len(c.declives) != n:
            raise ValueError(
                f"{c.nome}: {len(c.declives)} trocos para {n} usos. A forma "
                f"fechada bilateral exige UM troco por uso; com um troco extra "
                f"(joelho) V_x deixa de ser afim nesse eixo e o limiar precisa "
                f"de verificacao de pertenca ao segmento.")
        if len(c.ruturas) != len(acumulado) or any(
                abs(a - b) > TOL for a, b in zip(c.ruturas, acumulado)):
            raise ValueError(
                f"{c.nome}: ruturas {c.ruturas} nao coincidem com os acumulados "
                f"de e_por_uso {tuple(acumulado)}")

    v0 = {c.nome: c.f0 + sum(c.declives[u] * e_por_uso[u] for u in range(n))
          for c in curvas}
    b = {c.nome: c.declives for c in curvas}
    w = min(curvas, key=lambda c: (v0[c.nome], c.nome)).nome

    saida = {}
    for u in range(n):
        d_neg = d_pos = None
        for nome in v0:
            if nome == w:
                continue
            ds = (b[nome][u] - b[w][u]) * e_por_uso[u]
            if abs(ds) <= TOL:
                continue
            d = (v0[w] - v0[nome]) / ds
            if abs(d) <= TOL or 1.0 + d <= 0.0:
                continue
            if d > 0.0:
                d_pos = d if d_pos is None or d < d_pos else d_pos
            else:
                d_neg = d if d_neg is None or d > d_neg else d_neg
        cands = [x for x in (d_neg, d_pos) if x is not None]
        saida[u] = {
            "neg": d_neg, "pos": d_pos,
            "min_abs": min(cands, key=abs) if cands else None,
            "intervalo": (1.0 + d_neg if d_neg is not None else 0.0,
                          1.0 + d_pos if d_pos is not None else float("inf")),
        }
    saida["vencedor"] = w
    return saida


# --------------------------------------------------------------------------
# Autoteste: envolvente exata vs varredura densa, + controlo negativo
# --------------------------------------------------------------------------

def _varredura(curvas: list, e_max: float, n: int = 200_001) -> list:
    passo = e_max / (n - 1)
    return [min(curvas, key=lambda c: (c.valor(i * passo), c.nome)).nome
            for i in range(n)]


def _autoteste() -> int:
    import random

    falhas = 0
    aleat = random.Random(42)

    for ensaio in range(30):
        ew = aleat.uniform(5, 40)
        eh = aleat.uniform(5, 60)
        ruturas = (ew, ew + eh)
        e_max = ew + eh + aleat.uniform(5, 30)
        curvas = [
            CurvaExpedita(
                nome=f"S{i}",
                f0=aleat.uniform(0, 400),
                declives=(aleat.uniform(0.5, 6.0),
                          aleat.uniform(0.5, 6.0),
                          aleat.uniform(0.5, 6.0)),
                ruturas=ruturas,
            )
            for i in range(aleat.randint(3, 8))
        ]
        res = envolvente_inferior(curvas, e_max)
        varr = _varredura(curvas, e_max, 20_001)
        passo = e_max / 20_000
        erros = 0
        for i, esperado in enumerate(varr):
            e = i * passo
            obtido = vencedor_em(res, e)
            if obtido != esperado:
                # so' conta se nao estiver colado a um IP (empate numerico)
                if margem_robustez(res, e) > 2 * passo:
                    erros += 1
        if erros:
            print(f"  FAIL ensaio {ensaio}: {erros} discordancias")
            falhas += 1

    print(f"[1] envolvente exata vs varredura densa (30 ensaios): "
          f"{'PASS' if falhas == 0 else 'FAIL'}")

    # caso deterministico documentado: duas curvas com um unico IP conhecido
    a = CurvaExpedita("caro_eficiente", f0=6000.0, declives=(1.0, 0.5, 0.5), ruturas=(2000.0, 5000.0))
    b = CurvaExpedita("barato_ineficiente", f0=1500.0, declives=(2.0, 2.0, 2.0), ruturas=(2000.0, 5000.0))
    # troco 1: 6000+E vs 1500+2E -> IP em E=4500 (fora do troco 1, logo nao conta)
    # troco 2: a(2000)=8000, b(2000)=5500; 8000+0.5(E-2000) = 5500+2(E-2000)
    #          -> 2500 = 1.5 (E-2000) -> E = 2000+1666.667 = 3666.667
    res2 = envolvente_inferior([a, b], 8000.0)
    ip_esperado = 2000.0 + 2500.0 / 1.5
    ok2 = (len(res2.ips) == 1 and abs(res2.ips[0] - ip_esperado) < 1e-6
           and vencedor_em(res2, 1000.0) == "barato_ineficiente"
           and vencedor_em(res2, 7000.0) == "caro_eficiente")
    print(f"[2] IP analitico ({ip_esperado:.4f}): {'PASS' if ok2 else 'FAIL'} "
          f"-> obtido {res2.ips}")
    falhas += 0 if ok2 else 1

    # CONTROLO NEGATIVO: perturbar um declive tem de mudar o IP de forma detetavel
    b_pert = CurvaExpedita("barato_ineficiente", f0=1500.0,
                           declives=(2.0, 2.0 + 1e-3, 2.0), ruturas=(2000.0, 5000.0))
    res3 = envolvente_inferior([a, b_pert], 8000.0)
    mudou = abs(res3.ips[0] - ip_esperado) > 1e-6
    print(f"[3] controlo negativo (perturbacao +1e-3 no declive): "
          f"{'PASS' if mudou else 'FAIL'} -> IP {res3.ips[0]:.4f}")
    falhas += 0 if mudou else 1

    # margem de robustez
    m = margem_robustez(res2, 3600.0)
    ok4 = abs(m - abs(3600.0 - ip_esperado)) < 1e-9
    print(f"[4] margem de robustez em E=3600: {'PASS' if ok4 else 'FAIL'} "
          f"-> {m:.4f} kWh")
    falhas += 0 if ok4 else 1

    # [5] GENERALIZACAO (T2, 02/08): curva com TRES pontos de rutura (o "joelho"
    # do solar termico dentro do primeiro troco).
    com_joelho = CurvaExpedita(
        "com_joelho", f0=3000.0, declives=(0.5, 3.0, 1.8, 1.2),
        ruturas=(800.0, 2000.0, 5000.0),          # joelho em 800, depois Ew=2000, Ew+Eh=5000
    )
    sem_joelho = CurvaExpedita(
        "sem_joelho", f0=4200.0, declives=(2.2, 1.8, 1.2),
        ruturas=(2000.0, 5000.0),
    )
    res5 = envolvente_inferior([com_joelho, sem_joelho], 8000.0)
    antes = com_joelho.valor(750.0) < sem_joelho.valor(750.0)
    depois_do_joelho_pode_inverter = com_joelho.declive_em(850.0) > sem_joelho.declive_em(850.0)
    ok5 = (antes and depois_do_joelho_pode_inverter
           and vencedor_em(res5, 750.0) == "com_joelho")
    print(f"\n[5] curva com joelho (3 ruturas) reconhecida pela envolvente generalizada: "
          f"{'PASS' if ok5 else 'FAIL'} -> IPs {res5.ips}")
    falhas += 0 if ok5 else 1

    # controlo negativo do joelho: ruturas desordenadas TEM de ser rejeitadas
    rejeitou = False
    try:
        CurvaExpedita("invalida", f0=0.0, declives=(1.0, 1.0, 1.0), ruturas=(500.0, 200.0))
    except ValueError:
        rejeitou = True
    print(f"[6] controlo negativo: ruturas desordenadas sao rejeitadas: "
          f"{'PASS' if rejeitou else 'FAIL'}")
    falhas += 0 if rejeitou else 1

    # [7] TAREFA T1 (parecer do Fable 5, F-a): o teste [5] acima verifica
    # PRE-CONDICOES do joelho, nao CONSEQUENCIAS — passa mesmo que a logica de
    # ruturas com k=3 seja ignorada, porque a diferenca de F0 (3000 vs 4200) ja'
    # decide o vencedor em E=750. Este caso e' construido para que o joelho, e so'
    # o joelho, INVERTA o vencedor dentro do dominio.
    #
    #   com_joelho : f0=3000, joelho em 1260 (solar termico, Fase 0 §3.3)
    #   sem_joelho : f0=3400, sem joelho
    #   E_teste = 1800 (depois do joelho, ANTES da 1.a rutura Ew=2000)
    #
    #   com joelho    : 3000 + 0.20*1260 + 3.00*(1800-1260) = 4872  -> perde
    #   sem o joelho  : 3000 + 0.20*1800                    = 3360  -> ganha
    #   sem_joelho    : 3400 + 0.60*1800                    = 4480
    #
    # Logo o vencedor em E=1800 e' `sem_joelho` SE a rutura de 1260 for honrada, e
    # `com_joelho` se for ignorada. O controlo negativo e' a MESMA curva sem a
    # rutura: tem de dar o vencedor OPOSTO no MESMO E.
    E_TESTE = 1800.0
    joelho = CurvaExpedita(
        "com_joelho_t1", f0=3000.0, declives=(0.20, 3.00, 1.80, 1.20),
        ruturas=(1260.0, 2000.0, 5000.0),
    )
    plano = CurvaExpedita(
        "sem_joelho_t1", f0=3400.0, declives=(0.60, 1.80, 1.20),
        ruturas=(2000.0, 5000.0),
    )
    res7 = envolvente_inferior([joelho, plano], 8000.0)
    venc_com = vencedor_em(res7, E_TESTE)

    # controlo negativo: a mesma curva SEM a rutura do joelho (declive inicial
    # prolongado) tem de inverter o vencedor no mesmo ponto de operacao
    joelho_desativado = CurvaExpedita(
        "com_joelho_t1", f0=3000.0, declives=(0.20, 1.80, 1.20),
        ruturas=(2000.0, 5000.0),
    )
    res7n = envolvente_inferior([joelho_desativado, plano], 8000.0)
    venc_sem = vencedor_em(res7n, E_TESTE)

    # o IP analitico: 3000+0.20*1260+3.00*(E-1260) = 3400+0.60*E -> E = 3928/2.4
    ip7 = 3928.0 / 2.4
    tem_ip = any(abs(x - ip7) < 1e-6 for x in res7.ips)

    ok7 = (venc_com == "sem_joelho_t1"          # o joelho inverte o vencedor
           and venc_sem == "com_joelho_t1"      # sem joelho, o vencedor e' o oposto
           and tem_ip                           # e o IP do joelho esta' na envolvente
           and abs(joelho.valor(E_TESTE) - 4872.0) < 1e-9)
    print(f"[7] joelho INVERTE o vencedor em E={E_TESTE:.0f} "
          f"(com joelho -> {venc_com}; sem joelho -> {venc_sem}; "
          f"IP {ip7:.4f} {'presente' if tem_ip else 'AUSENTE'}): "
          f"{'PASS' if ok7 else 'FAIL'}")
    falhas += 0 if ok7 else 1

    # ---------------------------------------------------------------- [8][9]
    # margens_por_uso: preditor exato, biconditional na fronteira, e controlo
    # negativo. 20 instancias aleatorias x 3 usos x 60 sorteios = 3600 previsoes.
    def _venc_perturbado(cur, e_uso, u, r):
        e = list(e_uso)
        e[u] = e_uso[u] * r
        return min(cur, key=lambda c: (c.f0 + sum(c.declives[k] * e[k]
                                                  for k in range(len(e))),
                                       c.nome)).nome

    n_ok = n_tot = n_cn = 0
    bic_ok = bic_tot = 0
    for ensaio in range(20):
        e_uso = tuple(aleat.uniform(200, 4000) for _ in range(3))
        rut = (e_uso[0], e_uso[0] + e_uso[1])
        cur = [CurvaExpedita(nome=f"C{i}", f0=aleat.uniform(50, 250),
                             declives=tuple(aleat.uniform(0.02, 0.12)
                                            for _ in range(3)),
                             ruturas=rut)
               for i in range(aleat.randint(4, 12))]
        marg = margens_por_uso(cur, e_uso)
        w = marg["vencedor"]
        for u in range(3):
            par = marg[u]
            lo, hi = par["intervalo"]
            for _ in range(60):
                r = aleat.uniform(0.2, 3.0)
                real = _venc_perturbado(cur, e_uso, u, r) != w
                if (not (lo < r < hi)) == real:
                    n_ok += 1
                n_tot += 1
                # controlo negativo: limiares alargados 30%
                lo_cn = 1.0 + (lo - 1.0) * 1.3
                hi_cn = 1.0 + (hi - 1.0) * 1.3 if hi != float("inf") else hi
                if (not (lo_cn < r < hi_cn)) == real:
                    n_cn += 1
            # biconditional: a ±0,001% de cada limiar finito
            for lado in ("neg", "pos"):
                d = par[lado]
                if d is None:
                    continue
                for eps, espera in ((-1e-5, False), (+1e-5, True)):
                    rr = 1.0 + d * (1.0 + eps)
                    if rr <= 0.0:
                        continue
                    bic_tot += 1
                    if (_venc_perturbado(cur, e_uso, u, rr) != w) == espera:
                        bic_ok += 1

    ok8 = (n_ok == n_tot) and (bic_ok == bic_tot) and bic_tot > 0
    print(f"[8] margens_por_uso bilateral: preditor {n_ok}/{n_tot} · "
          f"biconditional na fronteira {bic_ok}/{bic_tot}: "
          f"{'PASS' if ok8 else 'FAIL'}")
    falhas += 0 if ok8 else 1

    ok9 = n_cn < n_ok
    print(f"[9] controlo negativo das margens (limiares alargados 30%): "
          f"{n_cn}/{n_tot} < {n_ok}/{n_tot}: {'PASS' if ok9 else 'FAIL (teste cego)'}")
    falhas += 0 if ok9 else 1

    # ------------------------------------------------------------------ [10]
    # o joelho tem de falhar ALTO, nao em silencio
    try:
        margens_por_uso(
            [CurvaExpedita("j", f0=100.0, declives=(0.1, 0.2, 0.3, 0.4),
                           ruturas=(500.0, 1000.0, 2000.0)),
             CurvaExpedita("k", f0=120.0, declives=(0.1, 0.2, 0.3, 0.4),
                           ruturas=(500.0, 1000.0, 2000.0))],
            (500.0, 500.0, 1000.0))
        ok10 = False
    except ValueError:
        ok10 = True
    print(f"[10] curva com joelho (4 trocos, 3 usos) rejeitada com ValueError: "
          f"{'PASS' if ok10 else 'FAIL'}")
    falhas += 0 if ok10 else 1

    print(f"\n{'TODOS OS TESTES PASSAM' if falhas == 0 else f'{falhas} FALHAS'}")
    return falhas


if __name__ == "__main__":
    raise SystemExit(_autoteste())
