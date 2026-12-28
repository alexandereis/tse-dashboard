# -*- coding: utf-8 -*-
"""
COLETOR DE NOMEAÇÕES — Concurso TSE Unificado (área de TI)
==========================================================

Descobre as portarias por QUATRO caminhos (e junta tudo, sem duplicar):

  FASE 0 — INLABS (principal): o DOU em XML, direto da Imprensa Nacional; um
           ZIP por dia com o texto integral de cada ato (veja inlabs.py). Desde
           23/11/2026 o portal in.gov.br está fora do ar e esta é a fonte que
           funciona.
  FASE 1 — BUSCA do portal (`/consulta/-/buscar`): mostra publicações do DIA.
           Só roda se o INLabs não trouxe o dia de hoje.
  FASE 2 — EDIÇÃO DIÁRIA do portal (`leiturajornal`): para os dias que o
           INLabs não cobriu.
  FASE 3 — ESCAVADOR (fallback grátis): só para as datas que ninguém cobriu.

Para cada portaria encontrada: confirma o órgão, extrai os nomeados e mantém só
os de TI (nome, classificação, cargo, especialidade).

REGRA DE OURO: se a internet falhar/limitar, NÃO apaga os dados antigos.

REGRA DE PRATA: ficar sem fonte NÃO é "nenhuma novidade". Se nenhum dos
últimos dias úteis foi lido, o coletor sai com erro (código 3) — o workflow
falha e o GitHub avisa por e-mail. Foi o silêncio que fez o painel parar de
23/11 a 07/12/2026 sem ninguém saber.
"""

import json
import os
import re
import sys
import time
from datetime import datetime, timezone, date, timedelta

import requests

from config import (
    SECAO_DOU, DIAS_RETROATIVOS, USER_AGENT, ORGAOS,
    CONSULTAS, RESULTADOS_POR_PAGINA, MAX_PAGINAS,
)
from parser import (
    limpar_html, sem_acento, identificar_orgao, extrair_nomeados,
    extrair_anulacoes, ato_de_correcao, atos_da_materia,
    concurso_de_outro_orgao, sigla_orgao_externo,
)
import anulacoes as anul
import correcoes as corr
import feed
import inlabs

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQ_DADOS = os.path.join(RAIZ, "data", "nomeacoes.json")
ARQ_SEED = os.path.join(RAIZ, "seed", "seed.json")
ARQ_ANULACOES = os.path.join(RAIZ, "data", "anulacoes.json")
ARQ_CORRECOES = os.path.join(RAIZ, "data", "correcoes.json")

BASE_EDICAO = "https://www.in.gov.br/leiturajornal"
BASE_BUSCA = "https://www.in.gov.br/consulta/-/buscar/dou"
BASE_ARTIGO = "https://www.in.gov.br/web/dou/-/"
BASE_ESCAVADOR = "https://www.escavador.com"

SESSAO = requests.Session()
SESSAO.headers.update({
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
})


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def carregar_json(caminho, padrao):
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def chave_registro(reg):
    chave = (reg.get("uf", ""), reg.get("cargo", ""), sem_acento(reg.get("nome", "")))
    # A mesma pessoa nomeada DE NOVO para o mesmo cargo, depois de a primeira
    # nomeação ser tornada sem efeito (TRE-DF, Portaria 220 de 14/08/2026), é
    # outra nomeação: a linha dela leva o número do ato. Veja somar_novos.
    if reg.get("renomeacao"):
        chave += (anul._numero(reg.get("portaria", "")),)
    return chave


def chave_coleta(reg):
    """Chave para juntar o que a coleta acha: a mesma pessoa no mesmo ato e na
    mesma edição é um registro só, ainda que lido em duas fontes. Em outro ato
    pode ser renomeação; em outra edição, a republicação do mesmo ato (TRE-PB
    312, 24/08 e 16/09), que a detecção de correções precisa ver inteira. Quem
    decide o que entra na base é somar_novos."""
    return chave_registro(reg) + (anul._numero(reg.get("portaria", "")), reg.get("data", ""))


def _eh_renomeacao(novo, existente, anulacoes):
    """'novo' é a mesma pessoa e cargo de 'existente', mas em OUTRO ato, publicado
    depois de uma anulação que desfez justamente o ato de 'existente'? Sem essa
    anulação no meio, é o mesmo nome visto de novo — não uma segunda nomeação."""
    alvo = anul._numero(existente.get("portaria", ""))
    if not alvo or anul._numero(novo.get("portaria", "")) == alvo:
        return False
    if (novo.get("data") or "") <= (existente.get("data") or ""):
        return False
    nomes = {sem_acento(n) for n in (existente.get("nome"), existente.get("nome_publicado")) if n}
    return any(a.get("uf") == novo.get("uf") and sem_acento(a.get("nome", "")) in nomes
               and anul._numero(a.get("portaria_desfeita", "")) == alvo
               and existente.get("data", "") <= (a.get("data") or "") <= (novo.get("data") or "")
               for a in anulacoes)


def somar_novos(base, novos, anulacoes):
    """Soma à base (dict por chave_registro) o que o DOU trouxe. Devolve quantos
    entraram. Vai do mais velho para o mais novo, para a nomeação original estar
    na base quando a renomeação chegar."""
    add = 0
    for reg in sorted(novos, key=lambda r: r.get("data", "")):
        ch = chave_registro(reg)
        if ch in base:
            if not _eh_renomeacao(reg, base[ch], anulacoes):
                continue
            reg = dict(reg, renomeacao=True)
            ch = chave_registro(reg)
            if ch in base:
                continue
        base[ch] = reg
        add += 1
    return add


