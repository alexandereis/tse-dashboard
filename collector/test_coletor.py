# -*- coding: utf-8 -*-
"""
Testes do COLETOR (sem internet): o que ele faz com um ato do DOU antes de
entregá-lo ao parser.

Cobre duas regressões reais, ambas vistas na PORTARIA 196 do TRE-MS (20/08/2026):

 1) O resumo que a BUSCA do DOU devolve é recortado em volta do termo procurado,
    então nem sempre traz o nome do tribunal. O coletor desistia ali mesmo, sem
    abrir a portaria. Agora, se o órgão não sai do resumo, ele abre o texto
    completo (que sempre traz o nome no preâmbulo) e tenta de novo.

 2) O ato só pode ser marcado como "já visto" quando foi REALMENTE avaliado.
    Antes, um ato marcado como visto numa fase que falhou nunca mais era
    reprocessado pelas fases seguintes — a nomeação sumia até alguém notar.

Rode com:  python3 test_coletor.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import collect

# Texto integral da PORTARIA TRE/PRE/GABPRE N.º 196, de 19/08/2026 (resumido).
TEXTO_COMPLETO = (
    "PORTARIA TRE/PRE/GABPRE Nº 196, DE 19 DE AGOSTO DE 2026 O DESEMBARGADOR "
    "CARLOS EDUARDO CONTAR, PRESIDENTE DO EGRÉGIO TRIBUNAL REGIONAL ELEITORAL DE "
    "MATO GROSSO DO SUL, no uso das prerrogativas que lhe são conferidas, resolve: "
    "Art. 1º NOMEAR, nos termos do art. 9º, I, da Lei n.º 8.112, de 11.12.1990, a "
    "candidata LARISSA RIBEIRO LOPES, classificada em 6º lugar no Concurso Público "
    "Unificado realizado pelo Tribunal Superior Eleitoral, para exercer em caráter "
    "efetivo o cargo da carreira judiciária de Técnico Judiciário - Área: Apoio "
    "Especializado Especialidade: Programação de Sistemas, Classe A, Padrão 1. "
    "Art. 2º NOMEAR, nos termos do art. 9º, I, da Lei n.º 8.112, de 11.12.1990, a "
    "candidata RAISSA RINALDI YOSHIOKA, classificada em 7º lugar no Concurso Público "
    "Unificado realizado pelo Tribunal Superior Eleitoral, para exercer em caráter "
    "efetivo o cargo da carreira judiciária de Técnico Judiciário Área: Apoio "
    "Especializado Especialidade: Programação de Sistemas, Classe A, Padrão 1."
)

# Resumo exatamente como a BUSCA do DOU o devolve: recortado em volta do termo
# procurado ("Especialidade Programação de Sistemas") — sem o nome do tribunal.
RESUMO_DA_BUSCA = (
    "em caráter efetivo o cargo da carreira judiciária de Técnico Judiciário - "
    "Área: Apoio Especializado Especialidade ... : Programação de Sistemas , "
    "Classe A, Padrão 1, do Quadro Permanente de Pessoal deste Tribunal, criado ..."
)

ITEM = {
    # A hierarquia do DOU escreve "DO Mato Grosso do Sul" (o nome oficial é "DE").
    "hierarchyStr": "Poder Judiciário/Tribunal Regional Eleitoral do Mato Grosso do Sul",
    "title": "PORTARIA TRE/PRE/GABPRE Nº 196, DE 19 DE AGOSTO DE 2026",
    "urlTitle": "portaria-tre/pre/gabpre-n-196-de-19-de-agosto-de-2026-726666042",
    "content": RESUMO_DA_BUSCA,
    "pubDate": "20/08/2026",
}

ESPERADOS = ["Larissa Ribeiro Lopes", "Raissa Rinaldi Yoshioka"]

# PORTARIA 587 do TRE-SE (DOU de 31/08/2026): desfez a nomeação publicada em
# 28/07/2026. O coletor precisa devolver isso como ANULAÇÃO — sem ela, o nomeado
# fica no painel para sempre, porque o seed o traz de volta a cada execução.
TEXTO_ANULACAO = (
    "PORTARIA Nº 587, DE 28 DE AGOSTO DE 2026 A PRESIDENTE DO TRIBUNAL REGIONAL "
    "ELEITORAL DE SERGIPE, no uso das atribuições que lhe são conferidas pelo artigo "
    "28, inciso XXXIV, do Regimento Interno, resolve: Art. 1º Tornar sem efeito a "
    "Portaria de Pessoal nº 504, de 23 de Julho de 2026, publicada no Diário Oficial "
    "da União nº 140, Seção 2, de 28 de Julho de 2026, referente à nomeação do "
    "candidato YTALLO AUGUSTO SANTOS LIMA, para o cargo de Técnico Judiciário, Área "
    "de Apoio Especializado, Especialidade Programação de Sistemas."
)

ITEM_ANULACAO = {
    "hierarchyStr": "Poder Judiciário/Tribunal Regional Eleitoral de Sergipe",
    "title": "PORTARIA Nº 587, DE 28 DE AGOSTO DE 2026",
    "urlTitle": "portaria-n-587-de-28-de-agosto-de-2026-729057471",
    "content": "",
    "pubDate": "31/08/2026",
}


def _com_download(resposta):
    """Troca o download da portaria por uma resposta fixa (sem internet)."""
    original = collect.baixar_texto_portaria
    collect.baixar_texto_portaria = lambda ut, tentativas=3: resposta
    return original


def caso_resumo_sem_nome_do_tribunal():
    """A busca não traz o nome do tribunal no resumo — o texto completo traz."""
    original = _com_download((TEXTO_COMPLETO, "https://www.in.gov.br/x"))
    try:
        regs, anuls, avaliado = collect.processar_portaria(ITEM)
    finally:
        collect.baixar_texto_portaria = original
    nomes = [r["nome"] for r in regs]
    ufs = {r["uf"] for r in regs}
    problemas = []
    if nomes != ESPERADOS:
        problemas.append(f"nomes {nomes} (esperado {ESPERADOS})")
    if ufs != {"MS"}:
        problemas.append(f"uf {ufs} (esperado {{'MS'}})")
    if not avaliado:
        problemas.append("marcou como NÃO avaliado, mas o texto veio inteiro")
    return problemas


def caso_download_falhou_nao_marca_como_visto():
    """Se a portaria não abriu, o ato NÃO pode ser dado por avaliado — senão as
    fases seguintes (e as próximas execuções) o pulam para sempre."""
    original = _com_download(("", "https://www.in.gov.br/x"))
    try:
        regs, anuls, avaliado = collect.processar_portaria(ITEM)
    finally:
        collect.baixar_texto_portaria = original
    problemas = []
    if avaliado:
        problemas.append("marcou como avaliado mesmo sem conseguir o texto")
    if regs:
        problemas.append(f"extraiu {[r['nome'] for r in regs]} de um resumo cortado")
    return problemas


def caso_ato_de_anulacao_vira_anulacao():
    """Ato que torna sem efeito uma nomeacao: sai como ANULACAO, nunca como
    nomeacao nova (o texto cita cargo e especialidade de TI logo em seguida)."""
    original = _com_download((TEXTO_ANULACAO, "https://www.in.gov.br/x"))
    try:
        regs, anuls, avaliado = collect.processar_portaria(ITEM_ANULACAO)
    finally:
        collect.baixar_texto_portaria = original
    problemas = []
    nomes = [a["nome"] for a in anuls]
    if nomes != ["Ytallo Augusto Santos Lima"]:
        problemas.append(f"anulacoes {nomes} (esperado ['Ytallo Augusto Santos Lima'])")
    if anuls and anuls[0].get("uf") != "SE":
        problemas.append(f"uf {anuls[0].get('uf')} (esperado SE)")
    if anuls and anuls[0].get("portaria_desfeita") != "504":
        problemas.append(f"portaria desfeita {anuls[0].get('portaria_desfeita')} (esperado 504)")
    if anuls and anuls[0].get("data") != "2026-08-31":
        problemas.append(f"data {anuls[0].get('data')} (esperado 2026-08-31)")
    if regs:
        problemas.append(f"virou nomeacao: {[r['nome'] for r in regs]}")
    return problemas


ITEM_ANULACAO_RS = {
    "hierarchyStr": "Poder Judiciário/Tribunal Regional Eleitoral do Rio Grande do Sul",
    "title": "PORTARIA TRE-RS P Nº 2.779, DE 28 DE AGOSTO DE 2026",
    "urlTitle": "portaria-tre-rs-p-n-2.779-de-28-de-agosto-de-2026-730202857",
    "content": "",
    "pubDate": "04/09/2026",
}

# Texto real (DOU de 04/09/2026). O ato diz o motivo com todas as letras.
TEXTO_ANULACAO_RS = (
    "PORTARIA TRE-RS P Nº 2.779, DE 28 DE AGOSTO DE 2026 A PRESIDENTE DO TRIBUNAL REGIONAL "
    "ELEITORAL, no exercício de suas atribuições legais e regimentais, resolve: Art. 1º TORNAR SEM "
    "EFEITO, tendo em vista Termo de Desistência Definitiva firmado pelo candidato, a Portaria "
    "TRE-RS P n. 2.751, de 5 de agosto de 2026, publicada na edição do Diário Oficial da União de "
    "10 de agosto de 2026, que nomeou MATEUS ARSAND, classificado em 16º lugar na classificação da "
    "lista geral de candidatos em Concurso Público de Provas, destinado ao provimento das vagas "
    "deste Tribunal, para ocupar o cargo de Técnico Judiciário, Área Administrativa, Classe A, "
    "Padrão 1, do Quadro de Pessoal deste Tribunal, criado pela Lei nº 15.374, de 02.04.2026. "
    "Art. 2º Esta Portaria entra em vigor na data de sua publicação."
)


def caso_anulacao_leva_o_motivo():
    """A anulação sai com o MOTIVO que o ato declara. Sem isso a aba Movimentações
    dizia "motivo não declarado" para tudo que o robô pegava, mesmo quando o ato
    dizia "desistência" com todas as letras."""
    original = _com_download((TEXTO_ANULACAO_RS, "https://www.in.gov.br/x"))
    try:
        regs, anuls, avaliado = collect.processar_portaria(ITEM_ANULACAO_RS)
    finally:
        collect.baixar_texto_portaria = original
    problemas = []
    if [a["nome"] for a in anuls] != ["Mateus Arsand"]:
        problemas.append(f"anulacoes {[a['nome'] for a in anuls]} (esperado ['Mateus Arsand'])")
    if anuls and anuls[0].get("motivo") != "Desistência":
        problemas.append(f"motivo {anuls[0].get('motivo')!r} (esperado 'Desistência')")
    if anuls and anuls[0].get("portaria_desfeita") != "2.751":
        problemas.append(f"portaria desfeita {anuls[0].get('portaria_desfeita')!r} (esperado '2.751')")
    if regs:
        problemas.append(f"virou nomeacao: {[r['nome'] for r in regs]}")
    return problemas


def _item_inlabs(hierarquia, titulo, texto, data="03/12/2026"):
    return {"hierarchyStr": hierarquia, "title": titulo, "pubDate": data, "urlTitle": "",
            "content": "", "texto": texto, "url": "https://pesquisa.in.gov.br/x#materia=1",
            "idMateria": "1"}


TO_928_929 = (
    "PORTARIA PRES/DG/SGP/COEDE/SEGED Nº 928, DE 1º DE DEZEMBRO DE 2026 O PRESIDENTE DO TRIBUNAL "
    "REGIONAL ELEITORAL DO TOCANTINS resolve: Art. 1º Nomear, em caráter efetivo, o candidato PABLO "
    "CORREA COSTA, para exercer, neste Tribunal, o cargo de Analista Judiciário, Área Apoio "
    "Especializado, Especialidade Tecnologia da Informação, Classe A, Padrão 1. Art. 2º Esta Portaria "
    "entra em vigor na data da sua publicação. Des. ADOLFO AMARO MENDES PORTARIA "
    "PRES/DG/SGP/COEDE/SEGED Nº 929, DE 1º DE DEZEMBRO DE 2026 O PRESIDENTE DO TRIBUNAL REGIONAL "
    "ELEITORAL DO TOCANTINS resolve: Art. 1º Nomear, em caráter efetivo, o candidato RIVALDO SOARES "
    "DO NASCIMENTO, para exercer, neste Tribunal, o cargo de Analista Judiciário, Área Apoio "
    "Especializado, Especialidade Tecnologia da Informação, Classe A, Padrão 1. Art. 2º Esta Portaria "
    "entra em vigor na data da sua publicação. Des. ADOLFO AMARO MENDES")

DF_220 = (
    "PORTARIA Nº 220, DE 12 DE AGOSTO DE 2026 O PRESIDENTE DO TRIBUNAL REGIONAL ELEITORAL DO DISTRITO "
    "FEDERAL resolve: Art. 1º Tornar sem efeito a nomeação do candidato Darlan Henrique da Silva "
    "Venturelli, para o cargo efetivo de Analista Judiciário, Área: Apoio Especializado, Especialidade: "
    "Tecnologia da Informação, de que trata a Portaria Presidência nº 148/2026, publicada no Diário "
    "Oficial da União do dia 3 de junho de 2026, em razão de apresentação de termo de desistência "
    "temporária. Art. 2º Nomear o candidato Darlan Henrique da Silva Venturelli, classificado em 4º lugar "
    "na cota reservada a candidatos com deficiência no Concurso Público de Provas, para ocupar o cargo "
    "efetivo de Analista Judiciário, Área: Apoio Especializado, Especialidade: Tecnologia da Informação, "
    "Classe A, Padrão 1, do Quadro de Pessoal Permanente deste Tribunal.")

TJDFT_651 = (
    "PORTARIA GPR Nº 651, DE 8 DE OUTUBRO DE 2026 O PRESIDENTE DO TRIBUNAL DE JUSTIÇA DO DISTRITO "
    "FEDERAL E DOS TERRITÓRIOS resolve: Art. 1º Nomear as pessoas candidatas abaixo habilitadas na ampla "
    "concorrência do Concurso Público Unificado da Justiça Eleitoral do Tribunal Regional Eleitoral do "
    "Distrito Federal, para o cargo efetivo de Técnico Judiciário, Área Apoio Especializado, "
    "Especialidade Programação de Sistemas, Classe A, Padrão 1, do Quadro de Pessoal deste Órgão: I - "
    "Gustavo Pedro Lima de Faria; e II - Alyne do Nascimento Silva. Art. 2º Esta Portaria entra em vigor "
    "na data de sua publicação.")

MT_292 = (
    "PORTARIA TRE/MT Nº 292, DE 2 DE JULHO DE 2026 A PRESIDENTE DO TRIBUNAL REGIONAL ELEITORAL DE MATO "
    "GROSSO, CONSIDERANDO a realização do Concurso Público Nacional Unificado da Justiça Eleitoral; "
    "CONSIDERANDO a autorização concedida pelo Tribunal Regional do Trabalho da 23ª Região para o "
    "aproveitamento, por este Tribunal, de candidatos aprovados em seu concurso público, resolve: Art. 1º "
    "Nomear o candidato EVERSON ANTONIO DA SILVA, classificado em 20º lugar na categoria ampla "
    "concorrência, no Concurso Público de Provas do Tribunal Regional do Trabalho da 23ª Região, para "
    "exercer em caráter efetivo o cargo de Técnico Judiciário, Área: Apoio Especializado, Especialidade: "
    "Programação de Sistemas. Art. 2º Esta Portaria entrará em vigor na data da sua publicação.")


def caso_materia_com_varios_atos():
    """Cada nomeado sai com a portaria do PRÓPRIO bloco (TRE-TO, 03/12/2026)."""
    item = _item_inlabs("Poder Judiciário/Tribunal Regional Eleitoral do Tocantins",
                        "PORTARIA PRES/DG/SGP/COEDE/SEGED Nº 928, DE 1º DE DEZEMBRO DE 2026", TO_928_929)
    regs, _, _ = collect.processar_portaria(item, texto=item["texto"])
    got = sorted((r["nome"], r["portaria"]) for r in regs)
    esperado = [("Pablo Correa Costa", "PORTARIA Nº 928"), ("Rivaldo Soares do Nascimento", "PORTARIA Nº 929")]
    return [] if got == esperado else [f"veio {got}"]


def caso_renomeacao_no_mesmo_ato():
    """TRE-DF 220: desfaz a nomeação da Portaria 148 e nomeia a mesma pessoa de
    novo. Saem as duas coisas: a anulação da 148 e a nomeação da 220."""
    item = _item_inlabs("Poder Judiciário/Tribunal Regional Eleitoral do Distrito Federal/Presidência",
                        "PORTARIA Nº 220, DE 12 DE AGOSTO DE 2026", DF_220, data="14/08/2026")
    regs, anuls, _ = collect.processar_portaria(item, texto=item["texto"])
    problemas = []
    if [(r["nome"], r["portaria"]) for r in regs] != [("Darlan Henrique da Silva Venturelli", "PORTARIA Nº 220")]:
        problemas.append(f"nomeações: {[(r['nome'], r['portaria']) for r in regs]}")
    if [(a["nome"], a["portaria_desfeita"]) for a in anuls] != [("Darlan Henrique da Silva Venturelli", "148")]:
        problemas.append(f"anulações: {[(a['nome'], a['portaria_desfeita']) for a in anuls]}")
    return problemas


def caso_base_guarda_a_renomeacao():
    """A base é por (tribunal, cargo, nome). A renomeação depois de uma anulação
    é outra nomeação e precisa de linha própria — mas só ela: o mesmo ato lido de
    novo, ou outro ato com o mesmo nome sem anulação no meio, não duplica."""
    antiga = {"uf": "DF", "cargo": "Analista Judiciário", "nome": "Darlan Henrique da Silva Venturelli",
              "data": "2026-06-03", "portaria": "PORTARIA Nº 148"}
    nova = dict(antiga, data="2026-08-14", portaria="PORTARIA Nº 220")
    anul_148 = {"uf": "DF", "nome": "Darlan Henrique da Silva Venturelli", "portaria_desfeita": "148",
                "data": "2026-08-14"}
    problemas = []
    base = {collect.chave_registro(antiga): dict(antiga)}
    if collect.somar_novos(base, [nova], [anul_148]) != 1 or len(base) != 2:
        problemas.append(f"renomeação não entrou: {sorted(base)}")
    if collect.somar_novos(base, [dict(nova)], [anul_148]) != 0 or len(base) != 2:
        problemas.append("a mesma renomeação lida de novo duplicou")
    base = {collect.chave_registro(antiga): dict(antiga)}
    if collect.somar_novos(base, [nova], []) != 0:
        problemas.append("sem anulação da 148, a 220 não é renomeação (é o mesmo nome em outro ato)")
    # as duas nomeações na mesma execução, na ordem em que o coletor as acha
    # (da mais nova para a mais velha)
    base = {}
    if collect.somar_novos(base, [nova, antiga], [anul_148]) != 2:
        problemas.append(f"148 e 220 na mesma execução: {sorted(base)}")
    return problemas


def caso_coleta_separa_original_e_republicacao():
    """A coleta junta o mesmo nomeado lido duas vezes no MESMO ato (INLabs e
    portal, por exemplo), mas não a republicação (TRE-PB 312: original em 24/08,
    republicada em 16/09). Com a janela longa, um apagava o outro e a correção
    via uma republicação sem metade dos nomes ("não traz mais fulano")."""
    lucas = {"uf": "PB", "cargo": "Técnico Judiciário", "nome": "Lucas Pereira Castanheira Nascimento",
             "portaria": "PORTARIA Nº 312", "data": "2026-08-24"}
    repub = dict(lucas, data="2026-09-16", _correcao={"tipo": "republicacao"})
    outra_fonte = dict(lucas, url="https://www.in.gov.br/x")
    problemas = []
    if collect.chave_coleta(lucas) == collect.chave_coleta(repub):
        problemas.append("original e republicação caíram na mesma chave")
    if collect.chave_coleta(lucas) != collect.chave_coleta(outra_fonte):
        problemas.append("o mesmo ato lido em duas fontes virou dois registros")
    return problemas


def caso_aproveitamento_marcado():
    """Os dois aproveitamentos saem marcados: outro órgão nomeando candidato do
    concurso (TJDFT, lista do TRE-DF) e TRE nomeando candidato de outro
    concurso (TRE-MT, concurso do TRT-23)."""
    problemas = []
    item = _item_inlabs("Poder Judiciário/Tribunal de Justiça do Distrito Federal e dos Territórios/Presidência",
                        "PORTARIA GPR Nº 651, DE 8 DE OUTUBRO DE 2026", TJDFT_651, data="14/10/2026")
    regs, _, _ = collect.processar_portaria(item, texto=item["texto"])
    marcas = {(r["uf"], str(r.get("aproveitamento"))) for r in regs}
    if marcas != {("DF", str({"tipo": "outro_orgao", "orgao": "TJDFT"}))} or len(regs) != 2:
        problemas.append(f"TJDFT 651: {marcas} ({len(regs)} nomeados)")
    item = _item_inlabs("Poder Judiciário/Tribunal Regional Eleitoral de Mato Grosso",
                        "PORTARIA TRE/MT Nº 292, DE 2 DE JULHO DE 2026", MT_292, data="07/07/2026")
    regs, _, _ = collect.processar_portaria(item, texto=item["texto"])
    if [(r["uf"], r.get("aproveitamento")) for r in regs] != [("MT", {"tipo": "outro_concurso", "orgao": "TRT-23"})]:
        problemas.append(f"MT 292: {[(r['uf'], r.get('aproveitamento')) for r in regs]}")
    item = _item_inlabs("Poder Judiciário/Tribunal Regional Eleitoral do Tocantins",
                        "PORTARIA PRES/DG/SGP/COEDE/SEGED Nº 928, DE 1º DE DEZEMBRO DE 2026", TO_928_929)
    regs, _, _ = collect.processar_portaria(item, texto=item["texto"])
    if any(r.get("aproveitamento") for r in regs):
        problemas.append("nomeação do próprio concurso saiu marcada como aproveitamento")
    return problemas


def caso_totais_sem_aproveitamento():
    """Aproveitamento fica no arquivo (aparece na lista), mas fora dos totais."""
    vig = [{"nome": "A"}, {"nome": "B", "aproveitamento": {"tipo": "outro_orgao", "orgao": "TJDFT"}}]
    sem = [{"nome": "C"}, {"nome": "D", "aproveitamento": {"tipo": "outro_concurso", "orgao": "TRT-23"}}]
    t = collect.totais(vig, sem)
    esperado = {"total": 1, "total_publicado": 2, "total_sem_efeito": 1, "total_aproveitamento": 2}
    return [] if t == esperado else [f"veio {t}"]


CASOS = {
    "matéria com várias portarias: cada nomeado com a sua (TRE-TO 928/929)": caso_materia_com_varios_atos,
    "renomeação no mesmo ato que tornou sem efeito (TRE-DF 220)": caso_renomeacao_no_mesmo_ato,
    "base guarda a renomeação sem duplicar o resto": caso_base_guarda_a_renomeacao,
    "coleta separa o ato original da republicação (TRE-PB 312)": caso_coleta_separa_original_e_republicacao,
    "aproveitamento marcado (TJDFT 651, TRE-MT 292)": caso_aproveitamento_marcado,
    "totais não contam aproveitamento": caso_totais_sem_aproveitamento,
    "busca: resumo sem o nome do tribunal (TRE-MS 196)": caso_resumo_sem_nome_do_tribunal,
    "download falhou: ato não conta como avaliado": caso_download_falhou_nao_marca_como_visto,
    "ato que torna sem efeito vira anulação (TRE-SE 587)": caso_ato_de_anulacao_vira_anulacao,
    "anulação leva o motivo e a portaria desfeita (TRE-RS 2.779)": caso_anulacao_leva_o_motivo,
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
    print("\n==> COLETOR OK" if ok else "\n==> HA FALHAS")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
