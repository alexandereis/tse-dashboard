# -*- coding: utf-8 -*-
"""
Testes do INLABS e do ALARME de fonte (sem internet).

Contexto: de 23/11/2026 em diante o portal www.in.gov.br respondeu 404 para
tudo (edição do dia, busca, página do ato). O coletor só lia o portal, tratava
cada 404 como "edição indisponível (pulando)" e terminava com SUCESSO — o painel
ficou duas semanas parado sem ninguém ser avisado. Estes testes cobrem:

 1) o XML do INLabs (formato oficial da Imprensa Nacional) vira o mesmo "item"
    que o portal entregava, com o texto integral, e o parser acha os nomeados;
 2) ato partido em mais de um XML (mesma matéria) é lido inteiro;
 3) credencial faltando ou recusada é ERRO DE CONFIGURAÇÃO, não "dia sem DOU";
 4) ZIP de dia encerrado vem do cache (o robô roda várias vezes por dia);
 5) o alarme: sem nenhum dos últimos dias úteis lido, o coletor sai com erro.

Rode com:  python test_inlabs.py
"""
import io
import os
import re
import sys
import tempfile
import zipfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import collect
import inlabs

# XML no formato do INLabs (mesmos atributos e blocos do arquivo oficial; o
# BOM no começo também vem nos arquivos reais). Texto: PORTARIA 196 do TRE-MS.
XML_TRE_MS = """﻿<xml><article id="40001194" name="tre-ms 196" idOficio="9403057" pubName="DO2" artType="Portaria" pubDate="20/08/2026" artClass="00045:00048:00000" artCategory="Poder Judiciário/Tribunal Regional Eleitoral do Mato Grosso do Sul" artSize="12" artNotes="" numberPage="91" pdfPage="http://pesquisa.in.gov.br/imprensa/jsp/visualiza/index.jsp?data=20/08/2026&amp;jornal=529&amp;pagina=91" editionNumber="158" highlightType="" highlightPriority="" highlight="" highlightimage="" highlightimagename="" idMateria="23505936">
  <body>
    <Identifica><![CDATA[ PORTARIA TRE/PRE/GABPRE Nº 196, DE 19 DE AGOSTO DE 2026]]></Identifica>
    <Data><![CDATA[]]></Data>
    <Ementa />
    <Titulo />
    <SubTitulo />
    <Texto><![CDATA[<p class="identifica">PORTARIA TRE/PRE/GABPRE Nº 196, DE 19 DE AGOSTO DE 2026</p><p>O DESEMBARGADOR CARLOS EDUARDO CONTAR, PRESIDENTE DO EGRÉGIO TRIBUNAL REGIONAL ELEITORAL DE MATO GROSSO DO SUL, no uso das prerrogativas que lhe são conferidas, resolve:</p><p>Art. 1º NOMEAR, nos termos do art. 9º, I, da Lei n.º 8.112, de 11.12.1990, a candidata LARISSA RIBEIRO LOPES, classificada em 6º lugar no Concurso Público Unificado realizado pelo Tribunal Superior Eleitoral, para exercer em caráter efetivo o cargo da carreira judiciária de Técnico Judiciário - Área: Apoio Especializado Especialidade: Programação de Sistemas, Classe A, Padrão 1.</p><p>Art. 2º NOMEAR, nos termos do art. 9º, I, da Lei n.º 8.112, de 11.12.1990, a candidata RAISSA RINALDI YOSHIOKA, classificada em 7º lugar no Concurso Público Unificado realizado pelo Tribunal Superior Eleitoral, para exercer em caráter efetivo o cargo da carreira judiciária de Técnico Judiciário Área: Apoio Especializado Especialidade: Programação de Sistemas, Classe A, Padrão 1.</p><p class="assina">CARLOS EDUARDO CONTAR</p>]]></Texto>
  </body>
  <Midias />
</article></xml>"""