def totais(vigentes, sem_efeito):
    """Totais do concurso. Aproveitamento (outro órgão nomeando candidato do
    concurso, ou TRE nomeando candidato de outro concurso) fica no arquivo e
    aparece na lista com o selo, mas não soma — decisão de 07/12/2026."""
    def conta(lista):
        return sum(1 for r in lista if not r.get("aproveitamento"))
    return {
        "total": conta(vigentes),                              # em vigor
        "total_publicado": conta(vigentes) + conta(sem_efeito),
        "total_sem_efeito": conta(sem_efeito),
        "total_aproveitamento": sum(1 for r in vigentes + sem_efeito if r.get("aproveitamento")),
    }


def data_iso(data_br):
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", data_br or "")
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def _data_item(item):
    m = re.search(r"\d{2}/\d{2}/\d{4}", item.get("pubDate", "") or item.get("date", "") or "")
    return data_iso(m.group(0)) if m else ""


def extrair_params_json(html):
    """Pega o <script type="application/json"> com 'jsonArray' — escolhe o de
    maior jsonArray (a página tem vários scripts; o certo é o maior)."""
    melhor = None
    melhor_n = -1
    for m in re.finditer(
        r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', html, re.DOTALL
    ):
        bloco = m.group(1).strip()
        if "jsonArray" not in bloco:
            continue
        try:
            dados = json.loads(bloco)
        except json.JSONDecodeError:
            continue
        n = len(dados.get("jsonArray") or [])
        if n > melhor_n:
            melhor, melhor_n = dados, n
    return melhor


# ---------------------------------------------------------------------------
# Acesso ao DOU (com retry e detecção de resposta curta/limite)
# ---------------------------------------------------------------------------
def aquecer():
    try:
        SESSAO.get(BASE_EDICAO,
                   params={"data": date.today().strftime("%d-%m-%Y"), "secao": SECAO_DOU},
                   timeout=60)
        time.sleep(2)
    except requests.RequestException:
        pass


def buscar_consulta(consulta, paginas=MAX_PAGINAS, tentativas=2):
    """FASE 1 — resultados da busca (jsonArray) para uma consulta, ordenados por
    data (mais recente primeiro). Retorna lista de itens (pode ser vazia)."""
    itens = []
    for pagina in range(1, paginas + 1):
        params = {
            "q": consulta, "s": SECAO_DOU, "exibirCabecalho": "true",
            "delta": RESULTADOS_POR_PAGINA, "page": pagina,
            "newPage": pagina, "currentPage": pagina, "score": "0", "sortType": "0",
        }
        dados = None
        for t in range(tentativas):
            try:
                r = SESSAO.get(BASE_BUSCA, params=params, timeout=45)
                r.raise_for_status()
            except requests.RequestException as e:
                print(f"   ! busca: erro de rede (pág {pagina}, tent {t+1}): {e}")
                time.sleep(5 * (t + 1))
                continue
            if len(r.text) < 5000:
                print(f"   ~ busca: resposta curta ({len(r.text)} bytes); aguardando…")
                time.sleep(8 * (t + 1))
                continue
            dados = extrair_params_json(r.text)
            if dados is None:
                time.sleep(6 * (t + 1))
                continue
            break
        if not dados:
            break
        arr = dados.get("jsonArray", []) or []
        if not arr:
            break
        itens += arr
        time.sleep(2)
        if len(arr) < RESULTADOS_POR_PAGINA:
            break
    return itens


def baixar_edicao(data_ddmmaaaa, tentativas=4):
    """FASE 2 — lista de atos (jsonArray) da Seção 2 naquele dia, ou None."""
    params = {"data": data_ddmmaaaa, "secao": SECAO_DOU}
    for t in range(tentativas):
        try:
            r = SESSAO.get(BASE_EDICAO, params=params, timeout=60)
            r.raise_for_status()
        except requests.RequestException as e:
            print(f"   ! erro de rede ({data_ddmmaaaa}, tentativa {t+1}): {e}")
            time.sleep(5 * (t + 1))
            continue
        if len(r.text) < 5000:
            print(f"   ~ resposta curta ({len(r.text)} bytes) em {data_ddmmaaaa}; aguardando…")
            time.sleep(8 * (t + 1))
            continue
        dados = extrair_params_json(r.text)
        if dados is None:
            time.sleep(6 * (t + 1))
            continue
        return dados.get("jsonArray", []) or []
    return None


