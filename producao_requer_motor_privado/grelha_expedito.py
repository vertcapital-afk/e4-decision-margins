"""
studies/a15_expedito/grelha_expedito.py — TAREFA T2 (briefing 02/08/2026).

Constroi, para cada uma das 24 celulas (8 RB x 3 cidades), a envolvente inferior
dos 320 triplos de sistemas (AQS x Aquecimento x Arrefecimento), usando a tabela
de coeficientes da T1 (`coeficientes_expedito_declives.csv` /
`..._f0.csv`) e o nucleo algoritmico generalizado de `expedito.py`.

⛔ NAO compara com os pacotes custo-otimos do sweep do Artigo 11 — essa e' a
   verificacao V2 e esta' SUSPENSA ate' `[D6-a11-frentes]` ser decidido (Fase 0,
   §4 do relatorio). Esta tarefa produz a grelha e para', como instruido.

DUAS VERIFICACOES DE ACEITACAO (briefing §5.3), NENHUMA envolve o sweep:
  (i)  o vencedor da envolvente reconstruido bate com o motor do eixo (< 1e-9
       para fin30 [EUR/m2]; a mesma tolerancia para lcgwp30 [kgCO2eq/m2]);
  (ii) o vencedor da envolvente coincide com o minimo por ENUMERACAO DIRETA dos
       320 triplos naquela celula (320 avaliacoes diretas do motor, sem atalho).

Envolvente/STPV/iluminacao fixados em BAU (indice 0), a mesma convencao da tabela
F0 da T1 — logo NAO ha' joelho de solar termico nesta grelha (STPV=0 => sem
producao termica). Ver `expedito.py` para o caso generalizado com joelho.

⛔ EIXO (09/08/2026, T-C2). Os DOIS CSV da T1 ja' trazem as duas grandezas lado
   a lado (colunas `b_fin30_eur_por_kwh_util`/`b_lcgwp30_kg_por_kwh_util` e
   `f0_fin30_eur_m2`/`f0_lcgwp30_kg_m2`) — nao ha' um CSV por eixo, ha' uma
   coluna por eixo no mesmo CSV. `--eixo` escolhe a coluna a ler E o avaliador
   contra o qual se verifica; nao ha' omissao, porque um default silencioso
   aqui e' exatamente o que fabricou o eixo de carbono nao-verificavel que esta
   tarefa repos. Ver `TERCEIRA ARMADILHA` em `coeficientes_expedito.py`: o
   avaliador do carbono e' SEMPRE `avaliar_lcgwp30_decisao` com a trajetoria
   DGEG2025 — nunca o default constante de `carbono.avaliar_lcgwp30`.

⛔ MOTOR (02/12/2026, DECISOES_Artigo15 §35.13; PREREGISTO_migracao_C2_2026-12-02.md §4, linha 1). O A15 passa
   para a configuracao C2 do A11 aceite (absortancia da parede 0,40; desvao 0; lambda da Tabela S5), aplicada SO'
   por `motor_a11.motor("C2")` (studies/a11_custo_otimo). `--motor C0|C2` e' obrigatorio, sem omissao.
   - `--motor C0`: reconstroi a grelha e confere-a contra o versionado (`grelha_expedito.json`, historico C0). Nao
     grava nada.
   - `--motor C2`: faz primeiro essa mesma regressao em C0 (aborta se o versionado nao se reproduzir) e so' depois
     constroi em C2 e grava `grelha_expedito_C2.json`, com a etiqueta do motor em cada celula (`motor`), que os
     consumidores conferem com `motor_a11.exigir`.
   Os coeficientes F0 e os declives sao os mesmos nas duas configuracoes (⚙ 02/12: validos em C2 a 2,2e-15; a
   guarda `tests/test_a15_coeficientes_c2.py` confere-o nas 24 celulas).

Nao toca em src/e4/. Escreve APENAS em studies/a15_expedito/resultados/.

Uso:  py studies\\a15_expedito\\grelha_expedito.py --eixo fin30 --motor C2
      py studies\\a15_expedito\\grelha_expedito.py --eixo fin30 --motor C0      (so' confere)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from itertools import product

sys.path.insert(0, os.path.dirname(__file__))
from expedito import CurvaExpedita, envolvente_inferior, margem_robustez, vencedor_em  # noqa: E402

from e4.extrapolacao import cidades
from e4.finance import avaliar_fin30
from e4.matriz_nacional import RB_SPECS as _RB_LISTA
from e4.medidas import AQS, AQUECIMENTO, ARREFECIMENTO, Pacote, usos_renovados
from e4.pconv import avaliar_lcgwp30_decisao, construir_trajetoria

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "a11_custo_otimo"))
import motor_a11  # noqa: E402  (configuracao do motor do A11: o unico sitio onde C2 se aplica)

RB_SPECS = {s.rb: s for s in _RB_LISTA}
CIDADES = cidades("DGEG2025")
ORDEM_CIDADES = ("Coimbra", "Bragança", "Évora")

RESULTADOS = os.path.join("studies", "a15_expedito", "resultados")
CAMINHO_DECLIVES = os.path.join(RESULTADOS, "coeficientes_expedito_declives.csv")
CAMINHO_F0 = os.path.join(RESULTADOS, "coeficientes_expedito_f0.csv")

# ⛔ TERCEIRA ARMADILHA (herdada de coeficientes_expedito.py) — o avaliador do
# carbono e' SEMPRE avaliar_lcgwp30_decisao com a trajetoria DGEG2025 explicita.
_TRAJETORIA = construir_trajetoria()
_EF_ANO0 = _TRAJETORIA(0)

# Um eixo = (coluna do declive, coluna do F0, ficheiro de saida, chave no top3).
# As colunas sao lidas do MESMO par de CSV da T1 — nao ha' CSV por eixo. Mesma
# convencao de tabela EIXOS de tests/test_api_paridade_expedito.py (regra 20:
# nao transcrever numeros; aqui transcreve-se ESTRUTURA de um ficheiro ja'
# provado, o que e' diferente — a prova-mestra do §1.2 do handoff confirma-a).
EIXOS = {
    "fin30": {
        "campo_declive": "b_fin30_eur_por_kwh_util",
        "campo_f0": "f0_fin30_eur_m2",
        "saida": "grelha_expedito.json",
        "saida_C2": "grelha_expedito_C2.json",
        "chave_top3": "fin30_expedito_m2",
    },
    "lcgwp30": {
        "campo_declive": "b_lcgwp30_kg_por_kwh_util",
        "campo_f0": "f0_lcgwp30_kg_m2",
        "saida": "grelha_expedito_lcgwp30.json",
        "saida_C2": "grelha_expedito_lcgwp30_C2.json",
        "chave_top3": "lcgwp30_expedito_m2",
    },
}

TOL = 1e-9


def _carregar_declives(campo: str) -> dict:
    """⛔ `campo` e' obrigatorio, sem omissao — ver aviso de eixo no cabecalho."""
    with open(CAMINHO_DECLIVES, encoding="utf-8") as f:
        linhas = [l for l in f if not l.startswith("#")]
    tabela = {}
    for row in csv.DictReader(linhas):
        chave = (row["categoria"], int(row["posicao"]), row["grupo"])
        tabela[chave] = float(row[campo])
    return tabela


