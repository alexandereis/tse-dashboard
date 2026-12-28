# -*- coding: utf-8 -*-
"""
Tests of the Atom feed (no network). Run: python collector/test_feed.py
"""
import json
import os
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feed

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

A = "{http://www.w3.org/2005/Atom}"
failures = 0


def check(name, ok, detail=""):
    global failures
    print(("OK   " if ok else "FALHA ") + name + ("" if ok else f"  -> {detail}"))
    failures += not ok


def rec(**kw):
    return {"uf": "SP", "cargo": "Técnico Judiciário", "nome": "Fulana", "classificacao": 0,
            "data": "2026-12-28", "portaria": "PORTARIA Nº 369", "url": "https://x/1", **kw}


def data(*records):
    return {"atualizado_em": "2026-12-28T10:58:18+00:00", "registros": list(records)}


# 1) one entry per act, with everybody in it
e = feed.entries([rec(nome="Bia", classificacao=6), rec(nome="Ana"), rec(nome="Caio", uf="MG", portaria="PORTARIA Nº 405")])
check("one entry per act", len(e) == 2, e)
sp = next(x for x in e if "/SP/" in x["id"])
check("title says court, how many and job", sp["title"] == "TRE-SP convoca 2 de TI (Técnico): Portaria Nº 369", sp["title"])
check("people sorted, rank only when stated", sp["content"] == "Ana, Técnico\nBia, Técnico, 6º lugar", sp["content"])

# 2) an annulment is a second entry and does not change the first one
undone = rec(situacao="sem_efeito", sem_efeito_em="2027-01-10", sem_efeito_ato="PORTARIA Nº 9",
             sem_efeito_url="https://x/9", sem_efeito_motivo="Desistência")
before, after = feed.entries([rec()]), feed.entries([undone])
check("annulment becomes its own entry, on top", len(after) == 2 and after[0]["date"] == "2027-01-10", after)
check("the original entry keeps its id and text", after[1] == before[0], (after[1], before[0]))
check("annulment links to the act that undid it", after[0]["url"] == "https://x/9" and "(desistência)" in after[0]["content"], after[0])

# 3) aproveitamento stays out
check("aproveitamento stays out", feed.entries([rec(aproveitamento={"tipo": "outro_orgao", "orgao": "TJDFT"})]) == [])

# 4) text from the gazette cannot break the XML
xml = feed.build(data(rec(nome='A <b>&"\x07 B')))
check("special characters survive as text", "A <b>&\" B" in ET.fromstring(xml).find(f"{A}entry/{A}content").text, xml)

# 5) same data, same file: the robot must not commit without news
check("output depends only on the data", feed.build(data(rec())) == feed.build(data(rec())))

# 6) a failure here never stops the collector
check("a broken record is reported, not raised", feed.write({"registros": []}, os.path.join(tempfile.gettempdir(), "x.xml")) is False)

# 7) the real base: valid, newest first, unique ids, within the limit
with open(os.path.join(feed.ROOT, "data", "nomeacoes.json"), encoding="utf-8") as f:
    base = json.load(f)
root = ET.fromstring(feed.build(base))
ids = [x.text for x in root.iter(f"{A}id")]
dates = [x.find(f"{A}updated").text for x in root.iter(f"{A}entry")]
check("real base: unique ids", len(ids) == len(set(ids)))
check("real base: newest first", dates == sorted(dates, reverse=True) and 0 < len(dates) <= feed.MAX_ENTRIES, dates[:3])

print("==> FEED OK" if not failures else f"==> {failures} FALHA(S)")
sys.exit(1 if failures else 0)
