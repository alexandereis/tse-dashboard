# -*- coding: utf-8 -*-
"""
Testes de COMO a anulação é aplicada à base.

Achar o nome no ato é metade do trabalho; a outra metade é acertar QUAL registro
sai. Errar aqui apaga do painel alguém que foi mesmo nomeado — pior do que o bug
original. As regras que estes testes travam:

  * só sai registro do MESMO tribunal (homônimo em outro TRE não é a mesma pessoa);
  * só sai nomeação ANTERIOR ao ato — quem foi nomeado de novo depois continua;
  * quando o ato cita a portaria desfeita, só aquela nomeação sai (caso real do
    TSE: o mesmo candidato teve duas nomeações, anuladas em atos diferentes).

Rode com:  python3 test_aplicar_anulacoes.py
"""
import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anulacoes import aplicar_anulacoes, carregar, salvar


def reg(uf, nome, data, portaria, cargo="Técnico Judiciário"):
    return {"uf": uf, "nome": nome, "data": data, "portaria": portaria, "cargo": cargo}


def anul(uf, nome, data, portaria_desfeita=""):
    return {"uf": uf, "nome": nome, "data": data, "portaria_desfeita": portaria_desfeita}


CASOS = [
    ("remove a nomeacao anulada",
     [reg("SE", "Ytallo Augusto Santos Lima", "2026-07-28", "PORTARIA Nº 504")],
     [anul("SE", "Ytallo Augusto Santos Lima", "2026-08-31", "504")],
     []),

    ("nao remove homonimo de outro tribunal",
     [reg("SE", "Jonas da Silva", "2026-07-28", "PORTARIA Nº 504"),
      reg("MG", "Jonas da Silva", "2025-08-25", "PORTARIA Nº 188")],
     [anul("MG", "Jonas da Silva", "2025-11-17", "188")],
     ["SE/Jonas da Silva"]),

    ("nao remove nomeacao POSTERIOR ao ato (renomeado depois)",
     [reg("MG", "Daniel Jardim Cordeiro", "2025-11-17", "PORTARIA Nº 288"),
      reg("MG", "Daniel Jardim Cordeiro", "2026-03-10", "PORTARIA Nº 40")],
     [anul("MG", "Daniel Jardim Cordeiro", "2025-12-29", "288")],
     ["MG/Daniel Jardim Cordeiro"]),

    ("com portaria citada, sai so a nomeacao daquela portaria (TSE, 2 anulacoes)",
     [reg("TSE", "Marcus Vinicius Alves de Sousa Amaro", "2026-03-11", "PORTARIA Nº 85",
          "Analista Judiciário"),
      reg("TSE", "Marcus Vinicius Alves de Sousa Amaro", "2026-04-24", "PORTARIA Nº 163")],
     [anul("TSE", "Marcus Vinicius Alves de Sousa Amaro", "2026-03-25", "85")],
     ["TSE/Marcus Vinicius Alves de Sousa Amaro"]),   # sobra a da portaria 163

    ("anulacao sem correspondencia na base nao remove nada",
     [reg("BA", "Fulano de Tal Silva", "2026-01-05", "PORTARIA Nº 10")],
     [anul("BA", "Ciclano Souza Lima", "2026-02-01", "99")],
     ["BA/Fulano de Tal Silva"]),

    ("nome com acento diferente ainda casa",
     [reg("PI", "Heanes José de Sousa Silva", "2026-03-02", "PORTARIA Nº 137")],
     [anul("PI", "HEANES JOSE DE SOUSA SILVA", "2026-03-16", "")],
     []),

    # Depois de uma republicação, a nomeação vale com o nome corrigido, mas o
    # ato que a desfaz pode citar a grafia que saiu no ato original (veja
    # correcoes.py). As duas grafias precisam casar, senão a nomeação desfeita
    # continuaria valendo no painel.
    ("anulacao pela grafia ANTIGA (nome corrigido depois por republicacao)",
     [dict(reg("PB", "Guilherme Ramalho Magalhães", "2026-08-24", "PORTARIA Nº 312",
               "Analista Judiciário"), nome_publicado="Guilherme Ramalho")],
     [anul("PB", "GUILHERME RAMALHO", "2026-10-01", "312")],
     []),
]