def _carregar_f0(campo: str) -> dict:
    """⛔ `campo` e' obrigatorio, sem omissao — ver aviso de eixo no cabecalho."""
    with open(CAMINHO_F0, encoding="utf-8") as f:
        linhas = [l for l in f if not l.startswith("#")]
    tabela = {}
    for row in csv.DictReader(linhas):
        chave = (row["rb"], int(row["aqs"]), int(row["aquecimento"]), int(row["arrefecimento"]))
        tabela[chave] = float(row[campo])
    return tabela


def _grupo_de(rb: str) -> str:
    return "rb4_rb8" if RB_SPECS[rb].instalado_rb4_rb8 else "geral"


def _b(declives: dict, categoria: str, idx: int, grupo: str) -> float:
    chave_grupo = grupo if idx == 0 and categoria in ("aquecimento", "arrefecimento") else "geral"
    return declives[(categoria, idx, chave_grupo)]


def _avaliar_motor(eixo: str, s, c, p: Pacote) -> float:
    """Valor de referencia do motor congelado, no eixo pedido, em unidade/m2.

    ⛔ Para lcgwp30, o avaliador e' SEMPRE avaliar_lcgwp30_decisao com a
    trajetoria DGEG2025 explicita — nunca o default de carbono.avaliar_lcgwp30
    (TERCEIRA ARMADILHA, ver cabecalho)."""
    if eixo == "fin30":
        return avaliar_fin30(s, c, p)["fin30_m2"]
    if eixo == "lcgwp30":
        return avaliar_lcgwp30_decisao(s, c, p, ef=_EF_ANO0,
                                       ef_trajetoria=_TRAJETORIA)["lcgwp30_m2"]
    raise ValueError(f"eixo desconhecido: {eixo!r}")