def baixar_texto_portaria(url_title, tentativas=3):
    """Baixa o texto completo de uma portaria a partir do 'urlTitle' (com retry,
    pois o artigo às vezes volta como página-stub quando há limite)."""
    url = BASE_ARTIGO + url_title
    for t in range(tentativas):
        try:
            r = SESSAO.get(url, timeout=45)
            r.raise_for_status()
        except requests.RequestException as e:
            print(f"   ! erro ao baixar portaria (tent {t+1}): {e}")
            time.sleep(4 * (t + 1))
            continue

        dados = extrair_params_json(r.text)
        if dados:
            for chave in ("conteudo", "content", "texto"):
                if isinstance(dados.get(chave), str) and len(dados[chave]) > 50:
                    time.sleep(1)
                    return limpar_html(dados[chave]), url
            arr = dados.get("jsonArray") or []
            if arr and isinstance(arr[0], dict) and arr[0].get("content"):
                texto = limpar_html(arr[0]["content"])
                if len(texto) > 200:
                    time.sleep(1)
                    return texto, url
        m = re.search(r'<div[^>]*class="[^"]*texto-dou[^"]*"[^>]*>(.*?)</div>\s*</div>',
                      r.text, re.DOTALL)
        if m:
            time.sleep(1)
            return limpar_html(m.group(1)), url
        # resposta sem conteúdo útil (stub) — espera e tenta de novo
        time.sleep(5 * (t + 1))
    return "", url


# ---------------------------------------------------------------------------
# Filtro e transformação
# ---------------------------------------------------------------------------
def eh_ato_je(item):
    """O ato é da Justiça Eleitoral?

    ATENÇÃO: não dá para decidir aqui se é uma NOMEAÇÃO. O índice do dia entrega
    apenas um trecho curto (~403 caracteres) de cada ato, e portarias com
    preâmbulo longo (vários "CONSIDERANDO…") têm o "Art. 1º NOMEAR" fora desse
    trecho. Filtrar por "nomear" no trecho fazia o coletor descartar nomeações
    reais sem nem abrir a portaria. Por isso baixamos todos os atos da Justiça
    Eleitoral e deixamos o parser decidir — ele só devolve nomeações de TI.
    """
    hier = item.get("hierarchyStr", "") or ""
    title = item.get("title", "") or ""
    return "eleitoral" in sem_acento(hier + " " + title)


_RE_CONCURSO = re.compile(r"concurso\s+(?:publico\s+)?(?:nacional\s+)?unificado\s+da\s+justica\s+eleitoral")


def eh_ato_do_concurso(item):
    """Ato da Justiça Eleitoral OU de outro órgão que nomeia candidato do
    Concurso Unificado da Justiça Eleitoral.

    Outro tribunal pode aproveitar a lista: em 14/10/2026 o TJDFT nomeou dois
    candidatos da lista do TRE-DF (Portarias GPR 652 e 653). A busca do portal
    achava esses atos pelo texto e o painel os mostra desde então; o INLabs
    separa por órgão, e sem esta regra eles sumiriam. Só vale para item com o
    texto integral (INLabs) — o índice do portal traz só um trecho.
    """
    if eh_ato_je(item):
        return True
    return bool(_RE_CONCURSO.search(sem_acento(item.get("texto", "") or "")))