XML_TRT = """<xml><article id="20001194" name="trt9a67-2021 PRT DG 75" idOficio="6403057" pubName="DO2" artType="Portaria" pubDate="20/08/2026" artClass="" artCategory="Poder Judiciário/Tribunal Regional do Trabalho da 9ª Região" artSize="12" artNotes="" numberPage="68" pdfPage="" editionNumber="158" highlightType="" highlightPriority="" highlight="" highlightimage="" highlightimagename="" idMateria="13505936">
  <body><Identifica><![CDATA[PORTARIA DG Nº 75, DE 13 DE AGOSTO DE 2026]]></Identifica><Data /><Ementa /><Titulo /><SubTitulo />
    <Texto><![CDATA[<p>O DIRETOR-GERAL resolve designar FULANO DE TAL.</p>]]></Texto></body><Midias />
</article></xml>"""


def _xml_parte(id_art, texto_html, acentos_como_entidade=False):
    return f"""<xml><article id="{id_art}" name="tre-rn 300" idOficio="1" pubName="DO2" artType="Portaria" pubDate="04/12/2026" artCategory="Poder Judiciário/Justiça Eleitoral/Tribunal Regional Eleitoral do Rio Grande do Norte" numberPage="120" pdfPage="http://pesquisa.in.gov.br/imprensa/jsp/visualiza/index.jsp?data=04/12/2026&amp;jornal=529&amp;pagina=120" idMateria="30000001">
<body><Identifica><![CDATA[PORTARIA Nº 300, DE 3 DE DEZEMBRO DE 2026]]></Identifica><Texto><![CDATA[{texto_html}]]></Texto></body></article></xml>"""


PARTE_1 = ("<p class=\"identifica\">PORTARIA Nº 300, DE 3 DE DEZEMBRO DE 2026</p><p>A PRESIDENTE "
           "DO TRIBUNAL REGIONAL ELEITORAL DO RIO GRANDE DO NORTE, no uso de suas atribuições, "
           "resolve:</p><p>Art. 1º NOMEAR, em caráter efetivo, em virtude de habilitação em "
           "concurso público, o candidato JOÃO PEDRO DA SILVA, classificado em 3º lugar, para o "
           "cargo de Analista Judiciário, Área Apoio Especializado, Especialidade Análise de "
           "Sistemas de Informação.</p>")
PARTE_2 = ("<p>Art. 2º NOMEAR, em caráter efetivo, em virtude de habilitação em concurso público, "
           "a candidata M&Aacute;RCIA REGINA COSTA, classificada em 4º lugar, para o cargo de "
           "Analista Judiciário, Área Apoio Especializado, Especialidade Análise de Sistemas de "
           "Informação.</p><p class=\"assina\">FULANA DE TAL</p>")


def _zip(arquivos):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nome, conteudo in arquivos.items():
            z.writestr(nome, conteudo.encode("utf-8") if isinstance(conteudo, str) else conteudo)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# HTTP falso para o Cliente
# ---------------------------------------------------------------------------
class _Resp:
    def __init__(self, status=200, content=b"", text=None, url=""):
        self.status_code, self.content, self.url = status, content, url
        self.text = text if text is not None else content.decode("latin-1")


class _Cookies(dict):
    def clear(self):
        dict.clear(self)


class _SessaoFalsa:
    """Responde login/índice/download a partir de um dicionário de ZIPs."""

    def __init__(self, zips, aceita_login=True):
        self.zips = zips
        self.aceita_login = aceita_login
        self.cookies = _Cookies()
        self.headers = {}
        self.downloads = []
        self.logins = 0

    def post(self, url, data=None, headers=None, timeout=None):
        self.logins += 1
        if self.aceita_login:
            self.cookies["inlabs_session_cookie"] = "abc"
        return _Resp(text="ok", url=url)

    def get(self, url, params=None, timeout=None, headers=None):
        params = params or {}
        if "dl" in params:
            self.downloads.append(params["dl"])
            z = self.zips.get(params["dl"])
            return _Resp(200, z, url=url) if z else _Resp(404, b"nao achou", url=url)
        dia = params.get("p", "")
        links = "".join(f'<a title="Baixar Arquivo" href="?p={dia}&amp;dl={n}">{n}</a>'
                        for n in self.zips if n.startswith(dia))
        return _Resp(200, text=f"<html>{links}</html>", url=url)


