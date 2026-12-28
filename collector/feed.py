# -*- coding: utf-8 -*-
"""
Writes feed.xml (Atom) from the same dict that goes to data/nomeacoes.json, so
people can be told about a new act without keeping the dashboard open.

One entry per act, not per person: an act that nominates five people is one
piece of news. The output depends only on the data (no clock here), so running
the collector without news never changes the file.
"""
import os
import re
import unicodedata
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED_FILE = os.path.join(ROOT, "feed.xml")
SITE = "https://alexandereis.github.io/tse-dashboard/"
MAX_ENTRIES = 60
NS = "http://www.w3.org/2005/Atom"


def _court(uf):
    return "TSE" if uf == "TSE" else f"TRE-{uf}"


def _job(record):
    return "Analista" if "analista" in (record.get("cargo") or "").lower() else "Técnico"


def _clean(text):
    """Control characters are not allowed in XML, not even escaped."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(text or ""))


def _slug(text):
    plain = unicodedata.normalize("NFD", text or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-") or "ato"


def _act(name):
    return re.sub(r"^(PORTARIA|ATO)\b", lambda m: m.group(1).capitalize(), name or "") or "ato"


def entries(records):
    """Acts, newest first. Aproveitamento stays out, as in every count."""
    groups = {}
    for r in records:
        if r.get("aproveitamento"):
            continue
        if r.get("data"):
            key = (r["data"], "nomeacao", r["uf"], r.get("portaria", ""))
            groups.setdefault(key, {"url": r.get("url", ""), "people": []})["people"].append(r)
        if r.get("situacao") == "sem_efeito" and r.get("sem_efeito_em"):
            key = (r["sem_efeito_em"], "sem-efeito", r["uf"], r.get("sem_efeito_ato", ""))
            groups.setdefault(key, {"url": r.get("sem_efeito_url", ""), "people": []})["people"].append(r)

    out = []
    for (date, kind, uf, act), group in sorted(groups.items(), reverse=True)[:MAX_ENTRIES]:
        people = sorted(group["people"], key=lambda r: r.get("nome", ""))
        n = len(people)
        if kind == "nomeacao":
            jobs = " e ".join(sorted({_job(r) for r in people}))
            title = f"{_court(uf)} convoca {n} de TI ({jobs}): {_act(act)}"
        else:
            title = f"{_court(uf)} torna sem efeito {n} {'nomeação' if n == 1 else 'nomeações'} de TI: {_act(act)}"
        lines = []
        for r in people:
            line = f"{r.get('nome', '')}, {_job(r)}"
            if r.get("classificacao"):
                line += f", {r['classificacao']}º lugar"
            if kind == "sem-efeito" and r.get("sem_efeito_motivo"):
                line += f" ({r['sem_efeito_motivo'].lower()})"
            lines.append(line)
        out.append({
            "id": f"tag:alexandereis.github.io,2026:tse-dashboard/{uf}/{date}/{kind}/{_slug(act)}",
            "title": _clean(title), "date": date, "url": group["url"] or SITE,
            "content": _clean("\n".join(lines)),
        })
    return out


def build(data):
    ET.register_namespace("", NS)
    root = ET.Element(f"{{{NS}}}feed", {"{http://www.w3.org/XML/1998/namespace}lang": "pt-BR"})

    def add(parent, tag, text=None, **attrs):
        el = ET.SubElement(parent, f"{{{NS}}}{tag}", attrs)
        el.text = text
        return el

    add(root, "id", SITE)
    add(root, "title", "Nomeações de TI, Concurso TSE Unificado")
    add(root, "updated", data["atualizado_em"])
    add(root, "link", href=SITE)
    add(root, "link", rel="self", href=SITE + "feed.xml")
    add(add(root, "author"), "name", "Painel de Nomeações TSE Unificado (TI)")
    for item in entries(data["registros"]):
        el = add(root, "entry")
        add(el, "id", item["id"])
        add(el, "title", item["title"])
        add(el, "updated", f"{item['date']}T06:00:00-03:00")
        add(el, "link", href=item["url"])
        add(el, "content", item["content"], type="text")
    ET.indent(root)
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def write(data, path=FEED_FILE):
    """The nominations are already saved when this runs: a problem here is
    reported and never stops the collector."""
    try:
        text = build(data)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return True
    except Exception as e:  # noqa: BLE001 - see docstring
        print(f"! feed.xml não foi atualizado: {type(e).__name__}: {e}")
        return False