def processar_portaria(item, dia=None, texto=None):
    """Devolve (registros, anulacoes, avaliado).

    'avaliado' diz se o ato foi REALMENTE analisado — ou seja, se a portaria
    abriu e deu para ler o texto inteiro. Só um ato avaliado pode ser marcado
    como "já visto"; se o download falhou, ele precisa continuar disponível para
    as fases seguintes e para a próxima execução (senão a nomeação some).

    'anulacoes' são as nomeações que ESTE ato tornou sem efeito — o mesmo ato
    costuma anular umas e nomear outras (o TRE-MG publica os dois em artigos
    alternados na mesma portaria), por isso as duas listas saem juntas.

    'texto', quando informado, é o texto integral já baixado (a auditoria o
    lê antes, para farejar o ato) — aí não se baixa de novo.
    """
    titulo = item.get("title", "") or ""
    hierarquia = item.get("hierarchyStr", "") or ""
    url_title = item.get("urlTitle", "") or ""
    snippet = limpar_html(item.get("content", "") or "")

    sigla = identificar_orgao(hierarquia, titulo, snippet)

    if texto is not None:
        # O INLabs entrega o link do ato pronto (o portal só dava o urlTitle).
        url = item.get("url") or (BASE_ARTIGO + url_title if url_title else "")
    else:
        texto, url = baixar_texto_portaria(url_title) if url_title else ("", "")
    avaliado = bool(texto)          # conseguimos o texto integral da portaria?
    if not texto:
        texto = snippet

    if not sigla:
        # O resumo que a BUSCA devolve é recortado em volta do termo procurado e
        # muitas vezes não traz o nome do tribunal; o texto completo sempre traz
        # (fica no preâmbulo, "…PRESIDENTE DO TRIBUNAL REGIONAL ELEITORAL DE …").
        sigla = identificar_orgao(texto)
    if not sigla:
        return [], [], avaliado

    # Matéria com várias portarias (TRE-TO: uma por nomeado): cada nomeado e cada
    # anulação saem com o número do PRÓPRIO ato, não com o do título.
    partes = (atos_da_materia(texto) if avaliado else []) or [(None, texto)]
    nomeados, desfeitas = [], []
    for rotulo_ato, trecho in partes:
        # Aproveitamento de candidato de OUTRO concurso: quem diz é o artigo
        # que nomeia (TRE-MT 292/293, concurso do TRT-23).
        origem = concurso_de_outro_orgao(trecho) if avaliado else None
        nomeados += [(nd, rotulo_ato, origem) for nd in extrair_nomeados(trecho)]
        if avaliado:
            desfeitas += [(an, rotulo_ato) for an in extrair_anulacoes(trecho)]
    if not nomeados and not desfeitas:
        return [], [], avaliado

    mport = re.search(r"(PORTARIA|ATO)[^\d]*(\d[\d.]*)", titulo, re.IGNORECASE)
    rotulo_portaria = (f"{mport.group(1).upper()} Nº {mport.group(2)}"
                       if mport else (titulo[:45] or "Portaria"))

    # Ato de outro órgão que nomeia candidato do concurso (o TJDFT com a lista
    # do TRE-DF): fica no TRE da lista, marcado como aproveitamento — aparece na
    # Lista Completa, mas não entra nos totais (veja totais).
    outro_orgao = None
    if hierarquia and not eh_ato_je(item):
        nivel = [p for p in hierarquia.split("/") if p.strip()]
        outro_orgao = sigla_orgao_externo(nivel[1] if len(nivel) > 1 else nivel[0])

    # O ato corrige outro já publicado (republicação/retificação)? Então estes
    # nomes NÃO são convocação nova: são a mesma, com o nome escrito certo. A
    # marca "_correcao" viaja com o registro até o correcoes.py, que casa cada
    # um com a nomeação original. Uma retificação avulsa sai com o título
    # "RETIFICAÇÃO": quem dá o número é o ato que ela conserta.
    correcao = ato_de_correcao(titulo, texto, rotulo_portaria if mport else "") if avaliado else None
    if correcao and not mport:
        rotulo_portaria = correcao["ato"]
    info = ORGAOS[sigla]

    # data: prioriza a pubDate do item; senão o dia da edição
    di = _data_item(item)
    if di:
        data = di
        data_br = f"{di[8:10]}/{di[5:7]}/{di[0:4]}"
    elif dia:
        data = dia.isoformat()
        data_br = dia.strftime("%d/%m/%Y")
    else:
        data = data_br = ""

    registros = []
    for nd, rotulo_ato, origem in nomeados:
        reg = {
            "uf": sigla, "orgao": info["rotulo"], "cargo": nd["cargo"], "area": "TI",
            "especialidade": nd["especialidade"] or "Tecnologia da Informação",
            "nome": nd["nome"], "classificacao": nd["classificacao"],
            "data": data, "data_br": data_br,
            "portaria": rotulo_ato or rotulo_portaria, "url": url, "fonte": "dou",
        }
        if outro_orgao:
            reg["aproveitamento"] = {"tipo": "outro_orgao", "orgao": outro_orgao}
        elif origem:
            reg["aproveitamento"] = {"tipo": "outro_concurso", "orgao": origem}
        if correcao:
            reg["_correcao"] = correcao
        registros.append(reg)

    anuladas = []
    for an, rotulo_ato in desfeitas:
        anuladas.append({
            "uf": sigla, "nome": an["nome"],
            "portaria_desfeita": an["portaria"],
            # Sem o motivo aqui, a aba Movimentações mostrava "motivo não
            # declarado" para toda anulação que o robô pegava — mesmo quando o
            # ato dizia "desistência" com todas as letras.
            "motivo": an.get("motivo", ""),
            "data": data, "data_br": data_br,
            "ato": rotulo_ato or rotulo_portaria, "url": url,
        })
    return registros, anuladas, avaliado


# ---------------------------------------------------------------------------
# Fluxo principal
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# FASE 3 — ESCAVADOR (fallback grátis quando o in.gov.br está fora/atrasado)
#   O Escavador espelha o texto oficial do DOU e costuma ter o dia antes do
#   próprio in.gov.br indexar. Só é usado para as datas que o in.gov.br NÃO
#   cobriu (evita peso desnecessário). A Justiça Eleitoral fica na parte final
#   da Seção 2, então varremos as páginas de trás para frente, com pausas.
# ---------------------------------------------------------------------------
def escavador_indice():
    """{data_iso: id} das edições recentes da Seção 2 do DOU no Escavador."""
    try:
        r = SESSAO.get(f"{BASE_ESCAVADOR}/diarios/DOU", timeout=45)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"   ! Escavador índice falhou: {e}")
        return {}
    idx = {}
    for m in re.finditer(r"/diarios/(\d+)/DOU/secao-2/(\d{4}-\d{2}-\d{2})", r.text):
        idx.setdefault(m.group(2), m.group(1))
    return idx


def _escav_total_paginas(html):
    nums = [int(n) for n in re.findall(r"[?&]page=(\d+)", html)]
    return max(nums) if nums else 1