def _cliente(zips, hoje=date(2026, 12, 7), aceita_login=True, cred=("a@b.c", "x"), pasta=None):
    c = inlabs.Cliente(cred=cred, pasta_cache=pasta or tempfile.mkdtemp(), hoje=hoje, pausa=0)
    c.sessao = _SessaoFalsa(zips, aceita_login)
    return c


# ---------------------------------------------------------------------------
# Casos
# ---------------------------------------------------------------------------
def caso_xml_vira_item_e_parser_acha_os_nomeados():
    itens = inlabs.itens_do_zip(_zip({"529_20260820_23505936.xml": XML_TRE_MS,
                                      "529_20260820_13505936.xml": XML_TRT}))
    problemas = []
    je = [i for i in itens if collect.eh_ato_je(i)]
    if len(itens) != 2 or len(je) != 1:
        return [f"itens={len(itens)} je={len(je)} (esperado 2 e 1)"]
    item = je[0]
    if item["title"] != "PORTARIA TRE/PRE/GABPRE Nº 196, DE 19 DE AGOSTO DE 2026":
        problemas.append(f"title {item['title']!r}")
    url_esperada = ("https://pesquisa.in.gov.br/imprensa/jsp/visualiza/index.jsp?data=20/08/2026"
                    "&jornal=529&pagina=91#materia=23505936")
    if item["url"] != url_esperada:
        problemas.append(f"url {item['url']!r}")
    regs, anuls, avaliado = collect.processar_portaria(item, date(2026, 8, 20), texto=item["texto"])
    nomes = [r["nome"] for r in regs]
    if nomes != ["Larissa Ribeiro Lopes", "Raissa Rinaldi Yoshioka"]:
        problemas.append(f"nomes {nomes}")
    if {r["uf"] for r in regs} != {"MS"}:
        problemas.append(f"uf {[r['uf'] for r in regs]}")
    if regs and (regs[0]["url"] != url_esperada or regs[0]["data"] != "2026-08-20"
                 or regs[0]["portaria"] != "PORTARIA Nº 196"):
        problemas.append(f"registro {regs[0]}")
    if not avaliado:
        problemas.append("não contou como avaliado com o texto integral em mãos")
    return problemas


def caso_ato_partido_em_dois_xml_e_entidade_html():
    itens = inlabs.itens_do_zip(_zip({"a-1.xml": _xml_parte("1", PARTE_1),
                                      "a-2.xml": _xml_parte("2", PARTE_2)}))
    if len(itens) != 1:
        return [f"{len(itens)} itens (esperado 1: as duas partes são a mesma matéria)"]
    regs, _, _ = collect.processar_portaria(itens[0], date(2026, 12, 4), texto=itens[0]["texto"])
    nomes = [r["nome"] for r in regs]
    esperados = ["João Pedro da Silva", "Márcia Regina Costa"]
    return [] if nomes == esperados and {r["uf"] for r in regs} == {"RN"} else \
        [f"nomes {nomes} ufs {[r['uf'] for r in regs]} (esperado {esperados} no RN)"]


def caso_partes_em_ordem_numerica():
    """No ZIP real de 04/12/2026 o ato 24699707 veio em 9 partes (-1 … -9).
    Com 10 ou mais, a ordem alfabética poria a parte 10 antes da 2."""
    arquivos = {f"529_20261204_30000001-{i}.xml": _xml_parte(str(i), f"<p>PARTE{i:02d}</p>")
                for i in range(1, 12)}
    itens = inlabs.itens_do_zip(_zip(arquivos))
    achadas = re.findall(r"PARTE(\d\d)", itens[0]["texto"]) if len(itens) == 1 else []
    esperado = [f"{i:02d}" for i in range(1, 12)]
    return [] if achadas == esperado else [f"ordem das partes {achadas} (esperado {esperado})"]