def construir_celula(rb: str, cidade_nome: str, declives: dict, f0_tab: dict,
                     chave_top3: str) -> dict:
    s, c = RB_SPECS[rb], CIDADES[cidade_nome]
    grupo = _grupo_de(rb)

    usos = usos_renovados(s, c, Pacote(), 1.0)
    e_aqs = next(u.util_kwh for u in usos if u.nome == "AQS")
    e_aq = next(u.util_kwh for u in usos if u.nome == "Aquecimento")
    e_ar = next(u.util_kwh for u in usos if u.nome == "Arrefecimento")
    e_total = e_aqs + e_aq + e_ar

    curvas = []
    for i_aqs, i_aq, i_ar in product(range(len(AQS)), range(len(AQUECIMENTO)),
                                     range(len(ARREFECIMENTO))):
        b_aqs = _b(declives, "aqs", i_aqs, grupo)
        b_aq = _b(declives, "aquecimento", i_aq, grupo)
        b_ar = _b(declives, "arrefecimento", i_ar, grupo)
        f0_total = f0_tab[(rb, i_aqs, i_aq, i_ar)] * s.area_util
        curvas.append(CurvaExpedita(
            nome=f"{i_aqs}-{i_aq}-{i_ar}", f0=f0_total,
            declives=(b_aqs, b_aq, b_ar), ruturas=(e_aqs, e_aqs + e_aq),
        ))

    res = envolvente_inferior(curvas, e_total)
    vencedor_nome = vencedor_em(res, e_total)
    margem = margem_robustez(res, e_total)

    ordenadas = sorted(curvas, key=lambda cv: cv.valor(e_total))
    top3 = [{"triplo": cv.nome, chave_top3: cv.valor(e_total) / s.area_util}
            for cv in ordenadas[:3]]

    return {
        "rb": rb, "cidade": cidade_nome, "grupo": grupo, "area_util": s.area_util,
        "e_aqs": e_aqs, "e_aquecimento": e_aq, "e_arrefecimento": e_ar, "e_total": e_total,
        "vencedor": vencedor_nome, "top3": top3,
        "ips": res.ips, "margem_robustez_kwh": margem,
        "n_trocos_envolvente": len(res.envolvente),
    }