def _registros_pagina_escavador(texto, dia_iso, url):
    """Divide o texto da página por órgão (nome do ORGAOS) e extrai os de TI.

    Devolve (registros, anulacoes) — a página do Escavador traz a seção inteira,
    então tanto as nomeações quanto os atos que desfazem nomeação passam por aqui.

    Republicação/retificação NÃO é marcada aqui de propósito: o trecho é
    recortado por órgão e pode juntar dois atos do mesmo tribunal, então a nota
    de um ato marcaria o outro. Quando o in.gov.br volta (no mesmo dia ou nos
    dias seguintes, dentro da janela do coletor), o ato é lido de novo pelo
    caminho normal e a correção é reconhecida lá — inclusive desfazendo a linha
    duplicada que tenha entrado por aqui (veja correcoes.aplicar).
    """
    alvo = sem_acento(texto)
    marcas = []
    for sigla, info in ORGAOS.items():
        nome = sem_acento(info["nome"])
        i = alvo.find(nome)
        while i >= 0:
            marcas.append((i, sigla))
            i = alvo.find(nome, i + len(nome))
    if not marcas:
        return [], []
    marcas.sort()
    data_br = f"{dia_iso[8:10]}/{dia_iso[5:7]}/{dia_iso[0:4]}"
    out = []
    anuladas = []
    for k, (pos, sigla) in enumerate(marcas):
        fim = marcas[k + 1][0] if k + 1 < len(marcas) else len(texto)
        trecho = texto[pos:fim]
        mport = re.search(r"(PORTARIA|ATO)[^\n\d]{0,20}?(\d[\d.]*)", trecho, re.IGNORECASE)
        rot = f"{mport.group(1).upper()} Nº {mport.group(2)}" if mport else "Portaria"
        info = ORGAOS[sigla]
        for nd in extrair_nomeados(trecho):
            out.append({
                "uf": sigla, "orgao": info["rotulo"], "cargo": nd["cargo"], "area": "TI",
                "especialidade": nd["especialidade"] or "Tecnologia da Informação",
                "nome": nd["nome"], "classificacao": nd["classificacao"],
                "data": dia_iso, "data_br": data_br,
                "portaria": rot, "url": url, "fonte": "escavador",
            })
        for an in extrair_anulacoes(trecho):
            anuladas.append({
                "uf": sigla, "nome": an["nome"],
                "portaria_desfeita": an["portaria"],
                "motivo": an.get("motivo", ""),
                "data": dia_iso, "data_br": data_br,
                "ato": rot, "url": url,
            })
    return out, anuladas


def escavador_dia(diario_id, dia_iso, limite_paginas=130):
    """Varre a Seção 2 daquele dia no Escavador (de trás para frente) e extrai
    os nomeados de TI. A Justiça Eleitoral costuma ficar na parte final da seção
    (mas a posição varia com o tamanho da edição), por isso a janela é ampla e há
    parada antecipada assim que o bloco da JE termina. Gentil: pausa entre páginas."""
    base = f"{BASE_ESCAVADOR}/diarios/{diario_id}/DOU/secao-2/{dia_iso}"
    try:
        r = SESSAO.get(base, timeout=45)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"   ! Escavador {dia_iso} falhou: {e}")
        return []
    total = _escav_total_paginas(r.text)
    encontrados = {}
    desfeitas = []
    achou_je = False
    apos = 0
    lidas = 0
    p = total
    while p >= 1 and lidas < limite_paginas:
        url = base + (f"?page={p}" if p > 1 else "")
        try:
            rp = SESSAO.get(url, timeout=45)
            rp.raise_for_status()
            texto = limpar_html(rp.text)
        except requests.RequestException:
            texto = ""
        lidas += 1
        alvo = sem_acento(texto)
        if "eleitoral" in alvo and "nome" in alvo:
            achou_je = True
            apos = 0
            regs, anuladas = _registros_pagina_escavador(texto, dia_iso, url)
            for reg in regs:
                encontrados[chave_coleta(reg)] = reg
            desfeitas += anuladas
        elif achou_je:
            apos += 1
            if apos >= 3:
                break
        time.sleep(1.2)
        p -= 1
    return list(encontrados.values()), desfeitas


# ---------------------------------------------------------------------------
# A edição de um dia, de qualquer fonte que esteja no ar
# ---------------------------------------------------------------------------
_INLABS = None
_AVISOS = set()
_PORTAL = {"falhas_seguidas": 0}
PORTAL_DESISTE_APOS = 2     # dias seguidos sem resposta = portal fora nesta execução


def cliente_inlabs():
    global _INLABS
    if _INLABS is None:
        _INLABS = inlabs.Cliente()
    return _INLABS


def _avisar_uma_vez(msg):
    if msg not in _AVISOS:
        _AVISOS.add(msg)
        print(f"   ! {msg}")


def atos_inlabs(dia):
    """Atos da Seção 2 no INLabs (lista, com o texto integral em "texto"), ou
    None se o dia não veio. Sem credencial ou login recusado também dá None —
    e fica anotado em erro_inlabs() para o alarme do fim da execução."""
    try:
        return cliente_inlabs().atos_do_dia(dia)
    except inlabs.SemAcesso as e:
        _avisar_uma_vez(str(e))
        return None


def erro_inlabs():
    return _INLABS.erro_acesso if _INLABS is not None else None


def edicao_portal(dia):
    """Índice da Seção 2 no portal in.gov.br, ou None. Depois de
    PORTAL_DESISTE_APOS dias seguidos sem resposta, desiste do portal nesta
    execução: com ele fora do ar, cada dia custava ~1 min de tentativas."""
    if _PORTAL["falhas_seguidas"] >= PORTAL_DESISTE_APOS:
        return None
    ed = baixar_edicao(dia.strftime("%d-%m-%Y"))
    if ed is None:
        _PORTAL["falhas_seguidas"] += 1
        if _PORTAL["falhas_seguidas"] == PORTAL_DESISTE_APOS:
            print("   ! portal in.gov.br sem resposta em dias seguidos: fora do ar, "
                  "não insisto nesta execução")
    else:
        _PORTAL["falhas_seguidas"] = 0
    return ed