# PORTARIA GPR 652 do TJDFT (DOU de 14/10/2026, texto real resumido): outro
# tribunal nomeando candidato da lista do TRE-DF no Concurso Unificado. O
# painel mostra esse caso desde 14/10 (a busca antiga achava pelo texto); o
# INLabs filtra por órgão e, sem a regra, ele sumiria.
XML_TJDFT = """<xml><article id="1" name="tjdft 652" pubName="DO2" artType="Portaria" pubDate="14/10/2026" artCategory="Poder Judiciário/Tribunal de Justiça do Distrito Federal e dos Territórios/Presidência" numberPage="200" pdfPage="" idMateria="24487803">
<body><Identifica><![CDATA[ PORTARIA GPR Nº 652, DE 8 DE OUTUBRO DE 2026]]></Identifica><Texto><![CDATA[<p class="identifica">PORTARIA GPR Nº 652, DE 8 DE OUTUBRO DE 2026</p><p>O PRESIDENTE DO TRIBUNAL DE JUSTIÇA DO DISTRITO FEDERAL E DOS TERRITÓRIOS, no uso de suas atribuições legais e tendo em vista o contido no Processo SEI 0029821/2026, resolve:</p><p>Art. 1º Nomear, com fundamento nos artigos 8º, inciso VII, 9º, inciso I, e 10 da Lei 8.112/1990, c/c a Lei 11.416/2006, e na Lei 15.142/2025, o candidato Daniel Primo de Melo, habilitado como pessoa negra no Concurso Público Unificado da Justiça Eleitoral do Tribunal Regional Eleitoral do Distrito Federal, para o cargo efetivo de Técnico Judiciário, Área Apoio Especializado, Especialidade Programação de Sistemas, Classe A, Padrão 1, do Quadro de Pessoal deste Órgão.</p>]]></Texto></body></article></xml>"""


def caso_outro_tribunal_aproveitando_a_lista_do_concurso():
    zips = {"2026-10-14-DO2.zip": _zip({"a.xml": XML_TJDFT, "b.xml": XML_TRT})}
    c = _cliente(zips, hoje=date(2026, 10, 15))
    originais = (collect._INLABS, collect.baixar_edicao, collect.buscar_consulta,
                 collect.escavador_indice, collect._PORTAL["falhas_seguidas"], collect.time.sleep)
    collect._INLABS = c
    collect.baixar_edicao = lambda d, tentativas=4: None
    collect.buscar_consulta = lambda q, paginas=3: []
    collect.escavador_indice = lambda: {}
    collect._PORTAL["falhas_seguidas"] = collect.PORTAL_DESISTE_APOS
    collect.time.sleep = lambda s: None
    try:
        regs, _, cob = collect.coletar_do_dou(date(2026, 10, 15))
    finally:
        (collect._INLABS, collect.baixar_edicao, collect.buscar_consulta,
         collect.escavador_indice, collect._PORTAL["falhas_seguidas"], collect.time.sleep) = originais
    achados = [(r["uf"], r["nome"]) for r in regs]
    problemas = []
    if achados != [("DF", "Daniel Primo de Melo")]:
        problemas.append(f"registros {achados} (esperado [('DF', 'Daniel Primo de Melo')])")
    if cob["je_por_dia"].get("2026-10-14") != 0:
        problemas.append(f"ato do TJDFT contado como da Justiça Eleitoral: {cob['je_por_dia']}")
    return problemas