def verificar_celula(cel: dict, eixo: str, chave_top3: str) -> tuple[bool, bool, str]:
    """(i) reconstrucao == motor ; (ii) vencedor == minimo por enumeracao direta."""
    rb, cid = cel["rb"], cel["cidade"]
    s, c = RB_SPECS[rb], CIDADES[cid]
    i_aqs, i_aq, i_ar = (int(x) for x in cel["vencedor"].split("-"))
    p = Pacote(aqs=i_aqs, aquecimento=i_aq, arrefecimento=i_ar)

    esperado = _avaliar_motor(eixo, s, c, p)
    obtido = cel["top3"][0][chave_top3]
    ok_i = abs(obtido - esperado) < TOL

    melhor_direto, melhor_valor = None, float("inf")
    for j_aqs, j_aq, j_ar in product(range(len(AQS)), range(len(AQUECIMENTO)),
                                     range(len(ARREFECIMENTO))):
        q = Pacote(aqs=j_aqs, aquecimento=j_aq, arrefecimento=j_ar)
        v = _avaliar_motor(eixo, s, c, q)
        if v < melhor_valor:
            melhor_valor, melhor_direto = v, f"{j_aqs}-{j_aq}-{j_ar}"
    ok_ii = melhor_direto == cel["vencedor"]

    detalhe = "" if (ok_i and ok_ii) else (
        f"reconstrucao {'FALHA' if not ok_i else 'ok'} "
        f"(esperado {esperado:.6f}, obtido {obtido:.6f}); "
        f"enumeracao {'FALHA' if not ok_ii else 'ok'} "
        f"(direto={melhor_direto} val={melhor_valor:.6f}, "
        f"envolvente={cel['vencedor']} val={obtido:.6f})"
    )
    return ok_i, ok_ii, detalhe


def construir_grelha(eixo: str, declives: dict, f0_tab: dict, chave_top3: str, rotulo: str) -> tuple[dict, int]:
    """As 24 celulas no motor ACTIVO, com as verificacoes (i) e (ii). Devolve (grelha, n.º de celulas com falha)."""
    print("=" * 90)
    print(f"TAREFA T2 — grelha das 24 celulas, envolvente inferior de 320 triplos (eixo={eixo}, motor={rotulo})")
    print("=" * 90)
    print(f"\n{'celula':<15}{'E_total':>9}{'vencedor':>10}{chave_top3:>20}"
          f"{'margem':>9}{'IPs':>6}  (i)  (ii)")
    print("-" * 90)
    grelha, falhas = {}, 0
    for rb in RB_SPECS:
        for cidade_nome in ORDEM_CIDADES:
            cel = construir_celula(rb, cidade_nome, declives, f0_tab, chave_top3)
            ok_i, ok_ii, detalhe = verificar_celula(cel, eixo, chave_top3)
            cel["verificacao"] = {"i_reconstrucao_ok": ok_i, "ii_enumeracao_ok": ok_ii}
            grelha[f"{rb}|{cidade_nome}"] = cel
            print(f"{rb + '|' + cidade_nome:<15}{cel['e_total']:>9.0f}"
                  f"{cel['vencedor']:>10}{cel['top3'][0][chave_top3]:>20.2f}"
                  f"{cel['margem_robustez_kwh']:>9.0f}{len(cel['ips']):>6}"
                  f"  {'OK' if ok_i else 'X '}   {'OK' if ok_ii else 'X '}")
            if not (ok_i and ok_ii):
                print(f"    -> {detalhe}")
                falhas += 1
    print("-" * 90)
    ok = sum(1 for c in grelha.values() if c['verificacao']['i_reconstrucao_ok'] and c['verificacao']['ii_enumeracao_ok'])
    print(f"celulas totalmente OK (i) e (ii)     : {ok}/24")
    return grelha, falhas


def _perto(a: float, b: float, rel: float = 1e-12) -> bool:
    return abs(a - b) <= rel * max(1.0, abs(a), abs(b))