def atos_do_dia(dia):
    """(itens, fonte) da Seção 2 naquele dia — INLabs primeiro, portal
    depois — ou (None, None). Itens do INLabs já trazem o texto integral."""
    itens = atos_inlabs(dia)
    if itens is not None:
        return itens, "inlabs"
    ed = edicao_portal(dia)
    if ed is not None:
        return ed, "portal"
    return None, None


def texto_do_ato(url):
    """Reabre um ato pelo link guardado na base, venha ele do INLabs ou do
    portal. Devolve o texto integral, ou "" se não abriu."""
    if inlabs.materia_do_url(url):
        try:
            return inlabs.texto_do_ato(url, cliente_inlabs())
        except inlabs.SemAcesso as e:
            _avisar_uma_vez(str(e))
            return ""
    if url.startswith(BASE_ARTIGO):
        texto, _ = baixar_texto_portaria(url.replace(BASE_ARTIGO, ""))
        return texto
    return ""


# ---------------------------------------------------------------------------
# Alarme: ficar sem fonte não é "nenhuma novidade"
# ---------------------------------------------------------------------------
DIAS_UTEIS_ALARME = 3


def ultimos_dias_uteis(hoje, n=DIAS_UTEIS_ALARME):
    """Os n dias de semana ANTERIORES a hoje, em ISO (o de hoje pode não ter
    saído ainda quando o robô roda de madrugada)."""
    dias, d = [], hoje
    while len(dias) < n:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            dias.append(d.isoformat())
    return dias


def verificar_cobertura(dias_lidos, je_por_dia, hoje, erro_acesso=None,
                        n=DIAS_UTEIS_ALARME):
    """Lista de problemas que precisam de gente (vazia = tudo certo).

    * nenhum dos últimos n dias úteis foi lido de fonte alguma: o DOU sai todo
      dia útil, e feriado não emenda três dias úteis seguidos;
    * dias lidos, mas zero atos da Justiça Eleitoral em todos eles: os 28
      tribunais publicam na Seção 2 todo dia — zero é formato novo da fonte;
    * credencial do INLabs faltando ou recusada: é a fonte principal.
    """
    problemas = []
    if erro_acesso:
        problemas.append(erro_acesso)
    uteis = ultimos_dias_uteis(hoje, n)
    lidos = [d for d in uteis if d in dias_lidos]
    if not lidos:
        problemas.append(
            f"nenhum dos últimos {n} dias úteis ({', '.join(sorted(uteis))}) foi lido de "
            f"fonte alguma (INLabs, portal in.gov.br, Escavador) — o painel está parado")
    elif (any(d in je_por_dia for d in lidos)
          and sum(je_por_dia.get(d, 0) for d in lidos) == 0):
        problemas.append(
            f"os dias {', '.join(sorted(lidos))} foram lidos, mas sem nenhum ato da Justiça "
            f"Eleitoral — a fonte mudou de formato?")
    return problemas


def _processar_lista(itens, dia, encontrados, desfeitas, vistas, com_texto):
    for item in itens:
        chave = item.get("idMateria") or item.get("urlTitle", "")
        if not chave or chave in vistas:
            continue
        if com_texto:
            regs, anuladas, avaliado = processar_portaria(item, dia, texto=item.get("texto", ""))
        else:
            regs, anuladas, avaliado = processar_portaria(item, dia)
        for reg in regs:
            encontrados[chave_coleta(reg)] = reg
        desfeitas += anuladas
        # Só marca como visto o que foi realmente avaliado: se a portaria não
        # abriu, a fase seguinte (e a próxima execução) ainda tem uma chance.
        if avaliado or regs:
            vistas.add(chave)


