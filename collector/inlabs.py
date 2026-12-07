# -*- coding: utf-8 -*-
"""
INLABS — o DOU em dados abertos (XML), direto da Imprensa Nacional.

Por que existe: de 23/11/2026 em diante o portal www.in.gov.br (edição do dia,
busca e página de cada ato) passou a responder 404 para tudo — a própria
Imprensa Nacional pôs "Busca do DOU em manutenção temporária" na home e indicou
o INLabs como alternativa. O coletor só sabia ler o portal; ficou duas semanas
"sem novidade" sem avisar ninguém.

O INLabs (https://inlabs.in.gov.br) é o canal oficial feito para robôs: um ZIP
por seção e dia, com um XML por ato e o texto INTEGRAL dentro. Um download por
dia substitui o índice + um GET por portaria do portal — menos pontos de falha.
Guarda os últimos 120 dias.

Exige conta gratuita. As credenciais vêm de INLABS_EMAIL e INLABS_SENHA (no
GitHub Actions, secrets do repositório; na máquina, um arquivo .env na raiz do
projeto, fora do git). Nunca são impressas.

Cada ato vira um "item" no mesmo formato que o índice do portal entregava
(title, hierarchyStr, pubDate, content), mais o texto integral já limpo
("texto") e o link do ato ("url"). Assim collect.processar_portaria e o parser
não mudam.

Os ZIPs de dias que já acabaram não mudam mais: ficam guardados em
collector/.inlabs/ (o workflow preserva a pasta entre execuções) para não
baixar a mesma edição a cada execução.
"""

import html
import io
import os
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timedelta

import requests

BASE = "https://inlabs.in.gov.br"
URL_LOGIN = BASE + "/logar.php"
URL_INDICE = BASE + "/index.php"
# Cabeçalho que os scripts oficiais da Imprensa Nacional mandam em todo
# download ("script" em hexadecimal).
ORIGEM = "736372697074"

URL_PAGINA = "https://pesquisa.in.gov.br/imprensa/jsp/visualiza/index.jsp"
JORNAL_DO2 = "529"

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".inlabs")

_RE_MATERIA = re.compile(r"data=(\d{2}/\d{2}/\d{4}).*#materia=(\d+)")


class SemAcesso(Exception):
    """Sem credenciais ou login recusado — erro de configuração, não de rede."""