def caso_link_reabre_o_ato_pelo_inlabs():
    zips = {"2026-12-04-DO2.zip": _zip({"a-1.xml": _xml_parte("1", PARTE_1),
                                       "a-2.xml": _xml_parte("2", PARTE_2)})}
    c = _cliente(zips)
    item = c.atos_do_dia(date(2026, 12, 4))[0]
    problemas = []
    if inlabs.materia_do_url(item["url"]) != (date(2026, 12, 4), "30000001"):
        problemas.append(f"materia_do_url {inlabs.materia_do_url(item['url'])}")
    texto = inlabs.texto_do_ato(item["url"], c)
    if "JOÃO PEDRO DA SILVA" not in texto or "MÁRCIA REGINA COSTA" not in texto:
        problemas.append(f"texto reaberto incompleto: {texto[:80]!r}")
    if inlabs.materia_do_url("https://www.in.gov.br/web/dou/-/portaria-1") is not None:
        problemas.append("link do portal confundido com link do INLabs")
    return problemas


def caso_edicao_extra_entra_junto():
    zips = {"2026-12-04-DO2.zip": _zip({"a.xml": XML_TRT}),
            "2026-12-04-DO2E.zip": _zip({"b.xml": XML_TRE_MS})}
    itens = _cliente(zips).atos_do_dia(date(2026, 12, 4))
    return [] if itens is not None and len(itens) == 2 else [f"itens {itens and len(itens)} (esperado 2)"]


class _SessaoQueExpira(_SessaoFalsa):
    """Depois do primeiro download, a sessão cai: a próxima resposta é a tela
    de login (HTTP 200, HTML), até alguém entrar de novo."""

    def __init__(self, zips):
        super().__init__(zips)
        self.expirada = False

    def post(self, *a, **k):
        self.expirada = False
        return super().post(*a, **k)

    def get(self, url, params=None, timeout=None, headers=None):
        if self.expirada:
            return _Resp(200, text='<form action="logar.php"><input name="password"></form>',
                         url="https://inlabs.in.gov.br/acessar.php")
        r = super().get(url, params, timeout, headers)
        if params and "dl" in params:
            self.expirada = True
        return r


def caso_sessao_expirada_entra_de_novo():
    zips = {"2026-12-03-DO2.zip": _zip({"a.xml": XML_TRT}),
            "2026-12-04-DO2.zip": _zip({"b.xml": XML_TRE_MS})}
    c = _cliente(zips)
    c.sessao = _SessaoQueExpira(zips)
    primeiro = c.atos_do_dia(date(2026, 12, 3))
    segundo = c.atos_do_dia(date(2026, 12, 4))
    if primeiro is None or segundo is None:
        return [f"sessão expirada virou 'dia sem edição' (03/12={primeiro is not None}, "
                f"04/12={segundo is not None})"]
    return [] if c.sessao.logins == 2 else [f"{c.sessao.logins} logins (esperado 2)"]


def caso_dia_sem_edicao_e_none():
    c = _cliente({})
    return [] if c.atos_do_dia(date(2026, 12, 5)) is None else ["dia sem ZIP não deu None"]


def caso_sem_credencial_e_erro_de_configuracao():
    problemas = []
    c = inlabs.Cliente(cred=None, pasta_cache=tempfile.mkdtemp())
    try:
        c.atos_do_dia(date(2026, 12, 4))
        problemas.append("sem credencial não levantou SemAcesso")
    except inlabs.SemAcesso:
        pass
    c = _cliente({}, aceita_login=False)
    try:
        c.atos_do_dia(date(2026, 12, 4))
        problemas.append("login recusado não levantou SemAcesso")
    except inlabs.SemAcesso as e:
        if "recusou" not in str(e):
            problemas.append(f"mensagem {e}")
    # e no coletor: vira None + erro anotado para o alarme
    antigo = collect._INLABS
    collect._INLABS = c
    try:
        if collect.atos_inlabs(date(2026, 12, 4)) is not None:
            problemas.append("coletor não devolveu None com login recusado")
        if not collect.erro_inlabs():
            problemas.append("coletor não anotou o erro de acesso")
    finally:
        collect._INLABS = antigo
    return problemas