def coletar_do_dou(hoje=None):
    """Devolve (registros, anulacoes, cobertura). 'cobertura' diz quais dias
    foram lidos e quantos atos da Justiça Eleitoral cada um tinha — é o que
    alimenta o alarme de verificar_cobertura."""
    hoje = hoje or date.today()
    corte = (hoje - timedelta(days=DIAS_RETROATIVOS)).isoformat()
    encontrados = {}
    desfeitas = []         # nomeações que os atos do período tornaram sem efeito
    vistas = set()
    dias_com_dou = set()   # datas que alguma fonte cobriu
    je_por_dia = {}

    # ---- FASE 0: INLABS (fonte principal) --------------------------------
    print("\n> INLabs (dados abertos do DOU)")
    dia = hoje
    while dia.isoformat() >= corte:
        itens = atos_inlabs(dia)
        if itens is None:
            print(f"   {dia.isoformat()}: INLabs sem a edição")
        else:
            je = [a for a in itens if eh_ato_je(a)]
            outros = [a for a in itens if not eh_ato_je(a) and eh_ato_do_concurso(a)]
            if itens:
                dias_com_dou.add(dia.isoformat())
                je_por_dia[dia.isoformat()] = len(je)
            _processar_lista(je + outros, dia, encontrados, desfeitas, vistas, com_texto=True)
            print(f"   {dia.isoformat()}: {len(itens)} atos, {len(je)} da Justiça Eleitoral"
                  + (f" (+{len(outros)} de outro órgão citando o concurso)" if outros else "")
                  + f", {len(encontrados)} de TI até agora")
        dia -= timedelta(days=1)

    # ---- FASE 1: BUSCA do portal (só se o INLabs não trouxe hoje) --------
    if hoje.isoformat() not in dias_com_dou:
        for consulta in CONSULTAS:
            print(f"\n> Busca: {consulta}")
            try:
                # 3 páginas (60 resultados) bastam: a busca vem ordenada por
                # data, então os recentes estão no topo.
                itens = buscar_consulta(consulta, paginas=3)
            except Exception as e:
                print(f"   ! busca falhou: {e}")
                itens = []
            recentes = []
            for item in itens:
                di = _data_item(item)
                # Dia que o INLabs já leu inteiro não precisa da busca — e o
                # mesmo ato lido duas vezes, com links diferentes, só faria ruído.
                if di and (di < corte or di in dias_com_dou):
                    continue
                recentes.append(item)
            _processar_lista(recentes, None, encontrados, desfeitas, vistas, com_texto=False)
            print(f"   busca: {len(itens)} itens, {len(recentes)} na janela, "
                  f"{len(encontrados)} de TI até agora")
            if not itens:
                break       # portal fora: as outras consultas dariam no mesmo
            time.sleep(3)

    # ---- FASE 2: EDIÇÃO DIÁRIA do portal (dias que o INLabs não cobriu) --
    dia = hoje
    while dia.isoformat() >= corte:
        if dia.isoformat() in dias_com_dou:
            dia -= timedelta(days=1)
            continue
        ed = edicao_portal(dia)
        if ed is None:
            print(f"   {dia.isoformat()}: edição indisponível no portal (pulando)")
            dia -= timedelta(days=1)
            continue
        je = [a for a in ed if eh_ato_je(a)]
        if ed:
            dias_com_dou.add(dia.isoformat())
            je_por_dia[dia.isoformat()] = len(je)
        _processar_lista(je, dia, encontrados, desfeitas, vistas, com_texto=False)
        print(f"   {dia.isoformat()}: portal, {len(ed)} atos, {len(je)} da Justiça Eleitoral, "
              f"{len(encontrados)} de TI até agora")
        time.sleep(2)
        dia -= timedelta(days=1)

    # ---- FASE 3: ESCAVADOR (só para datas que ninguém cobriu) ------------
    descobertos = [d for d in ultimos_dias_uteis(hoje + timedelta(days=1), DIAS_RETROATIVOS)
                   if d >= corte and d not in dias_com_dou]
    indice = {}
    if descobertos:
        try:
            indice = escavador_indice()
        except Exception as e:
            print(f"   ! Escavador índice falhou: {e}")
    escav_feitas = 0
    for dia_iso in sorted(indice, reverse=True):
        if dia_iso < corte or dia_iso in dias_com_dou:
            continue
        if escav_feitas >= 3:      # no máximo 3 datas por execução (gentileza)
            break
        escav_feitas += 1
        print(f"\n> Escavador (fallback) para {dia_iso}…")
        try:
            regs, anuladas = escavador_dia(indice[dia_iso], dia_iso)
        except Exception as e:
            print(f"   ! Escavador {dia_iso} falhou: {e}")
            regs, anuladas = [], []
        for reg in regs:
            encontrados[chave_coleta(reg)] = reg
        desfeitas += anuladas
        if regs or anuladas:
            dias_com_dou.add(dia_iso)
        print(f"   Escavador {dia_iso}: {len(regs)} de TI | total {len(encontrados)}")
        time.sleep(2)

    if _INLABS is not None:
        _INLABS.limpar_cache()
    cobertura = {"dias_lidos": dias_com_dou, "je_por_dia": je_por_dia}
    return list(encontrados.values()), desfeitas, cobertura