def caso_registro_sai_marcado_com_o_que_aconteceu():
    """Quem sai não pode simplesmente sumir.

    Quem procura no painel um nome que viu em outro lugar precisa achá-lo e
    entender por que ele não conta mais — some sem explicação é pior para a
    confiança do que ficar de fora da conta.
    """
    registros = [reg("SE", "Ytallo Augusto Santos Lima", "2026-07-28", "PORTARIA Nº 504")]
    a = anul("SE", "Ytallo Augusto Santos Lima", "2026-08-31", "504")
    a.update({"ato": "PORTARIA Nº 587", "url": "https://www.in.gov.br/x",
              "motivo": "Desistência", "data_br": "31/08/2026"})
    ficam, fora = aplicar_anulacoes(registros, [a])
    problemas = []
    if len(fora) != 1:
        return [f"esperava 1 registro marcado, veio {len(fora)}"]
    m = fora[0]
    esperado = {"situacao": "sem_efeito", "sem_efeito_em": "2026-08-31",
                "sem_efeito_em_br": "31/08/2026", "sem_efeito_ato": "PORTARIA Nº 587",
                "sem_efeito_url": "https://www.in.gov.br/x",
                "sem_efeito_motivo": "Desistência"}
    for k, v in esperado.items():
        if m.get(k) != v:
            problemas.append(f"{k}: {m.get(k)!r} (esperado {v!r})")
    if registros[0].get("situacao"):
        problemas.append("sujou o registro original (deveria trabalhar numa cópia)")
    if ficam:
        problemas.append(f"deixou {len(ficam)} em vigor, esperava 0")
    return problemas


def caso_salvar_sem_novidade_nao_mexe_no_arquivo():
    """Regravar a mesma lista não pode mudar o arquivo.

    O robô roda ~20x por dia. Se o 'atualizado_em' mudasse a cada execução, o
    GitHub Actions abriria um commit por rodada, sem nada de novo dentro.
    """
    caminho = os.path.join(tempfile.mkdtemp(), "anulacoes.json")
    lista = [anul("SE", "Ytallo Augusto Santos Lima", "2026-08-31", "504")]
    salvar(caminho, lista)
    antes = open(caminho, encoding="utf-8").read()
    salvar(caminho, lista)                      # mesma lista, de novo
    depois = open(caminho, encoding="utf-8").read()
    problemas = []
    if antes != depois:
        problemas.append("regravou o arquivo mesmo sem anulação nova")
    salvar(caminho, lista + [anul("MG", "Jonas da Silva", "2025-11-17", "188")])
    if len(carregar(caminho)) != 2:
        problemas.append("não gravou a anulação nova")
    return problemas


def caso_renomeacao_no_dia_da_anulacao():
    """TRE-DF 220 (14/08/2026): o MESMO ato desfaz a 148 e nomeia de novo. A
    renomeação tem a data da anulação; só o número a separa da desfeita."""
    darlan = "Darlan Henrique da Silva Venturelli"
    regs = [reg("DF", darlan, "2026-06-03", "PORTARIA Nº 148", "Analista Judiciário"),
            dict(reg("DF", darlan, "2026-08-14", "PORTARIA Nº 220", "Analista Judiciário"),
                 renomeacao=True)]
    ficaram, sairam = aplicar_anulacoes(regs, [anul("DF", darlan, "2026-08-14", "148")])
    got = ([r["portaria"] for r in ficaram], [r["portaria"] for r in sairam])
    esperado = (["PORTARIA Nº 220"], ["PORTARIA Nº 148"])
    return [] if got == esperado else [f"em vigor / sem efeito: {got} (esperado {esperado})"]


def main():
    ok = True
    for tag, funcao in (("salvar sem novidade nao mexe no arquivo",
                         caso_salvar_sem_novidade_nao_mexe_no_arquivo),
                        ("registro sai marcado com o que aconteceu",
                         caso_registro_sai_marcado_com_o_que_aconteceu),
                        ("renomeacao no mesmo dia da anulacao fica (TRE-DF 148 -> 220)",
                         caso_renomeacao_no_dia_da_anulacao)):
        problemas = funcao()
        if problemas:
            ok = False
            print(f"[FALHA] {tag}")
            for p in problemas:
                print(f"        {p}")
        else:
            print(f"[OK  ] {tag}")

    for tag, registros, anuls, esperado in CASOS:
        ficaram, removidos = aplicar_anulacoes(registros, anuls)
        got = sorted(f'{r["uf"]}/{r["nome"]}' for r in ficaram)
        esp = sorted(esperado)
        status = "OK  " if got == esp else "FALHA"
        if got != esp:
            ok = False
        print(f"[{status}] {tag}")
        print(f"       ficaram={got} (removidos={len(removidos)})")
        if got != esp:
            print(f"       esperado={esp}")
    print("\n==> APLICACAO DE ANULACOES OK" if ok else "\n==> HA FALHAS")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