def caso_credenciais_do_env():
    problemas = []
    d = tempfile.mkdtemp()
    arq = os.path.join(d, ".env")
    with open(arq, "w", encoding="utf-8") as f:
        f.write("# comentário\nINLABS_EMAIL=fulano@exemplo.com\nINLABS_SENHA=\"s3nh@=com=igual\"\n")
    guardado = {k: os.environ.pop(k, None) for k in ("INLABS_EMAIL", "INLABS_SENHA")}
    try:
        if inlabs.credenciais(arq) != ("fulano@exemplo.com", "s3nh@=com=igual"):
            problemas.append(f".env lido errado: {inlabs.credenciais(arq)}")
        os.environ["INLABS_EMAIL"], os.environ["INLABS_SENHA"] = "env@x.y", "e"
        if inlabs.credenciais(arq) != ("env@x.y", "e"):
            problemas.append("variável de ambiente não tem precedência sobre o .env")
        del os.environ["INLABS_EMAIL"], os.environ["INLABS_SENHA"]
        if inlabs.credenciais(os.path.join(d, "nao-existe")) is not None:
            problemas.append("sem credencial não deu None")
    finally:
        for k, v in guardado.items():
            if v is not None:
                os.environ[k] = v
    return problemas


def caso_cache_so_para_dia_encerrado():
    pasta = tempfile.mkdtemp()
    zips = {"2026-12-04-DO2.zip": _zip({"a.xml": XML_TRT}),
            "2026-12-07-DO2.zip": _zip({"a.xml": XML_TRT})}
    c = _cliente(zips, hoje=date(2026, 12, 7), pasta=pasta)
    c.atos_do_dia(date(2026, 12, 4))
    c.atos_do_dia(date(2026, 12, 7))
    c2 = _cliente(zips, hoje=date(2026, 12, 7), pasta=pasta)
    c2.atos_do_dia(date(2026, 12, 4))
    c2.atos_do_dia(date(2026, 12, 7))
    problemas = []
    if "2026-12-04-DO2.zip" in c2.sessao.downloads:
        problemas.append("baixou de novo um dia encerrado que estava no cache")
    if "2026-12-07-DO2.zip" not in c2.sessao.downloads:
        problemas.append("usou cache para o dia de hoje (pode ganhar edição extra)")
    c2.hoje = date(2027, 6, 1)
    c2.limpar_cache()
    if os.listdir(pasta):
        problemas.append(f"limpar_cache não apagou ZIP velho: {os.listdir(pasta)}")
    return problemas


def caso_alarme_sem_fonte():
    hoje = date(2026, 12, 7)          # segunda-feira
    problemas = []
    if collect.ultimos_dias_uteis(hoje) != ["2026-12-04", "2026-12-03", "2026-12-02"]:
        problemas.append(f"dias úteis {collect.ultimos_dias_uteis(hoje)}")
    if not collect.verificar_cobertura(set(), {}, hoje):
        problemas.append("nenhum dia lido e o alarme ficou quieto (o bug de 23/11)")
    if collect.verificar_cobertura({"2026-12-04"}, {"2026-12-04": 30}, hoje):
        problemas.append("alarme falso com a sexta lida")
    # feriado na sexta: quinta lida basta
    if collect.verificar_cobertura({"2026-12-03"}, {"2026-12-03": 25}, hoje):
        problemas.append("alarme falso com um feriado")
    if not collect.verificar_cobertura({"2026-12-04", "2026-12-03"},
                                       {"2026-12-04": 0, "2026-12-03": 0}, hoje):
        problemas.append("dias lidos sem nenhum ato da JE e o alarme ficou quieto")
    if not collect.verificar_cobertura({"2026-12-04"}, {"2026-12-04": 30}, hoje,
                                       erro_acesso="INLabs recusou o login"):
        problemas.append("credencial recusada e o alarme ficou quieto")
    if collect._alarme(["x"]) != collect.SAIDA_SEM_FONTE or collect._alarme([]) != 0:
        problemas.append("código de saída do alarme")
    return problemas


