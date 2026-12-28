# -*- coding: utf-8 -*-
"""
Regenera data/nomeacoes.json de forma SEGURA, sem perder nada.

Combina o seed (base curada) com o que já está em data/nomeacoes.json (as
adições que o coletor foi acumulando), sem duplicar — em conflito, o seed vence.
Se o data/nomeacoes.json estiver corrompido/ilegível (ex.: um merge do git
quebrou o arquivo), cai automaticamente para o seed sozinho (modo recuperação).

Use depois de um `git pull`/merge, ou sempre que a base ficar inconsistente.

Uso:  python collector/rebuild_data.py
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anulacoes as anul
import correcoes as corr
import feed
# A chave e os totais são os do coletor: a renomeação (mesma pessoa, mesmo
# cargo, outro ato depois de uma anulação) tem linha própria, e aproveitamento
# não soma nos totais. Duas regras diferentes aqui e lá fariam a regeneração
# apagar a renomeação ou mudar os números do painel.
from collect import chave_registro as chave, totais

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQ_DADOS = os.path.join(RAIZ, "data", "nomeacoes.json")
ARQ_SEED = os.path.join(RAIZ, "seed", "seed.json")
ARQ_ANULACOES = os.path.join(RAIZ, "data", "anulacoes.json")
ARQ_CORRECOES = os.path.join(RAIZ, "data", "correcoes.json")


def data_iso(data_br):
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", data_br or "")
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def _carregar(caminho):
    """Lê um JSON; retorna None se não existir ou estiver corrompido."""
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def main():
    seed = _carregar(ARQ_SEED) or []
    dados = _carregar(ARQ_DADOS)
    if dados is None:
        print("! data/nomeacoes.json ilegível/ausente — recuperando só do seed.")
        atuais = []
    else:
        atuais = dados.get("registros", []) if isinstance(dados, dict) else dados

    # UNIÃO: seed primeiro (vence em conflito), depois o que o coletor acumulou.
    base = {}
    for r in seed:
        r = dict(r)
        r.setdefault("data", data_iso(r.get("data_br", "")))
        base[chave(r)] = r
    add = 0
    for r in atuais:
        if chave(r) not in base:
            base[chave(r)] = anul.limpar_marca(r)
            add += 1

    # As correções do DOU (republicação/retificação) são reaplicadas SEMPRE, como
    # as anulações: o seed guarda a grafia que saiu no ato original e a
    # regeneração a traria de volta como uma segunda pessoa (veja correcoes.py).
    corrigidos, aplicadas = corr.aplicar(list(base.values()),
                                         corr.carregar(ARQ_CORRECOES))
    publicados = sorted(corrigidos,
                        key=lambda r: (r.get("data", ""), r.get("nome", "")),
                        reverse=True)

    # O carimbo de "sem efeito" é reaplicado SEMPRE, por último: o seed e o
    # histórico trazem os registros de volta a cada regeneração (veja anulacoes.py).
    vigentes, sem_efeito = anul.aplicar_anulacoes(publicados, anul.carregar(ARQ_ANULACOES))
    regs = sorted(vigentes + sem_efeito,
                  key=lambda r: (r.get("data", ""), r.get("nome", "")),
                  reverse=True)

    saida = {
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
        **totais(vigentes, sem_efeito),
        "registros": regs,
    }
    os.makedirs(os.path.dirname(ARQ_DADOS), exist_ok=True)
    with open(ARQ_DADOS, "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=2)
    feed.write(saida)
    print(f"data/nomeacoes.json regenerado: {saida['total']} em vigor + "
          f"{saida['total_sem_efeito']} tornadas sem efeito = {saida['total_publicado']} "
          f"do concurso, + {saida['total_aproveitamento']} de aproveitamento = {len(regs)} "
          f"(seed {len(seed)} + {add} vindos da base/coletor; "
          f"{aplicadas} correção(ões) do DOU aplicada(s)).")


if __name__ == "__main__":
    main()