def main():
    print("=" * 60)
    print("COLETOR DE NOMEAÇÕES — Concurso TSE Unificado (TI)")
    print("=" * 60)

    seed = carregar_json(ARQ_SEED, [])
    anterior = carregar_json(ARQ_DADOS, {"registros": []}).get("registros", [])

    base = {}
    for reg in seed:
        reg = dict(reg)
        reg["fonte"] = reg.get("fonte", "seed")
        reg.setdefault("data", data_iso(reg.get("data_br", "")))
        base[chave_registro(reg)] = reg
    for reg in anterior:
        if chave_registro(reg) not in base:
            # O carimbo de "sem efeito" é recolocado adiante, a partir do
            # data/anulacoes.json — guardar o antigo deixaria a marca grudada se
            # a anulação um dia deixasse de valer.
            base[chave_registro(reg)] = anul.limpar_marca(reg)
    print(f"\nRegistros de base (seed + histórico): {len(base)}")

    hoje = date.today()
    try:
        aquecer()
        novos, desfeitas, cobertura = coletar_do_dou(hoje)
        problemas = verificar_cobertura(cobertura["dias_lidos"], cobertura["je_por_dia"],
                                        hoje, erro_acesso=erro_inlabs())
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"\n! Falha inesperada na coleta: {e}")
        novos, desfeitas = [], []
        problemas = [f"a coleta quebrou no meio: {e!r}"]

    # Correções do DOU (republicação/retificação): o mesmo nomeado com o nome
    # escrito de outro jeito não pode virar uma segunda pessoa. A conferência
    # vem ANTES de somar os novos à base — o que se compara é o ato original.
    correcoes_conhecidas = corr.carregar(ARQ_CORRECOES)
    novas_corr, alertas_corr = corr.detectar(novos, list(base.values()),
                                             conhecidas=correcoes_conhecidas)
    for c in novas_corr:
        print(f"   correção do DOU ({c['tipo']}): {c['uf']} — {c['nome_anterior']} "
              f"-> {c['nome']} ({c['ato']}, {c['data_br']})")
    for a in alertas_corr:
        print(f"   ! {a}")
    total_corr = corr.salvar(ARQ_CORRECOES, correcoes_conhecidas + novas_corr)

    # As anulações entram na conta da soma: sem elas não dá para saber se a
    # mesma pessoa em outro ato é uma renomeação (veja somar_novos).
    ja_na_base = set(base)
    somar_novos(base, novos, anul.carregar(ARQ_ANULACOES) + desfeitas)
    print(f"\nCorreções conhecidas: {total_corr} ({len(novas_corr)} nova(s) nesta execução)")

    # Nomeações tornadas sem efeito: guardadas em arquivo próprio e permanente.
    # Sem essa memória o registro voltaria na execução seguinte — o seed o traz
    # de volta, e a portaria que o anulou já saiu da janela dos últimos dias.
    conhecidas = anul.carregar(ARQ_ANULACOES)
    antes = {anul.chave_anulacao(a) for a in conhecidas}
    novas = [a for a in desfeitas if anul.chave_anulacao(a) not in antes]
    if novas:
        for a in novas:
            print(f"   nomeação tornada sem efeito: {a['uf']} — {a['nome']} "
                  f"(desfaz {a.get('portaria_desfeita') or '?'}, {a['ato']})")
    total_anul = anul.salvar(ARQ_ANULACOES, conhecidas + desfeitas)
    print(f"Anulações conhecidas: {total_anul} ({len(novas)} nova(s) nesta execução)")

    # As correções entram antes das anulações: o ato que desfaz uma nomeação
    # cita o nome como o DOU publicou depois da correção.
    corrigidos, aplicadas = corr.aplicar(list(base.values()),
                                         corr.carregar(ARQ_CORRECOES))
    if aplicadas:
        print(f"Correções aplicadas à base: {aplicadas}")
    # O que entrou de fato, contado depois das correções: elas fundem a
    # republicação com a nomeação original (TRE-PB 312), que antes aparecia como
    # nomeação nova toda vez que o ato original era lido de novo.
    entraram = sorted((r for r in corrigidos if chave_registro(r) not in ja_na_base),
                      key=lambda r: r.get("data", ""))
    print(f"Novos registros adicionados pelo DOU: {len(entraram)}")
    for r in entraram:
        print(f"   + {r['uf']} — {r['nome']} ({r.get('portaria', '')}, {r.get('data_br', '')})"
              + (" [renomeação]" if r.get("renomeacao") else ""))
    publicados = sorted(corrigidos,
                        key=lambda r: (r.get("data", ""), r.get("nome", "")),
                        reverse=True)
    vigentes, sem_efeito = anul.aplicar_anulacoes(publicados,
                                                  anul.carregar(ARQ_ANULACOES))
    for r in sem_efeito:
        print(f"   tornada sem efeito: {r['uf']} — {r['nome']} "
              f"({r.get('sem_efeito_motivo') or 'motivo não declarado'})")

    # O arquivo leva as duas listas juntas, marcadas: quem procura no painel um
    # nome que viu em outro lugar precisa achá-lo e entender por que ele não
    # conta mais. O front filtra pelo campo "situacao".
    registros = sorted(vigentes + sem_efeito,
                       key=lambda r: (r.get("data", ""), r.get("nome", "")),
                       reverse=True)

    def assinatura(lista):
        campos = ("uf", "cargo", "nome", "data", "data_br", "portaria", "url",
                  "situacao", "sem_efeito_em", "sem_efeito_motivo", "aproveitamento",
                  "renomeacao")
        return sorted("|".join(str(r.get(c, "")) for c in campos) for r in lista)

    if assinatura(registros) == assinatura(anterior):
        print("\nNenhuma novidade no DOU desde a última execução. Arquivo NÃO alterado.")
        return _alarme(problemas)

    saida = {
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
        # Os totais são do concurso: aproveitamento fica de fora (veja totais).
        **totais(vigentes, sem_efeito),
        "registros": registros,
    }
    os.makedirs(os.path.dirname(ARQ_DADOS), exist_ok=True)
    with open(ARQ_DADOS, "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=2)
    feed.write(saida)
    t = saida
    print(f"\nOK! Houve novidade. {t['total']} nomeações em vigor "
          f"+ {t['total_sem_efeito']} tornadas sem efeito = {t['total_publicado']} do concurso"
          + (f" (+ {t['total_aproveitamento']} de aproveitamento, fora dos totais)"
             if t["total_aproveitamento"] else "")
          + f"; {len(registros)} gravadas.")
    return _alarme(problemas)


SAIDA_SEM_FONTE = 3


def _alarme(problemas):
    """Código de saída: 0 se as fontes responderam, SAIDA_SEM_FONTE se não.
    Os dados já foram gravados antes — o workflow commita e só depois falha."""
    if not problemas:
        return 0
    print("\n" + "!" * 60)
    print("ALARME — o painel pode estar parado:")
    for p in problemas:
        print(f"   >>> {p}")
    print("!" * 60)
    return SAIDA_SEM_FONTE


if __name__ == "__main__":
    sys.exit(main())