def caso_coleta_inteira_pelo_inlabs():
    """coletar_do_dou com o portal fora (como em 23/11): os nomeados vêm do
    INLabs, o portal não é insistido e a cobertura sai certa."""
    zips = {"2026-12-04-DO2.zip": _zip({"a-1.xml": _xml_parte("1", PARTE_1),
                                       "a-2.xml": _xml_parte("2", PARTE_2),
                                       "t.xml": XML_TRT})}
    c = _cliente(zips, hoje=date(2026, 12, 7))
    chamadas_portal = []
    originais = (collect._INLABS, collect.baixar_edicao, collect.buscar_consulta,
                 collect.escavador_indice, collect._PORTAL["falhas_seguidas"], collect.time.sleep)
    collect._INLABS = c
    collect.baixar_edicao = lambda d, tentativas=4: chamadas_portal.append(d)
    collect.buscar_consulta = lambda q, paginas=3: []
    collect.escavador_indice = lambda: {}
    collect._PORTAL["falhas_seguidas"] = 0
    collect.time.sleep = lambda s: None
    try:
        regs, anuls, cob = collect.coletar_do_dou(date(2026, 12, 7))
    finally:
        (collect._INLABS, collect.baixar_edicao, collect.buscar_consulta,
         collect.escavador_indice, collect._PORTAL["falhas_seguidas"], collect.time.sleep) = originais
    problemas = []
    nomes = sorted(r["nome"] for r in regs)
    if nomes != ["João Pedro da Silva", "Márcia Regina Costa"]:
        problemas.append(f"nomes {nomes}")
    if cob["dias_lidos"] != {"2026-12-04"} or cob["je_por_dia"] != {"2026-12-04": 1}:
        problemas.append(f"cobertura {cob}")
    if len(chamadas_portal) != collect.PORTAL_DESISTE_APOS:
        problemas.append(f"portal fora foi tentado {len(chamadas_portal)}x "
                         f"(esperado desistir após {collect.PORTAL_DESISTE_APOS})")
    if collect.verificar_cobertura(cob["dias_lidos"], cob["je_por_dia"], date(2026, 12, 7)):
        problemas.append("alarme falso com o INLabs funcionando")
    return problemas


CASOS = {
    "XML do INLabs vira item e o parser acha os nomeados (TRE-MS 196)":
        caso_xml_vira_item_e_parser_acha_os_nomeados,
    "ato partido em dois XML é lido inteiro; entidade HTML vira acento":
        caso_ato_partido_em_dois_xml_e_entidade_html,
    "partes do mesmo ato em ordem numérica (-1 … -11)": caso_partes_em_ordem_numerica,
    "outro tribunal nomeando da lista do concurso (TJDFT 652)":
        caso_outro_tribunal_aproveitando_a_lista_do_concurso,
    "link guardado reabre o ato pelo INLabs": caso_link_reabre_o_ato_pelo_inlabs,
    "edição extra (DO2E) entra junto com a normal": caso_edicao_extra_entra_junto,
    "sessão que expira no meio da execução: entra de novo": caso_sessao_expirada_entra_de_novo,
    "dia sem edição no INLabs dá None, não lista vazia": caso_dia_sem_edicao_e_none,
    "credencial faltando/recusada é erro de configuração": caso_sem_credencial_e_erro_de_configuracao,
    "credenciais do ambiente ou do .env": caso_credenciais_do_env,
    "cache só para dia encerrado; limpeza dos velhos": caso_cache_so_para_dia_encerrado,
    "alarme: sem os últimos dias úteis o coletor sai com erro": caso_alarme_sem_fonte,
    "coleta inteira pelo INLabs com o portal fora do ar": caso_coleta_inteira_pelo_inlabs,
}


def main():
    ok = True
    for tag, funcao in CASOS.items():
        problemas = funcao()
        if problemas:
            ok = False
            print(f"[FALHA] {tag}")
            for p in problemas:
                print(f"        {p}")
        else:
            print(f"[OK  ] {tag}")
    print("\n==> INLABS OK" if ok else "\n==> HA FALHAS")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