def comparar_com_versionado(grelha: dict, versionado: dict, chave_top3: str) -> list[str]:
    """Diferencas entre uma grelha reconstruida e a versionada: celulas, vencedores, tres melhores, necessidades e
    custos (relativo 1e-12; o versionado foi gravado noutra maquina)."""
    dif = []
    if sorted(grelha) != sorted(versionado):
        return [f"celulas diferentes: {sorted(set(grelha) ^ set(versionado))}"]
    for k in grelha:
        a, b = grelha[k], versionado[k]
        if a["vencedor"] != b["vencedor"]:
            dif.append(f"{k}: vencedor {a['vencedor']} != {b['vencedor']}")
        if [x["triplo"] for x in a["top3"]] != [x["triplo"] for x in b["top3"]]:
            dif.append(f"{k}: tres melhores diferentes")
        for campo in ("e_aqs", "e_aquecimento", "e_arrefecimento", "area_util"):
            if not _perto(a[campo], b[campo]):
                dif.append(f"{k}: {campo} {a[campo]!r} != {b[campo]!r}")
        for x, y in zip(a["top3"], b["top3"]):
            if not _perto(x[chave_top3], y[chave_top3]):
                dif.append(f"{k}: {x['triplo']} {x[chave_top3]!r} != {y[chave_top3]!r}")
    return dif


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    motor = motor_a11.motor_do_argv(argv)          # obrigatorio; aborta sem ele
    ap = argparse.ArgumentParser()
    ap.add_argument("--eixo", choices=tuple(EIXOS), required=True,
                    help="⛔ obrigatorio, sem omissao — ver aviso no cabecalho")
    args = ap.parse_args(motor_a11.argv_sem_motor(argv))
    eixo = args.eixo
    cfg = EIXOS[eixo]
    campo_declive, campo_f0 = cfg["campo_declive"], cfg["campo_f0"]
    chave_top3 = cfg["chave_top3"]
    caminho_c0 = os.path.join(RESULTADOS, cfg["saida"])
    caminho_c2 = os.path.join(RESULTADOS, cfg["saida_C2"])

    if not (os.path.exists(CAMINHO_DECLIVES) and os.path.exists(CAMINHO_F0)):
        print("ABORTA: correr coeficientes_expedito.py (T1) antes desta tarefa.")
        return 1
    declives = _carregar_declives(campo_declive)
    f0_tab = _carregar_f0(campo_f0)

    # 1) Regressao: em C0, a grelha reconstruida tem de ser a versionada (PREREGISTO_migracao_C2 §5, regra 3).
    with motor_a11.motor("C0"):
        grelha_c0, falhas_c0 = construir_grelha(eixo, declives, f0_tab, chave_top3, "C0")
    with open(caminho_c0, encoding="utf-8") as f:
        versionado = json.load(f)
    dif = comparar_com_versionado(grelha_c0, versionado, chave_top3)
    print(f"\nREGRESSAO C0 contra {os.path.basename(caminho_c0)}: "
          f"{'IGUAL' if not dif and not falhas_c0 else 'DIFERENTE'}")
    for d in dif[:10]:
        print("    -", d)
    if dif or falhas_c0:
        print("ABORTA: o versionado C0 nao se reproduz — nada se produz em C2.")
        return 1
    if motor == "C0":
        print("--motor C0: so' conferencia; nada gravado.")
        return 0

    # 2) Producao em C2, com a etiqueta do motor em cada celula.
    with motor_a11.motor("C2") as etiqueta:
        grelha, falhas = construir_grelha(eixo, declives, f0_tab, chave_top3, "C2")
        for cel in grelha.values():
            cel["motor"] = dict(etiqueta)
    print(f"\n{'=' * 90}")
    print("T2 CONCLUIDA" if falhas == 0 else f"{falhas} CELULAS COM FALHA — nao avancar")
    print(f"ALCANCE: {len(grelha)} células, eixo {eixo}, motor C2; reconstrução <{TOL:g} "
          "e enumeração de triplos; sem optimizar a envolvente.")
    if falhas:
        return 1
    mudam = [k for k in grelha if grelha[k]["vencedor"] != grelha_c0[k]["vencedor"]]
    print(f"vencedor diferente do de C0 em {len(mudam)} celulas: {mudam}")

    from tempfile import TemporaryDirectory

    os.makedirs(RESULTADOS, exist_ok=True)
    with TemporaryDirectory(dir=RESULTADOS) as tmp:
        temporario = os.path.join(tmp, os.path.basename(caminho_c2))
        with open(temporario, "w", encoding="utf-8") as f:
            json.dump(grelha, f, ensure_ascii=False, indent=2)
        os.replace(temporario, caminho_c2)
    print(f"\nescrito: {caminho_c2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