# ---------------------------------------------------------------------------
# Credenciais
# ---------------------------------------------------------------------------
def _ler_env(caminho):
    valores = {}
    try:
        with open(caminho, "r", encoding="utf-8-sig") as f:
            for linha in f:
                linha = linha.strip()
                if not linha or linha.startswith("#") or "=" not in linha:
                    continue
                k, v = linha.split("=", 1)
                valores[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return valores


def credenciais(arquivo_env=None):
    """(email, senha) do ambiente ou do .env da raiz; None se faltar algum."""
    env = _ler_env(arquivo_env or os.path.join(RAIZ, ".env"))
    email = os.environ.get("INLABS_EMAIL") or env.get("INLABS_EMAIL", "")
    senha = os.environ.get("INLABS_SENHA") or env.get("INLABS_SENHA", "")
    return (email, senha) if email and senha else None


# ---------------------------------------------------------------------------
# XML -> itens
# ---------------------------------------------------------------------------
def _texto_no(no, tag):
    el = no.find(tag)
    return (el.text or "") if el is not None else ""


def _url_ato(pdf_page, pub_date, pagina, id_materia):
    """Link da página do DOU onde o ato saiu (o visualizador oficial da
    Imprensa Nacional, que segue no ar) com o número da matéria no fragmento.

    O fragmento não muda a página que abre, mas deixa o link único por ato —
    duas portarias na mesma página não se confundem nas conferências — e
    permite reabrir o ato pelo INLabs (veja texto_do_ato)."""
    if pdf_page:
        base = pdf_page.replace("http://", "https://", 1)
    else:
        base = f"{URL_PAGINA}?data={pub_date}&jornal={JORNAL_DO2}&pagina={pagina or 1}"
    base = base.split("#", 1)[0]
    return f"{base}#materia={id_materia}" if id_materia else base


def _ordem_natural(nome):
    """'…24699707-10.xml' depois de '…24699707-9.xml' (a ordem alfabética
    poria a parte 10 antes da 2 e embaralharia o texto do ato)."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", nome)]


def itens_do_zip(conteudo):
    """Lê um ZIP do INLabs e devolve um item por ato.

    Um ato grande vem partido em vários XML com a mesma matéria (idMateria),
    p.ex. 529_20261204_24699707-1.xml … -9.xml: os pedaços são juntados na
    ordem numérica das partes.
    """
    pedacos = {}
    ordem = []
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        for nome in sorted(z.namelist(), key=_ordem_natural):
            if not nome.lower().endswith(".xml"):
                continue
            try:
                raiz = ET.fromstring(z.read(nome))
            except ET.ParseError as e:
                print(f"   ! INLabs: XML ilegível ({nome}): {e}")
                continue
            for art in raiz.iter("article"):
                chave = art.get("idMateria") or art.get("id") or nome
                if chave not in pedacos:
                    pedacos[chave] = []
                    ordem.append(chave)
                pedacos[chave].append(art)

    itens = []
    for chave in ordem:
        partes = pedacos[chave]
        art = partes[0]
        corpo = art.find("body")
        identifica = (_texto_no(corpo, "Identifica") if corpo is not None else "").strip()
        texto_html = "".join(_texto_no(p.find("body"), "Texto")
                             for p in partes if p.find("body") is not None)
        texto = html.unescape(_limpar(texto_html))
        pub_date = art.get("pubDate", "") or ""
        itens.append({
            "title": html.unescape(identifica) or art.get("name", "") or "",
            "hierarchyStr": art.get("artCategory", "") or "",
            "pubDate": pub_date,
            "urlTitle": "",
            "content": texto_html,
            "texto": texto,
            "url": _url_ato(art.get("pdfPage", ""), pub_date, art.get("numberPage", ""),
                            art.get("idMateria", "")),
            "idMateria": art.get("idMateria", "") or "",
            "tipo": art.get("artType", "") or "",
            "secao": art.get("pubName", "") or "",
            "fonte": "inlabs",
        })
    return itens


def _limpar(texto_html):
    # Mesmo tratamento que o parser dá ao texto do portal (parser.limpar_html),
    # importado tarde para este módulo poder ser testado sozinho.
    from parser import limpar_html
    return limpar_html(texto_html)


# ---------------------------------------------------------------------------
# Acesso
# ---------------------------------------------------------------------------
class Cliente:
    """Sessão no INLabs: login preguiçoso (só quando o primeiro download
    precisa), ZIPs dos dias encerrados guardados em disco."""

    def __init__(self, cred="ambiente", pasta_cache=PASTA_CACHE, hoje=None, pausa=1.0):
        # "ambiente" = INLABS_EMAIL/INLABS_SENHA (ou .env); None = sem credencial.
        self.cred = credenciais() if cred == "ambiente" else cred
        self.pasta_cache = pasta_cache
        self.hoje = hoje or date.today()
        self.pausa = pausa
        self.sessao = requests.Session()
        self.sessao.headers.update({
            "User-Agent": "tse-dashboard (coletor de nomeacoes; dados abertos INLabs)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        })
        self.logado = False
        self.erro_acesso = None if self.cred else (
            "INLabs sem credenciais: defina INLABS_EMAIL e INLABS_SENHA "
            "(secrets do repositório ou arquivo .env na raiz)")

    # -- login ---------------------------------------------------------------
    def _login(self, tentativas=3):
        if self.logado:
            return
        if self.erro_acesso:
            raise SemAcesso(self.erro_acesso)
        email, senha = self.cred
        ultimo = None
        for t in range(tentativas):
            try:
                self.sessao.post(URL_LOGIN, data={"email": email, "password": senha},
                                 headers={"Content-Type": "application/x-www-form-urlencoded"},
                                 timeout=60)
            except requests.RequestException as e:
                ultimo = e
                time.sleep(5 * (t + 1))
                continue
            if self.sessao.cookies.get("inlabs_session_cookie"):
                self.logado = True
                return
            self.erro_acesso = "INLabs recusou o login: confira INLABS_EMAIL e INLABS_SENHA"
            raise SemAcesso(self.erro_acesso)
        raise requests.ConnectionError(f"INLabs fora do ar no login: {ultimo}")

    def _get(self, url, params=None, tentativas=3, timeout=120):
        ultimo = None
        for t in range(tentativas):
            try:
                r = self.sessao.get(url, params=params, timeout=timeout,
                                    headers={"origem": ORIGEM})
                return r
            except requests.RequestException as e:
                ultimo = e
                time.sleep(5 * (t + 1))
        raise requests.ConnectionError(f"INLabs: {ultimo}")

    @staticmethod
    def _pagina_de_login(r):
        return "acessar.php" in (r.url or "") or 'name="password"' in (r.text or "")

    def _get_logado(self, params):
        """GET no índice; se a sessão caiu no meio da execução (a resposta é a
        tela de login), entra de novo e repete uma vez — sem isso um ZIP
        viraria "dia sem edição" em silêncio numa varredura longa."""
        self._login()
        r = self._get(URL_INDICE, params=params)
        if r.status_code == 200 and self._pagina_de_login(r):
            self.logado = False
            self.sessao.cookies.clear()
            self._login()
            r = self._get(URL_INDICE, params=params)
        return r

    # -- arquivos do dia -----------------------------------------------------
    def arquivos_do_dia(self, dia, secao="DO2"):
        """Nomes dos ZIPs daquela seção no dia (a edição normal e as extras,
        p.ex. 2026-12-04-DO2.zip e 2026-12-04-DO2E.zip)."""
        iso = dia.isoformat()
        r = self._get_logado({"p": iso})
        return sorted(set(re.findall(rf"dl=({iso}-{secao}[A-Z0-9]*\.zip)", r.text)))

    def _baixar_zip(self, dia, nome):
        """Bytes do ZIP, ou None se ele não existe. Usa/abastece o cache só
        para dias que já acabaram (o de hoje pode ganhar edição extra)."""
        cache = os.path.join(self.pasta_cache, nome)
        encerrado = dia < self.hoje
        if encerrado and os.path.exists(cache):
            with open(cache, "rb") as f:
                return f.read()
        r = self._get_logado({"p": dia.isoformat(), "dl": nome})
        time.sleep(self.pausa)
        if r.status_code == 404 or not r.content.startswith(b"PK"):
            return None
        if encerrado:
            os.makedirs(self.pasta_cache, exist_ok=True)
            tmp = cache + ".tmp"
            with open(tmp, "wb") as f:
                f.write(r.content)
            os.replace(tmp, cache)
        return r.content

    def atos_do_dia(self, dia, secao="DO2"):
        """Todos os atos da seção naquele dia (edição normal + extras), ou None
        se o dia não está no INLabs (ainda não saiu, feriado, fora do ar).

        Levanta SemAcesso quando o problema é credencial — isso não é "dia
        indisponível", é configuração quebrada, e quem chama precisa gritar.
        """
        try:
            nomes = self.arquivos_do_dia(dia, secao)
        except requests.ConnectionError as e:
            print(f"   ! {e}")
            return None
        if not nomes:
            # O índice pode não listar (layout novo); tenta o nome padrão.
            nomes = [f"{dia.isoformat()}-{secao}.zip"]
        itens, achou = [], False
        for nome in nomes:
            try:
                conteudo = self._baixar_zip(dia, nome)
            except requests.ConnectionError as e:
                print(f"   ! {e}")
                return None
            if conteudo is None:
                continue
            achou = True
            try:
                itens += itens_do_zip(conteudo)
            except zipfile.BadZipFile as e:
                print(f"   ! INLabs: ZIP corrompido ({nome}): {e}")
                return None
        return itens if achou else None

    def limpar_cache(self, manter_dias=130):
        """Apaga ZIPs mais velhos que o acervo do INLabs (120 dias)."""
        if not os.path.isdir(self.pasta_cache):
            return
        limite = (self.hoje - timedelta(days=manter_dias)).isoformat()
        for nome in os.listdir(self.pasta_cache):
            if nome[:10] < limite:
                try:
                    os.remove(os.path.join(self.pasta_cache, nome))
                except OSError:
                    pass


def materia_do_url(url):
    """(date, idMateria) de um link gerado por _url_ato, ou None."""
    m = _RE_MATERIA.search(url or "")
    if not m:
        return None
    return datetime.strptime(m.group(1), "%d/%m/%Y").date(), m.group(2)


def texto_do_ato(url, cliente):
    """Reabre pelo INLabs um ato cujo link saiu daqui. Devolve o texto ou ""."""
    alvo = materia_do_url(url)
    if not alvo:
        return ""
    dia, id_materia = alvo
    for item in cliente.atos_do_dia(dia) or []:
        if item["idMateria"] == id_materia:
            return item["texto"]
    return ""
