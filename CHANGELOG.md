# Histórico de versões

Este arquivo registra as mudanças do painel ao longo do tempo. A versão atual
também aparece no rodapé do site.

O número segue o formato **MAIOR.MENOR.CORREÇÃO**:
- **MAIOR**: mudança grande, que altera bastante o funcionamento.
- **MENOR**: recurso novo, sem quebrar o que já existia.
- **CORREÇÃO**: pequenos ajustes e correções.

> Dica: no GitHub você pode marcar cada versão em **Releases → Create a new
> release**, criando uma "tag" (ex.: `v1.1.0`). Assim fica fácil voltar a uma
> versão anterior se precisar.

---

## [2.0.2] — 2026-12-28

**Rodapé mais curto**

- O rodapé não mostra mais o número da versão nem a frase sobre o robô. A fonte
  dos dados e o aviso para confirmar na portaria oficial continuam lá.
- O histórico de versões segue neste arquivo.
- Nenhum dado muda.

## [2.0.1] — 2026-12-28

**Um link adulterado travava a página**

O filtro de cargo pode vir no endereço (`?cargo=analista`). Com certas palavras
internas do JavaScript no lugar do cargo, como `constructor`, a página aceitava o
valor, parava de carregar e continuava assim nas visitas seguintes, porque a
escolha fica salva no navegador. Nenhum dado era exposto.

- O painel só aceita os cargos e tribunais que existem. Quem tiver caído no
  problema volta ao normal ao abrir o painel de novo.
- Teste novo em `tests/core.test.js` (agora são 20). No navegador, quatro links
  adulterados abrem a página normalmente.
- Nenhum dado muda.

## [2.0.0] — 2026-12-28

**Painel redesenhado: responde primeiro se saiu convocação, mostra o prazo do
concurso e compara a sua classificação com a fila**

Os dados são os mesmos da versão anterior: 339 nomeações em vigor, 388 já
publicadas, 49 sem efeito e 8 de aproveitamento fora da conta. Mudou a forma de
mostrar, e o que dá para descobrir com eles.

**Novidades**

- **A primeira frase responde a pergunta do dia**: "Hoje saíram 4 convocações: 3
  no TRE-SP e 1 no TRE-MG". Em dia sem portaria, diz quando saíram as últimas.
- **Quando o robô leu o Diário.** Antes aparecia só a data do último dado novo, e
  numa semana parada parecia que o painel tinha quebrado. Se a última leitura
  falhar, a página avisa.
- **Desde a sua última visita**: quem entrou e quem teve a nomeação desfeita.
- **Até quando vale o concurso**: Técnico até 28/05/2027 e Analista até
  02/07/2027. São dois anos a partir da homologação (Editais nº 33 e nº 38), que
  o TSE pode prorrogar uma vez por mais dois (item 14.29 do edital).
- **Vagas do edital ao lado das convocações**: eram 107 em TI, e já saíram 388.
- **Sua posição na fila**, na ficha de cada tribunal: informe a classificação e
  veja quantas convocações faltam, no mínimo. É referência, não previsão: o
  edital alterna a lista geral com as de cotas, cada uma com numeração própria, e
  nem toda portaria informa a classificação. Fica só no seu navegador.
- **Seguir um tribunal**, para vê-lo sempre na visão geral.
- **Aviso com o painel fechado**: um feed (`feed.xml`) para leitores como Feedly e
  Inoreader, com uma entrada por portaria.
- **Analista ou Técnico no painel inteiro.** A aba "Por Cargo" virou um filtro no
  topo, que vale para todos os números, gráficos e listas, e fica lembrado.
- **Classificação** na lista e no CSV, quando a portaria informa.
- **Links de busca**: o endereço guarda o filtro da lista. Os antigos, como
  `#SP`, continuam valendo.

**Correções**

- Janeiro de 2026, que não teve nenhuma nomeação, sumia do gráfico por mês. Agora
  aparece com zero.
- O gráfico do total acumulado só tinha os dias com portaria, todos à mesma
  distância, e um mês parado parecia um dia. O eixo agora segue o calendário.
- O "ritmo recente" contava o mês ainda em andamento e parecia sempre em queda.
  Agora compara os últimos 90 dias com os 90 anteriores.
- O TSE não aparecia no mapa.
- Analista e Técnico eram dois tons de roxo difíceis de separar, ainda mais para
  daltônicos. Agora são azul e laranja.
- No celular, a tabela não rola mais para o lado.
- O mapa e os gráficos agora funcionam pelo teclado.

**Por dentro**

- Sem Tailwind, Chart.js e html2canvas. Num celular simples em rede lenta
  (simulação, mediana de 3 cargas), a página aparece em 0,8 s em vez de 3,2 s, e
  os números em 1,9 s em vez de 4,3 s. O peso caiu de 308 KB para 146 KB.
- Todo texto vindo do Diário é escapado, e a página só executa código do próprio
  site.
- Vagas e datas do concurso ficam em `data/contest.json`, com os links oficiais.
- Testes: 19 da lógica da página (`tests/core.test.js`), 12 do feed
  (`collector/test_feed.py`) e os 8 arquivos que já existiam, todos passando. No
  navegador, 37 verificações, entre elas um registro com HTML malicioso, que
  aparece como texto. Contraste conferido nos dois temas, em todas as abas.

## [1.21.1] — 2026-12-07

**Selo de aproveitamento: texto do Diário escapado antes de ir para a página**

O selo novo da 1.21.0 mostra o órgão dono do concurso ("TJDFT", "concurso
TRT-23"). Quando o coletor não conhece a sigla do órgão, ele guarda o nome por
extenso, tirado do texto do Diário, e esse texto ia direto para o HTML da Lista
Completa. O Diário é fonte oficial e chega sem HTML, então o risco era
pequeno. Mesmo assim, texto de terceiro não deve virar código na página.

- O painel escapa o nome do órgão e a explicação do selo (`< > & " '` viram
  texto).
- O coletor só guarda o nome por extenso com letras, números, espaços e hífen,
  até 80 caracteres.
- Teste: `test_parser.py` confere que um nome de órgão com HTML sai limpo e que
  o nome comum não muda. No navegador, um registro de teste com
  `<img onerror=…>` aparece como texto, sem criar elemento.
- Nenhum dado muda. Os 8 registros de aproveitamento têm siglas conhecidas
  (TJDFT e TRT-23).

## [1.21.0] — 2026-12-07

**Conferência com outro painel: portarias trocadas no TRE-TO, uma renomeação
que faltava e o aproveitamento fora da conta**

Comparando o painel, nomeação por nomeação, com outro painel público do mesmo
concurso, sobraram quatro tipos de diferença. Cada uma foi conferida no Diário
Oficial. Em três delas, o erro era do nosso painel.

**1. Número de portaria errado em sete nomeações do TRE-TO.** O TRE-TO publica
uma portaria para cada nomeado, todas juntas numa matéria só do Diário. O
título da matéria traz só o número da primeira, e todos os nomeados saíam com
ele. Corrigidas, conferindo no Diário (as de julho nas páginas da edição, porque
o INLabs não guarda mais julho):

- 20/07 — Luis Henrique Carrara (Portaria 373, não 372), Antônia Silva de Sousa
  (374), Davi Gonçalves Simões (378) e Juscelino Teixeira da Silva Júnior (379).
  Matheus Felipe Tomadão Michels é mesmo da 372;
- 27/07 — Evair de Jesus Silva Cunha (411, não 410);
- 28/10 — André Borba Netto Assis (813, não 812; a 812 é a que torna sem efeito
  a nomeação de Arnaldo Coelho Teixeira Júnior);
- 03/12 — Rivaldo Soares do Nascimento (929, não 928).

Agora o coletor separa as portarias de uma mesma matéria pelo cabeçalho de
cada uma ("PORTARIA … Nº 929, DE 1º DE DEZEMBRO DE 2026", em caixa alta ou
não, seguido da autoridade que assina). Cada nomeado e cada anulação saem com
o número do próprio ato. Portaria citada no meio do texto não abre um ato
novo.

**2. Uma renomeação que faltava — TRE-DF, Portaria 220 (14/08/2026).** Darlan
Henrique da Silva Venturelli foi nomeado Analista de TI pela Portaria 148
(03/06) e pediu desistência temporária. A Portaria 220 torna sem efeito a 148
(Art. 2º) e, seis artigos depois, o nomeia de novo (Art. 8º). O parser via o "tornar
sem efeito" e descartava o nome no ato inteiro. A base, que guardava uma linha
por pessoa e cargo em cada tribunal, também não tinha lugar para uma segunda
nomeação da mesma pessoa. Agora as duas portarias aparecem. A 220 entra **já
como sem efeito**: o TRE-DF a desfez pela Portaria 277 (14/10), por nova
desistência, e essa anulação já estava no arquivo, esperando a nomeação que ela
desfaz. A renomeação só ganha linha própria quando há, entre as duas
nomeações, uma anulação do primeiro ato. A mesma pessoa lida de novo no mesmo
ato continua sendo um registro só.

Na varredura da 1.20.0, a Portaria 220 apareceu como suspeita e foi dada como
inofensiva. Estava errado. A varredura agora acusa esse caso: quem está na
base só com nomeações desfeitas e aparece num ato novo conta como nomeação que
falta.

**3. Aproveitamento sai da conta.** Oito nomeações não são do concurso
unificado feitas por um tribunal eleitoral:

- **TJDFT, 14/10 (Portarias GPR 651, 652 e 653)** — seis candidatos da lista do
  TRE-DF nomeados Técnico, Programação de Sistemas, para o quadro do próprio
  TJDFT: Gustavo Pedro Lima de Faria, Alyne do Nascimento Silva, Bruno Eric de
  Almeida Santana, Mateus de Souza Pequeno Furtado de Mendonça, Daniel Primo de
  Melo e Mariana Aparecida Pereira;
- **TRE-MT, 07/07 (Portarias 292 e 293)** — Everson Antonio da Silva e Leno
  Grazianny Fragoso de Moraes, Técnico, Programação de Sistemas, candidatos do
  **concurso do TRT-23**, aproveitados pelo TRE-MT. (Leno também foi nomeado
  Analista de TI pelo TRE-MT em 01/12, pelo concurso unificado; essa nomeação
  conta normalmente.)

Até a 1.20.0 elas contavam (as do TJDFT, no TRE-DF). Agora aparecem na Lista
Completa com o selo **aproveitamento** e no CSV, numa coluna própria, mas
ficam fora de todos os números, do mapa, dos gráficos, dos cards por estado e
das convocações do dia. O outro painel não lista nenhuma delas. O coletor marca
o aproveitamento sozinho: ato de órgão fora da Justiça Eleitoral que nomeia
candidato do concurso vira "aproveitamento · TJDFT". Ato de TRE que nomeia
candidato "classificado … no Concurso Público … do Tribunal Regional do
Trabalho da 23ª Região" vira "aproveitamento · concurso TRT-23".

**4. Erro do outro painel:** Teo Milanez Brandão (TRE-SP, Portaria 209 de 2025)
aparece lá como "Brandãoo". Aqui nada muda.

**Resultado:** as **375 publicações do concurso** batem nos dois painéis,
nomeação por nomeação, com a mesma data e o mesmo número de portaria. As
únicas diferenças restantes são as 8 de aproveitamento, que o outro painel não
lista, e a grafia do Teo.

**Também nesta versão**
- O JSON ganha `total_aproveitamento`. `total`, `total_publicado` e
  `total_sem_efeito` passam a contar só o concurso.
- O log do coletor diz **quem** entrou, depois de aplicar as correções do DOU.
  Antes, a republicação do TRE-PB 312 aparecia como "novo registro" toda vez
  que o ato original era lido de novo.
- Com a janela longa de recuperação (que alcança o ato original e a
  republicação), a coleta deixava um apagar o outro. A conferência de correções
  então acusava, por engano, que a republicação da Portaria 312 do TRE-PB "não
  traz mais" dois nomeados. Os dados não eram afetados, mas o alarme era
  falso. Agora a coleta só junta o mesmo nome no mesmo ato **e** na mesma
  edição.
- `rebuild_data.py` usa a mesma chave e os mesmos totais do coletor. Com regras
  diferentes, a regeneração apagaria a renomeação ou mudaria os números.

**Dados**
- **329 em vigor, 375 publicadas, 46 sem efeito**, mais 8 de aproveitamento
  fora da conta (antes: 337 / 382 / 45, com o aproveitamento dentro). TRE-DF
  passa de 18 para 12 em vigor e TRE-MT, de 7 para 5.
- Seed: 7 portarias corrigidas, 8 marcas de aproveitamento e a Portaria 220 do
  TRE-DF (382 → 383 registros).
- Coletor rodado localmente com a janela de 120 dias (para alcançar 14/08) e
  com a de 10. Da segunda execução em diante, a resposta é "Nenhuma
  novidade". O `rebuild_data.py` reproduz o mesmo arquivo.
- Testes: `test_coletor.py` 4 → 10 casos (portarias de uma mesma matéria,
  renomeação no ato que desfaz, base que guarda a renomeação sem duplicar,
  original e republicação separados na coleta, marcação do aproveitamento e
  totais), `test_parser.py` 43 → 46,
  `test_correcoes.py` 12 → 13, `test_aplicar_anulacoes.py` 9 → 10 e
  `test_auditoria.py` 5 → 6. Cada teste de correção foi visto falhar com a
  correção desligada. O de `test_aplicar_anulacoes.py` protege o que já estava
  certo: a anulação da 148 não atinge a 220, publicada no mesmo dia.
- **Coletor antigo × novo, ato a ato, nos 1.206 atos do acervo do INLabs** (10/08
  a 04/12): só mudaram os atos citados acima (TRE-DF 220, TJDFT 651, 652 e 653,
  TRE-TO 812/813 e 928/929). Nenhuma nomeação perdida e nenhuma anulação
  alterada.
- **Varredura de 10/08 a 07/12 pelo INLabs**, com o parser e a base desta
  versão: 81 dias úteis, 1.217 atos da Justiça Eleitoral, 125 nomeados de TI e
  53 anulações lidos. **Zero nomeado fora da base, zero anulação fora do
  arquivo e zero ato suspeito.** A Portaria 220 do TRE-DF, que sobrava na
  1.20.0, deixou de aparecer.

## [1.20.0] — 2026-12-07

**O painel ficou parado de 24/11 a 07/12 — o site do Diário Oficial saiu do ar
e o robô não avisou ninguém**

**O que aconteceu.** Desde 23/11/2026 (a edição daquele dia ainda foi lida de
manhã) o portal do Diário Oficial da União (www.in.gov.br) responde "Não foi
possível encontrar a página solicitada" para tudo — a edição do dia, a busca e
a página de cada portaria. A própria Imprensa Nacional pôs no site dela o aviso
"Busca do DOU em manutenção temporária". O robô do painel lia o Diário **só**
por esse portal (e, de reserva, pelo Escavador, que também passou a recusar o
acesso). Nas duas semanas seguintes ele rodou 34 vezes, não conseguiu ler
nenhuma edição, anotou "edição indisponível (pulando)" e terminou cada execução
como **sucesso**. Nada de novo entrou no painel e ninguém foi avisado — nem
pela varredura mensal de 02/12, que também passou "verde" sem ter lido um único
dia.

**O que mudou.**

- **Nova fonte principal: o INLabs**, o canal oficial de dados abertos do DOU,
  mantido pela própria Imprensa Nacional para quem processa o Diário de forma
  automática. Ele entrega, por dia, um arquivo com o texto **integral** de cada
  ato da Seção 2 (inclusive as edições extras) e guarda os últimos 120 dias.
  Continua no ar com o portal fora. O acesso usa uma conta gratuita, guardada
  nos segredos do repositório (`INLABS_EMAIL` e `INLABS_SENHA`); localmente, no
  `.env`, que não vai para o Git. O portal e o Escavador seguem como reserva,
  para quando voltarem.
- **Ficar sem fonte agora é erro, não "nenhuma novidade".** Se nenhum dos
  últimos 3 dias úteis puder ser lido, se os dias lidos vierem sem nenhum ato da
  Justiça Eleitoral (sinal de que a fonte mudou de formato) ou se o acesso ao
  INLabs for recusado, a execução termina em **vermelho** e o GitHub manda
  e-mail. O que tiver sido lido é gravado antes. A varredura mensal também falha
  quando não consegue ler nenhum dia.
- **Recuperação depois de queda:** o botão "Run workflow" ganhou o campo
  **dias** (padrão 10, até os 120 que o INLabs guarda). Foi assim que as duas
  semanas perdidas foram lidas de uma vez.
- **Aproveitamento por outro tribunal continua contando.** Quando outro órgão
  nomeia candidato da lista de um TRE (o TJDFT fez isso com a lista do TRE-DF
  em 14/10), a nomeação conta para o TRE da lista, como já acontecia pela busca
  do portal. O INLabs entrega o Diário inteiro, então o coletor separa, além dos
  atos da Justiça Eleitoral, os que citam o Concurso Público Unificado da
  Justiça Eleitoral.
- O link "ver no DOU" das nomeações novas abre a **página do Diário** no
  visualizador oficial da Imprensa Nacional (pesquisa.in.gov.br), que está no
  ar. Os links antigos apontam para o portal e voltam a funcionar quando ele
  voltar.

**O parser aprendeu quatro formatos**, todos achados na conferência dos dias
recuperados:

- **TRE-PB, Portaria 416 (30/11/2026, republicada em 02/12)** — nove nomeados
  em itens "I.NOME, …, para exercer o cargo de …", cada um com o próprio
  cargo. O II, **Kelson Sarmento Duarte**, é Analista de TI. O parser não lia
  lista em algarismos romanos sem a forma "o candidato", e o ato saía com zero
  nomeados. (Kelson já estava no painel como Técnico, pela Portaria 62 de
  fevereiro; agora aparece também a nomeação para Analista.)
- **TJDFT, Portaria GPR 651 (14/10/2026)** — quatro candidatos da lista do
  TRE-DF nomeados Técnico, Programação de Sistemas, numa lista "I - Nome; II -
  Nome; …" com o cargo escrito uma vez, antes dos nomes. **Estavam fora do
  painel desde 14/10**, antes da queda — as Portarias 652 e 653, do mesmo dia e
  em outro formato, tinham entrado. A lista só vale dentro de um artigo que diz
  "nomear" antes do item I, com a numeração em sequência, e o item que traz o
  próprio cargo nunca herda o do começo do artigo (há caso de teste para uma
  lista de lotação de servidores de TI, que não pode virar nomeação).
- **TRE-AC, Portaria 410 (30/11/2026)** — tabela "NOME | CARGO | ORIGEM DO
  CARGO" com Contabilidade e TI no mesmo ato. A coluna "Cargo criado pela
  Lei…" grudava na especialidade ("Tecnologia da Informação Cargo criado pela
  Le") e "Tecnologia da Informação" virava **um nomeado a mais**. Nome de
  especialidade não passa mais por nome de gente, e a especialidade para antes
  da coluna seguinte.
- **TRE-RO, Portarias 1.040 e 1.041 (26/11/2026)** — "Tecnologia da
  Informação**—** Classe A": o travessão ficava grudado na especialidade.

A especialidade também deixa de guardar o rótulo ("Especialidade Programação de
Sistemas") e os dois-pontos do fim ("Programação de Sistemas:"), que dividiam a
mesma especialidade em duas no CSV. Nove registros antigos (TRE-TO ×6, TRE-SE,
TRE-ES e TRE-MA) saíram corrigidos.

**Dados**
- **337 em vigor, 382 publicadas, 45 sem efeito** (antes: 323 / 367 / 44).
- **11 nomeações do período parado**:
  - TRE-RO, 26/11 — Caio Henrique de Oliveira Botelho (2º) e Rodrigo Avelino
    Araujo (3º), Analista TI (Portarias 1.040 e 1.041);
  - TRE-AC, 30/11 — Diego Oliveira de Lemos e Antonio Fabio Feitoza de Souza,
    Analista TI (Portaria 410);
  - TRE-PB, 30/11 — Kelson Sarmento Duarte (3º), Analista TI (Portaria 416);
  - TSE, 30/11 — Elvis Castro Tavares da Silva, Analista TI (Portaria 778);
  - TRE-MT, 01/12 — Leno Grazianny Fragoso de Moraes (2º) e Rafael Muzzi da
    Silva (6º), Analista TI (Portarias 486 e 487);
  - TRE-SC, 01/12 — Leonardo Vilain Martins, Técnico, Programação de Sistemas
    (Portaria 200);
  - TRE-TO, 03/12 — Rivaldo Soares do Nascimento e Pablo Correa Costa,
    Analista TI (Portaria 928).
- **4 nomeações que faltavam desde 14/10** — TJDFT, Portaria GPR 651: Gustavo
  Pedro Lima de Faria, Alyne do Nascimento Silva, Bruno Eric de Almeida Santana
  e Mateus de Souza Pequeno Furtado de Mendonça, Técnico, Programação de
  Sistemas, contados no TRE-DF como as Portarias 652 e 653.
- **5 anulações novas no arquivo (134 no total).** Uma atinge o painel:
  **Lucas Natan de Almeida Melo** (TRE-CE, nomeado pela Portaria 830 em 16/10)
  teve a nomeação tornada sem efeito em 27/11 por não tomar posse no prazo
  (Portaria 923). As outras quatro (TRE-RS ×2 e TRE-MG, Área Judiciária;
  TRE-GO, Técnico da Área Administrativa) são de cargos fora de TI e ficam só no
  arquivo.
- Seed sincronizado com a base: 50 registros (21/09 a 03/12) que só estavam na
  base entraram no seed (332 → 382), e as nove especialidades acima saíram
  limpas.
- Coletor rodado localmente duas vezes, com janela de 60 dias (para alcançar
  14/10) e de 10: a segunda responde "Nenhuma novidade".
- Testes: novo `test_inlabs.py` com 14 casos (leitura do XML, ato publicado em
  várias partes, edição extra, sessão expirada, credencial ausente ou recusada,
  cache, alarme de cobertura e a coleta inteira com o portal fora do ar);
  `test_parser.py` com os quatro formatos novos, a lista que não é nomeação e a
  checagem da especialidade.
- **A fonte nova foi conferida contra a antiga.** As 70 edições de 10/08 a 22/11,
  que o painel tinha lido pelo portal antes da queda, foram relidas pelo INLabs:
  mesmo número de atos da Justiça Eleitoral por dia, **100 de 100 nomeações** e
  **48 de 48 anulações** da base achadas de novo.
- **Parser antigo × novo, ato a ato, nos 1.206 atos do acervo do INLabs** (118
  arquivos, 10/08 a 04/12): só mudaram os sete atos citados acima (PB 416 nas
  duas publicações, TJDFT 651, AC 410, RO 1.040 e 1.041 e a especialidade do
  TRE-MA, Ato 86). Nenhuma leitura perdida.
- **Varredura final de 10/08 a 07/12 pelo INLabs**, com o parser e a base
  desta versão: 81 dias úteis, 1.217 atos da Justiça Eleitoral, 124 nomeados
  de TI e 53 anulações lidos — **zero nomeado fora da base e zero anulação
  fora do arquivo**. Sobra um único ato suspeito, a Portaria 220 do TRE-DF
  (14/08), já conhecido e conferido: não esconde nomeação de TI. Os dias sem
  edição foram os feriados de 07/09, 12/10, 30/10, 02/11 e 20/11.

## [1.19.0] — 2026-09-18

**Seis nomeações de TI que o painel não mostrava — e a republicação do DOU
que virou uma pessoa a mais**

Dois problemas diferentes, achados conferindo o painel com o Diário.

**1. O TRE-PB republicou a portaria e o painel ficou com duas pessoas.** A
Portaria 312 do TRE-PB saiu em **24/08/2026** com o nome "GUILHERME RAMALHO" e
foi **republicada em 16/09/2026** — "Republicada por incorreção no nome do
candidato" — como "GUILHERME RAMALHO **MAGALHÃES**". É a mesma pessoa e a mesma
nomeação, mas, como a chave de um registro é o nome, o robô leu a republicação
como convocação nova. Agora o coletor reconhece o ato que corrige outro ato
(**republicação** e **retificação**), casa o nome corrigido com a nomeação
original e mantém **uma linha só**:

- a nomeação fica com a **data e a portaria originais** (24/08, Portaria 312) —
  a convocação aconteceu naquele dia; a republicação só conserta o texto;
- ao lado da portaria aparece o link **republicação ↗** (ou **retificação ↗**),
  que leva ao texto corrigido; a busca do painel acha a pessoa também pela
  **grafia antiga**, e o CSV traz as duas;
- a correção vira memória permanente em **`data/correcoes.json`** — sem isso o
  seed traria a grafia antiga de volta na execução seguinte, como acontece com
  as anulações; o ato que desfizer a nomeação vale com qualquer das grafias;
- se a republicação **deixar de trazer** alguém que o ato original trazia,
  ninguém é apagado em silêncio: sai um **alerta** para conferência humana.

O arquivo já nasce com as duas correções antigas que tinham sido acertadas à
mão no seed — TRE-BA, Portaria 488 ("Barreto" → "Barretto", retificação de
26/08/2025) e TRE-SP, Portaria 209 ("Marcos Oliveira Coelho" → "Marcos **de**
Oliveira Coelho", republicação de 21/10/2025). Com a grafia publicada guardada,
a varredura para de acusá-las como "nomeado fora da base".

**2. Três portarias em formatos que o parser não lia.** Todas apontadas pelo
filtro de "ato suspeito" da auditoria (v1.18.0):

- **TRE-PE, Portaria 905 (17/09/2026)** — a tabela passou a escrever "os cargos
  **de:**" e "Especialidade**:** Tecnologia da Informação, Classe A, Padrão 1:",
  e a repetir "Provimento inicial do **1º cargo de Analista Judiciário** criado
  pela Lei…" em cada linha. O cabeçalho de TI deixou de ser reconhecido e a
  origem da vaga passou a valer como cabeçalho: **4 nomeados invisíveis** —
  Lucas Araujo Paz e Ubiracy dos Santos Rego Junior (Analista TI), Rodrigo
  Ramgund Leite e Leandro Correia da Silva (Técnico, Programação de Sistemas).
- **TRE-PA, Portaria 25.151 (16/09/2026)** — 435 caracteres de edital entre o
  nome e o cargo, numa janela de 280: **Thales Henrique Gomes Lobato**
  (Técnico, Programação de Sistemas) sumiu.
- **TRE-CE, Portaria 691 (19/08/2026)** — o mesmo defeito em outra família de
  formato: o CPF e a lista de cotas entre o nome e o cargo somam 330
  caracteres. **Raul Ramires Lima Oliveira** (Técnico, Programação de
  Sistemas, 3º) estava fora do painel havia um mês. Como a portaria já saiu da
  janela do robô, ele entrou pelo seed, conferido no ato.

As janelas foram para 520 caracteres e ganharam limites de verdade — não
cruzam outro "nomear", outro candidato nem a fronteira de artigo —, o que
também impede que o nomeado de uma área não-TI herde o cargo de TI do vizinho
(caso de teste próprio). A especialidade escrita em CAIXA ALTA passa a ser
guardada como a dos outros tribunais.

**Dados**
- **295 em vigor, 332 publicadas, 37 sem efeito** (antes: 290 / 327 / 37): +6
  nomeações que faltavam (TRE-PE ×4, TRE-PA, TRE-CE) e −1 pessoa duplicada
  (TRE-PB). 114 anulações no arquivo, sem mudança.
- `data/correcoes.json` estreia com 3 correções (TRE-PB, TRE-BA, TRE-SP).
- Seed sincronizado com a base (TRE-CE incluído à mão; os registros do TRE-PB
  e das demais portarias desde 04/09 vieram do coletor). Cinco registros do
  TRE-PE de 30/09/2025 (Portaria 652) ganharam a **classificação**, que o
  parser agora lê do próprio ato.
- Coletor rodado localmente duas vezes: a segunda responde "Nenhuma novidade".
- Testes: novo `test_correcoes.py` (12 casos); `test_parser.py` com 4 formatos
  novos (PE 905, PA 25.151, CE 691 e o de dois nomeados num artigo) e a
  checagem da especialidade; +1 caso no `test_aplicar_anulacoes.py`.
- Conferência das anulações com o parser novo: **114 registros em 76 atos,
  zero diferenças**.
- **Todas as edições da Seção 2 de 01/06/2025 a 18/09/2026 — 340 dias úteis,
  4.581 atos da Justiça Eleitoral — foram reabertas e lidas pelos dois
  parsers, ato a ato.** Nenhum nomeado ou anulação que o parser antigo lia
  deixou de ser lido; as únicas diferenças são as seis nomeações acima, cinco
  registros que já estavam na base por outro caminho e a grafia da
  especialidade. A varredura desse acervo com o painel atualizado termina com
  **zero nomeados de TI fora da base**. A detecção de correção, passada pelo
  histórico inteiro, reconheceu 60 atos de republicação/retificação e só
  alterou o caso do TRE-PB, sem nenhum alerta.

## [1.18.0] — 2026-09-04

**Rede de segurança: auditoria de um dia, conferência das anulações e
varredura mensal automática**

O dia 04/09 mostrou o limite do robô: ele só sabe o que o parser devolve, e
um formato novo faz a nomeação sumir em silêncio. Quatro nomeações desfeitas
ficaram meses no painel como válidas, e ninguém teria como saber olhando só
para os testes. O que achou tudo isso foram dois scripts improvisados e uma
varredura de cinco horas — agora eles são ferramentas do projeto:

- **`collector/auditar_dia.py DD-MM-AAAA`** — lista todos os atos da Justiça
  Eleitoral do dia com o que o parser leu de cada um, marca o que **não está
  na base**, a anulação **fora do arquivo** e o ato **suspeito** (fala em
  nomear para cargo efetivo, cita termo de TI e o parser não achou ninguém — o
  exato sintoma da 1.17.1). É a conferência diária contra o DOU, em segundos.
- **`collector/conferir_anulacoes.py [--atualizar]`** — reabre os atos de
  `data/anulacoes.json` com o parser atual e compara nome, portaria desfeita e
  motivo. Foi essa conferência que pegou a regressão da 1.17.1. Roda antes de
  qualquer mudança no parser; com `--atualizar`, grava o que melhorou.
- **`collector/varredura.py --dias N [--incorporar]`** — reabre as edições do
  período, dia a dia, retomável, e compara com o painel. Incorpora anulações
  sozinha; nomeado fora da base fica para revisão humana, porque pode ser
  retificação de grafia do DOU.
- **Workflow "Varredura mensal do DOU"** — dia 1 de cada mês, 45 dias para
  trás, no mesmo grupo do coletor para nunca escreverem juntos. Commita as
  anulações que faltavam e **falha o job** (aviso por e-mail do GitHub) se
  sobrar algo para olhar. Também pode ser disparado à mão, escolhendo o período.

Tudo compartilha uma biblioteca (`collector/auditoria.py`) e usa o mesmo
caminho de leitura do coletor — o `processar_portaria` aceita agora o texto já
baixado, para não abrir a portaria duas vezes.

**Dados**: nenhuma mudança (284 em vigor, 315 publicadas, 31 sem efeito, 98
anulações). Testes: novo `test_auditoria.py` com 5 casos; os três comandos
rodados de verdade contra o DOU de 04/09 sem nenhuma pendência.

## [1.17.6] — 2026-09-04

**Retificação do DOU não cria uma segunda pessoa — e o fechamento da varredura**

Quando o Diário corrige um ato, ele republica em dois blocos: "**Onde se lê:**
…" (o texto errado) e "**Leia-se:** …" (o certo). O parser lia os dois. Como a
chave de um registro é o nome, uma retificação de grafia — "EVERTON SIMOES
**BARRETO**" → "**BARRETTO**", TRE-BA, 26/08/2025 — virava uma segunda pessoa
no painel se caísse na janela do robô. Agora só o "Leia-se" vale, tanto para
nomeação quanto para anulação. Teste com o texto real.

**Varredura completa, encerrada.** Todas as edições da Seção 2 do DOU de
**01/06/2025 a 04/09/2026** foram reabertas com o parser novo: **330 dias
úteis, 4.440 atos da Justiça Eleitoral, 335 nomeados de TI, 95 atos de
anulação, nenhuma falha de download**. Resultado:

- **Nenhuma nomeação de TI faltando na base.** Os três alertas de "não está na
  base" eram grafias anteriores a retificações oficiais (o TRE-BA acima e a
  republicação da Portaria 209 do TRE-SP, de 21/10/2025, que passou "Marcos
  Oliveira Coelho" a "Marcos **de** Oliveira Coelho" — a base já seguia a
  versão corrigida).
- **Nove atos de anulação** que o parser antigo não lia, todos já incorporados
  nas versões 1.17.3 a 1.17.5. Quatro nomeações de TI que estavam no painel
  como válidas saíram (TRE-RJ ×2, TRE-AM ×2); as demais são de outras áreas.
- Nenhum nome de 7 ou mais palavras perdido além do caso do TRE-RN que abriu
  o dia.

**Dados**
- Base inalterada: 284 em vigor, 315 publicadas, 31 sem efeito; 98 anulações.
- Testes: +1 formato de portaria (retificação). Reparsagem dos 98 registros de
  anulação com o parser final: zero diferenças.

## [1.17.5] — 2026-09-04

**Duas nomeações do TRE-AM desfeitas em setembro de 2025 constavam como
válidas há quase um ano**

A varredura chegou a 12/09/2025 (256 dias úteis, 3.548 atos da Justiça
Eleitoral, 212 nomeados de TI, **nenhum fora da base**) e encontrou a
Portaria 917 do **TRE-AM**, de 25/09/2025: "TORNAR SEM EFEITO a nomeação de
**Leonardo Silva Almeida e de Francisco Adalberto Rocha Junior**, no cargo de
Técnico Judiciário … Programação de Sistemas … nomeados por meio da Portaria
nº 727/2025". Os dois estavam no painel como **convocados válidos desde
30/07/2025**. É exatamente o formato "Fulano e de Ciclano" que a 1.17.4
ensinou o parser a separar — na época da 1.16.0 o bloco de 9 palavras era
descartado inteiro, e ninguém saía. O ato não declara motivo.

Também entrou a Portaria 2.582 do **TRE-RS** (30/01/2026), que desfaz uma
nomeação de Técnico da Área Administrativa (fora de TI) "conforme disposto no
**§ 6º do art. 13** da Lei 8.112": a fórmula legal na ordem invertida agora
também conta como motivo "Não tomou posse no prazo".

**Dados**
- **284** nomeações em vigor (eram 286), **315** convocações publicadas,
  **31** tornadas sem efeito (eram 29). Arquivo de anulações: 95 → 98.
- Reparsagem dos 98 registros de anulação com o parser final: zero diferenças.
- Testes: +1 caso de motivo (ordem invertida, texto real do TRE-RS).

## [1.17.4] — 2026-09-04

**Anulação em lista e "Fulana e de Ciclano": o parser lia só o primeiro nome**

A varredura da 1.17.3 continuou para trás (até 18/03: 123 dias úteis, 1.912
atos da Justiça Eleitoral, 127 nomeados de TI, **nenhum fora da base**) e
trouxe dois formatos de ato de anulação que o parser não lia inteiros:

- **Lista num único "tornar sem efeito"** (TSE, Portaria 146 de 15/04/2026):
  "…a nomeação dos candidatos: **I -** Fulano, constante da Portaria nº 100…;
  **II -** Ciclano, …". Só o primeiro nome saía, e ainda com o "I -" colado.
  Agora cada item é lido por conta própria, com a portaria que **ele** cita.
- **Duas pessoas numa frase** (TRE-SP, Portaria 207 de 01/09/2025): "a
  nomeação de **Letícia … e de Jonathan …**". Antes o bloco de 10 palavras era
  descartado e ninguém entrava; com o limite novo da 1.17.1 entraria como uma
  pessoa que não existe. Agora "e de/da/do" separa os dois.

Nenhum dos quatro é de TI (Polícia Judicial e Área Administrativa), então o
painel não muda — mas o formato existe, e da próxima vez pode ser alguém de
TI. Reparsagem dos 91 registros de anulação conhecidos: zero diferenças.

**Dados**
- Arquivo de anulações: 91 → 95 (2 do TSE, 2 do TRE-SP). Base inalterada:
  286 em vigor, 315 publicadas, 29 sem efeito.
- Testes: +2 casos de anulação com texto real (TSE 146 e TRE-SP 207).

## [1.17.3] — 2026-09-04

**Duas nomeações do TRE-RJ estavam no painel como válidas, mas tinham sido
desfeitas em julho**

A correção do divisor de artigos (1.17.1) foi posta à prova numa **varredura
edição por edição do DOU**, de trás para frente a partir de 04/09, com o parser
novo. Até 02/07 (47 dias úteis, 823 atos da Justiça Eleitoral), ela encontrou
**quatro atos que tornam sem efeito uma nomeação** e que o parser antigo tinha
perdido — todos pelo mesmo motivo: "Tornar sem efeito, **com fundamento no
art. 13, § 6º**, da Lei 8.112…" ou "Tornar sem efeito **o art. 3º** da Portaria
135…". A referência ao artigo de lei partia o texto e separava o "tornar sem
efeito" do nome.

Dois deles atingem nomeações de TI que **estavam no painel como válidas há
quase dois meses**:

- **Anderson Alves Pereira** — TRE-RJ, Técnico Judiciário (Programação de
  Sistemas), nomeado pelo Ato 149 de 29/05/2026; nomeação tornada sem efeito
  pelo Ato 216 de 08/07/2026.
- **Gabriel Binda Lima** — TRE-RJ, Técnico Judiciário (TI), nomeado pelo Ato
  148 de 29/05/2026; nomeação tornada sem efeito pelo Ato 215 de 08/07/2026.
  Ele foi **nomeado de novo como Analista** pelo Ato 278 de 21/08/2026, e essa
  nomeação **continua valendo** — a regra da portaria exata (1.16.0) fez o que
  prometia.

Os outros dois (TRE-RJ, Ato 217; TRE-MS, Portaria 161) são de candidatos de
outras áreas e entram só no arquivo de anulações.

**Motivo por fórmula legal.** Esses atos não escrevem "não tomou posse": citam
o **art. 13, § 6º, da Lei 8.112/90**, que é exatamente a regra que torna sem
efeito a nomeação de quem não toma posse no prazo. O parser agora reconhece
a citação e registra o motivo, em vez de "motivo não declarado".

**Dados**
- **286** nomeações em vigor (eram 288), **315** convocações publicadas, **29**
  tornadas sem efeito (eram 27). Arquivo de anulações: 87 → 91.
- A varredura segue rodando para trás até junho de 2025; o que mais aparecer
  entra num próximo ajuste de dados.
- Testes: +1 caso de motivo (art. 13, § 6º, texto real do TRE-RJ).

## [1.17.2] — 2026-09-04

**Correção — número da portaria desfeita e motivo da anulação**

Ao conferir a 1.17.1 contra todo o histórico de anulações (87 registros, 59
atos reabertos), apareceram dois problemas — um criado pela própria 1.17.1 e
um antigo:

**1) Ato sem "Art. 1º" lia o número errado.** O TRE-ES publica atos sem
artigos: cabeçalho, preâmbulo e "Tornar sem efeito…" num bloco só. Com o
divisor de artigos corrigido na 1.17.1, o número da portaria desfeita passou a
ser lido do **cabeçalho do próprio ato** (Ato 289 "desfazia" o Ato 289) — antes
só dava certo por acidente, porque a referência à lei no preâmbulo partia o
texto no lugar conveniente. Esse número é o que decide **qual** nomeação sai
quando a mesma pessoa foi nomeada duas vezes, então não pode estar errado.
Agora o parser procura o número **depois** do "tornar sem efeito" e, só se não
houver, a citação mais próxima antes dele; e "candidato" deixou de contar como
"ato" (um "candidato FULANO, classificado em 3º lugar" rendia portaria "3").

**2) O robô não gravava o motivo.** A 1.17.0 prometeu o motivo da anulação na
aba Movimentações, mas só a varredura daquela versão o gravava — as anulações
que o robô pegava depois saíam sem o campo, e a aba mostrava "motivo não
declarado" mesmo quando o ato dizia "desistência" com todas as letras. Foi o
caso das três do TRE-RS de 04/09. Corrigido nos dois caminhos do coletor (DOU e
Escavador), com teste.

**Dados**
- `data/anulacoes.json` reprocessado a partir dos próprios atos com o parser
  corrigido: 9 registros atualizados (2 do TRE-MT ganharam o número da portaria
  desfeita; 6 ganharam o motivo "Desistência"; 1 ganhou o campo vazio). Nenhum
  registro entrou ou saiu, e nenhuma nomeação de TI mudou de situação.
- Testes: 3 casos novos de número da portaria desfeita e 1 caso novo do
  coletor (motivo e portaria da anulação).

## [1.17.1] — 2026-09-04

**Correção — a nomeação do TRE-RN de 04/09 não apareceu**

A PORTARIA PRES 277 do **TRE-RN** (DOU de 04/09/2026) nomeou **Indi Li da Silva
Alves Moreira Tenorio** para Técnico Judiciário (Programação de Sistemas), e ela
não entrou no painel — a convocação do TRE-AP do mesmo dia entrou normalmente.

**O que aconteceu.** O parser lia a portaria certinho: achava o nome, o cargo e
a especialidade. Quem descartava era o **filtro de "nome válido"** — ele existe
para jogar fora trechos de texto capturados por engano, e só aceitava nomes de
**até 6 palavras**. Esse tem **7** (sobrenome composto mais o "da"). A nomeação
sumia em silêncio, sem erro nenhum. Doze nomes já na base têm exatamente 6
palavras; o limite estava no fio da navalha.

Agora o limite é **10 palavras** — os padrões de leitura já limitam o nome a
~70 caracteres e a lista de palavras proibidas continua barrando o que não é
nome de gente, então a folga não abre a porta para frase inteira. O mesmo teto
de 6 estava escondido em mais dois lugares, corrigidos juntos:

- No formato do **TRE-SP** ("Fulano, Nª colocação") um nome de 7 palavras não
  sumia: entrava **sem a primeira palavra**.
- Nos atos que **tornam sem efeito** uma nomeação, um nome de 7 palavras não era
  reconhecido — e a pessoa continuaria no painel como convocada.

**De quebra, mais um erro achado no caminho.** Uma referência a artigo de lei
dentro de um artigo da portaria ("…nos termos do **art. 13** da Lei 8.112…") era
tratada como se fosse o começo de um novo artigo, e o texto era partido no meio.
Para nomeação não fazia diferença (os pedaços são juntados de novo), mas para os
atos que **tornam sem efeito** fazia: o "tornar sem efeito" ficava num pedaço e o
nome no outro, e a anulação se perdia. Também fechava uma porta para falso
positivo: um servidor nomeado para **cargo em comissão** podia entrar como
convocado se a referência à lei viesse antes do "CJ-2". Agora só conta como
artigo da portaria o "Art. Nº" que vem depois do "resolve:" ou do ponto final
do artigo anterior — conferido nas 66 ocorrências dos 18 atos da Justiça
Eleitoral publicados em 04/09.

**Dados**
- +Indi Li da Silva Alves Moreira Tenorio — **TRE-RN**, Técnico Judiciário
  (Programação de Sistemas), PORTARIA PRES 277, 04/09/2026. **288** nomeações em
  vigor, **315** convocações publicadas (27 tornadas sem efeito).
- Seed sincronizado com a base (+10 registros desde 21/08).
- Auditoria de tudo que a busca do DOU alcança (17/08 a 04/09: 101 portarias
  da Justiça Eleitoral, 19 nomeados de TI): nenhuma outra nomeação havia sido
  perdida por esse motivo nesse período.
- Testes: 31 formatos de portaria (3 novos), 9 casos de anulação (2 novos) e
  4 de motivo, 6 de aplicação de anulação, 3 do coletor, 12 de órgão.

## [1.17.0] — 2026-08-31

**Os dois números, e o que aconteceu com quem saiu**

A 1.16.0 tirou do painel as nomeações que os tribunais tornaram sem efeito — o
que estava certo, mas criou um efeito colateral: quem comparasse o painel com
outra fonte veria **menos convocações do que realmente houve**, e quem procurasse
o nome de alguém que teve a nomeação desfeita não encontraria nada, sem nenhuma
explicação. Sumir é pior do que aparecer errado.

**Agora o painel mostra os dois números:**

- **Nomeações em vigor** (as que valem hoje) — é o que alimenta o mapa, os
  gráficos e as contagens por estado e cargo.
- **Convocações já publicadas** (tudo que saiu no DOU) — é o número que diz até
  onde a fila do concurso andou, e o que costuma bater com outras fontes.

A diferença entre os dois são exatamente as nomeações tornadas sem efeito, e
agora ela fica visível em vez de virar dúvida.

**Nova aba "Movimentações"**, com todas elas: quem saiu, de qual tribunal, em que
cargo, quando foi nomeado, quando a nomeação foi desfeita, **por quê** e o link
das duas portarias. O motivo sai do próprio texto do ato — hoje 11 desistências,
1 perícia médica e 14 sem motivo declarado.

**Na Lista Completa**, uma caixa "incluir nomeações tornadas sem efeito" traz
essas pessoas de volta à lista, com o nome riscado e a etiqueta *sem efeito*.
E se você buscar um nome que só existe entre as desfeitas, o painel avisa em vez
de devolver tela vazia. O CSV exportado ganhou as colunas de situação, data,
motivo e ato que desfez — um CSV onde a nomeação desfeita se confunde com a
válida vira dado errado assim que sai daqui.

**O que o painel NÃO faz — de propósito:** dizer quem entrou no lugar de quem.
O Diário Oficial não publica esse vínculo. Dos 55 atos de anulação encontrados,
só 8 também nomeiam alguém no mesmo documento — e nem nesses a conta fecha um a
um (numa portaria do TRE-MG saíram 5 e entraram 7; numa do TRE-DF saíram 8 e
entrou 1). Dava para adivinhar pela classificação, mas seria palpite nosso
apresentado como informação oficial, e num painel que as pessoas usam para
decidir a vida isso é pior do que não ter o dado.

---

## [1.16.0] — 2026-08-31

**Nomeação tornada sem efeito agora sai do painel**

Até aqui o coletor só sabia **somar**. Quando um tribunal desfazia uma nomeação
— o candidato não tomou posse no prazo, desistiu, ou a portaria saiu com erro —
ele publicava um ato novo ("**Tornar sem efeito** a Portaria nº 504 … referente à
nomeação do candidato FULANO"), e o painel simplesmente **ignorava**. A pessoa
continuava aparecendo como convocada, para sempre.

O problema apareceu em 31/08/2026, quando o **TRE-SE** tornou sem efeito a
nomeação de um Técnico Judiciário de Programação de Sistemas publicada em
28/07/2026. Ao investigar, varremos **todas as edições da Seção 2 do DOU desde
junho de 2025** (326 dias, 4.352 atos da Justiça Eleitoral) e encontramos **83
nomeações tornadas sem efeito** — **26 delas estavam no painel indevidamente**,
algumas havia mais de um ano.

**O que mudou:**

- O coletor agora lê os atos de anulação ("tornar sem efeito", "tornar
  insubsistente", "revogar/anular a nomeação de…") e os separa por **artigo** —
  o TRE-MG publica portarias que anulam umas nomeações e fazem outras nos
  artigos alternados da mesma peça, e os dois grupos não podem se misturar.
- As anulações ficam num arquivo próprio e permanente, **`data/anulacoes.json`**.
  Apagar o registro do `nomeacoes.json` não bastaria: o seed e o histórico o
  trariam de volta na execução seguinte, porque a portaria que anulou já teria
  saído da janela dos últimos dias que o robô varre.
- **Exoneração não é anulação.** Quem foi exonerado tomou posse e depois saiu —
  a convocação aconteceu de verdade e continua no painel como histórico.

**Cuidado para não apagar quem não devia:** uma nomeação só sai se for do
**mesmo tribunal**, com data **anterior** ao ato, e — quando o ato cita a
portaria desfeita — apenas a daquela portaria. Isso não é teoria: o TRE-MG
anulou a nomeação de **Técnico** de um candidato que também tinha sido nomeado
**Analista** dias antes; sem a regra da portaria, o painel teria perdido a
nomeação válida dele. O mesmo vale para quem é nomeado de novo depois da
anulação: a nomeação nova permanece.

**Três outros erros apareceram na mesma varredura e foram corrigidos:**

- **Função comissionada não é convocação.** Quando um servidor que já é do
  quadro assume uma Função Comissionada (FC-03) ou Cargo em Comissão (CJ-2), o
  DOU escreve igualzinho a uma nomeação de concurso — "Nomear FULANO, Analista
  Judiciário, Apoio Especializado - Análise de Sistemas…". O TRE-MG publica
  esses atos toda semana, e o painel os teria tratado como gente nova sendo
  chamada.
- **Cabeçalho de lista do TRE-SP.** O TRE-SP abre cada bloco da lista com
  "Analista Judiciário - Área Administrativa, Classe A, Padrão 1:". O painel não
  reconhecia esse formato de cabeçalho, e os nomes da seção **Administrativa**
  herdavam a especialidade de TI citada antes, no artigo anterior.
- **"I -" não faz parte do nome.** Numa lista numerada ("I - DIEGO AQUINO DE
  SOUSA"), o marcador do item entrava colado no nome.

Também acertamos a grafia de **dois nomes** que estavam diferentes do texto
oficial do DOU. Não é só estética: um deles ("Brandãoo", com dois "o") impedia o
painel de reconhecer que aquela nomeação tinha sido tornada sem efeito pelo
TRE-SP em janeiro.

Total do painel: de 311 para **285** nomeações de TI.

---

## [1.15.1] — 2026-08-21

**Correção — as nomeações do TRE-MS de 20/08 não apareciam**

A PORTARIA 196 do **TRE-MS** (publicada em 20/08/2026) nomeou **duas Técnicas
Judiciárias de TI** e nenhuma das duas entrou no painel. Foram **duas falhas em
sequência**, e as duas foram corrigidas:

**1) O DOU escreve o nome do TRE-MS de um jeito e o painel esperava outro.**
Na hierarquia do Diário o tribunal aparece como "Tribunal Regional Eleitoral
**do** Mato Grosso do Sul"; o nome oficial (o que o painel usava) é "…**de** Mato
Grosso do Sul". Por causa de uma única preposição, o coletor não reconhecia o
órgão. Agora a comparação ignora as preposições (de/do/da/dos/das) e passa a
valer para os 28 órgãos — há teste que troca a preposição de cada um dos 27 TREs
e confere se todos continuam se identificando.

De quebra, a comparação agora vale por **palavra inteira**, o que fecha um erro
irmão do que foi corrigido na 1.15.0: "…Eleitoral do **Pará**" casava dentro de
"…Eleitoral do **Paraíba**" (PB viraria PA).

**2) Uma portaria que falhava numa etapa nunca era tentada de novo.** O coletor
procura as portarias por dois caminhos (a busca do DOU e a edição do dia). O
resumo que a **busca** devolve é recortado em volta do termo procurado e quase
nunca traz o nome do tribunal — mesmo assim a portaria já era marcada como "já
vista", e a etapa seguinte, que teria dado certo, a pulava. Agora: (a) quando o
resumo não identifica o órgão, o coletor **abre a portaria inteira** e tenta de
novo (o nome do tribunal está sempre no preâmbulo); e (b) só é marcado como
"visto" o ato **realmente avaliado** — se o download falhar, ele continua na fila
para as etapas e execuções seguintes.

**Dados**
- +Larissa Ribeiro Lopes e +Raissa Rinaldi Yoshioka — **TRE-MS**, Técnico
  Judiciário (Programação de Sistemas), PORTARIA 196, 20/08/2026. Total **305**
  (121 Analistas + 184 Técnicos), em 28 órgãos.
- Auditoria de todo o histórico da busca do DOU: nenhuma outra nomeação havia
  sido perdida por esse motivo.
- Testes: 24 formatos de portaria, 12 casos de identificação de órgão + a
  varredura de preposições, e 2 casos novos do coletor (`test_coletor.py`).

## [1.15.0] — 2026-08-12

**Duas correções a partir da PORTARIA 266 do TRE-PR (12/08)**

**1) Nomeação registrada no estado errado (PR virava PA).** A identificação do
órgão procurava o nome do tribunal dentro do texto e ficava com o primeiro que
encontrasse — e "…Eleitoral do Pará" **está contido em** "…Eleitoral do Paraná".
Resultado: nomeação do **Paraná** foi gravada como **Pará**. O mesmo valia para
"…de Mato Grosso" dentro de "…de Mato Grosso do Sul" (MS viraria MT). Agora vale
sempre o **nome mais longo** (o mais específico), e há um teste que confere os
**28 órgãos**, um a um. Conferimos também o histórico: nenhum registro antigo
tinha sido afetado.

**2) Só 1 de 2 nomeados era capturado.** A portaria traz um único "NOMEAR" no
caput e os nomeados em **alíneas** ("a) o candidato…; b) a candidata…"). O parser
só alcançava o primeiro item. Agora cada alínea é lida separadamente, com o cargo
e a especialidade do próprio item.

**Dados**
- Corrigido: José Henrique Dometerco (estava em PA) e adicionada Amanda Monteiro
  Galvão — ambos **TRE-PR**, Analista de TI, PORTARIA 266.
- Testes: 24 formatos de portaria + 10 casos de identificação de órgão.

## [1.14.1] — 2026-08-07

**Correção (parser) — erro de digitação no próprio DOU**

A nomeação de Analista de TI do TRE-SE (PORTARIA 535, 06/08) não entrou porque o
texto publicado no Diário traz **"o(a) candida*d*o(a)"** — com **D** no lugar do
**T**. Como o parser procurava exatamente "candidato/candidata", a portaria não
casava com nenhum padrão e o nomeado sumia.

Agora o parser aceita as duas grafias, então esse tipo de erro de digitação na
fonte não faz mais a nomeação desaparecer. (A expressão "NOMEAR, **na condição de
sub judice**, …", também presente nessa portaria, já era tratada corretamente.)

**Dados**
- +Jeirlan Correia Palmeira (TRE-SE, PORTARIA 535, 06/08) — total **266**
  (101 Analistas + 165 Técnicos). Testes de regressão: 23 casos.

## [1.14.0] — 2026-07-28

**Correção importante (coletor) — portarias com preâmbulo longo eram descartadas**

Uma nomeação de Analista de TI do TRE-SE (PORTARIA 512, 28/07) não apareceu. A
causa não era o parser (ele lia a portaria corretamente), e sim o **filtro que
decidia quais portarias valia a pena abrir**:

- O índice diário do DOU entrega só um **trecho de ~403 caracteres** de cada ato.
- O coletor exigia a palavra "nomear" nesse trecho para então baixar a portaria.
- Portarias com **preâmbulo longo** (vários "CONSIDERANDO…") têm o "Art. 1º
  NOMEAR" **fora** desse trecho — então eram descartadas **sem nem serem lidas**.

Agora o coletor **abre todos os atos da Justiça Eleitoral** do dia e deixa o
parser decidir (ele só devolve nomeações de TI). Isso vale para todos os órgãos —
qualquer portaria com preâmbulo longo estava sujeita ao mesmo problema.

**Também corrigido no parser**
- **Especialidade limpa**: em "Área de Apoio Especializado, Especialidade X" vinha
  *"Especialidade X"* (com a palavra colada e cortada); agora vem só *"X"*.
- **Área longa**: textos como "Área de Apoio Especializado em Tecnologia da
  Informação e Comunicação, Especialidade Y" não eram alcançados; agora são.

**Dados**
- +Victor Costa de Alemão Cisneiros (TRE-SE, PORTARIA 512, 28/07) — total **258**
  (97 Analistas + 161 Técnicos). Testes de regressão: 22 casos.

## [1.13.1] — 2026-07-27

**Correção (parser) — portaria do TRE-PA escapava**
As duas nomeações de TI de 24/07 (TRE-PA, PORTARIA 25.019) não entraram porque a
portaria usa **dois padrões novos** ao mesmo tempo:

- **"ESPECIALIDADE EM Programação de Sistemas"** — com a preposição "em", que os
  padrões antigos não aceitavam (esperavam "Especialidade X" ou "Especialidade: X").
- **Lista em algarismos romanos** — "I - FULANO, em vaga…; II - CICLANO, …".

Agora o parser entende os dois. Como a portaria tem **três artigos com cargos
diferentes** (Área Judiciária, Contabilidade e Programação de Sistemas), a regra de
fronteira por cargo continua valendo: só entram os nomes que estão sob o artigo de
TI — os demais são ignorados. Coberto por um novo teste de regressão (19 casos).

**Dados**
- +Marcelo Nascimento Moutinho e +Healley Ardasse Monteiro (TRE-PA, 24/07) e
  sincronização seed=base — total **256** (96 Analistas + 160 Técnicos).

## [1.13.0] — 2026-07-01

**Coletor — fonte de reserva (Escavador) quando o DOU cai**
- O in.gov.br oscilou (a busca dele deu erro e o índice do dia atrasou), e uma
  nomeação (TRE-SP, 01/07) não foi capturada no mesmo dia. Para esses casos, o
  coletor ganhou uma **3ª fase**: quando o in.gov.br não cobre uma data, ele
  consulta o **Escavador** (que espelha o texto oficial do DOU e costuma ter o dia
  antes do próprio in.gov.br). Só dispara para as datas não cobertas, varre a
  Seção 2 **de trás para frente com janela ampla** (a Justiça Eleitoral fica na
  parte final, mas a posição varia com o tamanho da edição — em edições grandes,
  de ~170 páginas, ela pode estar bem antes do fim), com parada antecipada e
  pausas, para ser gentil. O texto passa pelo mesmo parser de sempre.
- **`rebuild_data.py`** agora regenera a base pela **união seed + base** (sem
  duplicar; seed vence), com recuperação pelo seed se o arquivo corromper — assim
  nunca mais perde um registro que o coletor já tinha pego.

**Dados**
- +Felipe Luiz da Silva Brandão (TRE-SP, PORTARIA 221, 01/07) e sincronização
  seed=base — total **239** (90 Analistas + 149 Técnicos).

## [1.12.0] — 2026-06-15

**Polimento visual (sem mudar a estrutura)**
- Tipografia mais nítida: suavização de fonte, *kerning* mais justo nos títulos e
  **números tabulares** nos KPIs, tabela e contadores (os dígitos ficam alinhados).
- Cores com um pouco mais de profundidade: um leve degradê de fundo (nos temas
  claro e escuro), cartões "glass" levemente mais vivos e sombra suave ao passar o
  mouse nos KPIs.
- Acessibilidade/celular: contornos de foco visíveis ao navegar pelo teclado,
  botões do topo com área de toque maior e abas com espaçamento melhor no celular.

**Automação (agendamento)**
- O robô passou a rodar **a cada 30 minutos, das 00:00 às 10:00 de Brasília**
  (inclusive), concentrando as tentativas na janela em que o DOU sai e você acorda
  — compensando os atrasos/skips do agendador do GitHub. Coletor mais enxuto
  (janela menor + busca só nas páginas recentes) para cada execução ser rápida.

## [1.11.0] — 2026-06-09

**Coletor — mapeamento de TODOS os formatos de portaria já vistos**

Cada tribunal publica a nomeação num formato de texto diferente. Antes, o coletor
só entendia alguns; agora ele cobre **todos os formatos dos órgãos que já temos**,
validado portaria por portaria contra os nomes reais (TSE, DF, MG, BA, RJ, PI, RO,
MT, AC, AP, ES, GO, MA, MS, PB, PR, RN, SC, SE, PE, AM, CE, SP…). Famílias de
formato reconhecidas:

- **Inline** "Nomear o candidato/a Sr.(a) Fulano… cargo de Técnico/Analista…
  Especialidade X" — inclusive variações com texto entre "Nomear" e o nome,
  "o(a) candidato(a)" com parênteses de gênero, e cargo escrito como
  "Apoio Especializado - X" (sem a palavra "Especialidade").
- **Nome direto** "Nomear FULANO DE TAL, … Especialidade X" (TRE-SC).
- **Caixa alta** "FULANO Cargo: Técnico Judiciário, Apoio Especializado,
  Programação de Sistemas" — inclusive a portaria multi-área do TRE-AM.
- **Lista/tabela** com "1. FULANO - 1º lugar" / "1º FULANO 1º Lugar" /
  "FULANO Nº lugar" (TRE-GO, TRE-MA, TRE-PE).
- **Lista sem classificação** "FULANO Cargo criado pela Lei…" (TSE).
- Formato "Fulano, Nª colocação" (TRE-SP).

Inclui um **filtro de nome válido** que descarta quem aparece no texto mas **não é
nomeado** — por exemplo o servidor anterior cujo cargo ficou vago, ou alguém que
desistiu/foi exonerado. Quando uma portaria tem **várias seções de cargo**
(ex.: TRE-SP, com uma seção de "Programação de Sistemas" e outra de "Área
Administrativa"), cada cabeçalho de cargo vira uma **fronteira**: os nomes só
entram se a seção em que estão for de TI — assim os de Área Administrativa não
são contados por engano. Pelo mesmo motivo, numa portaria com **vários artigos**
("Art. 9 Nomear o candidato X… Art. 10 Nomear o candidato Y…"), a busca pela
especialidade **não cruza** para o próximo "Nomear" — cada nomeado fica com a
especialidade do **seu** artigo (corrige um caso do TRE-DF em que um candidato de
Engenharia Mecânica entrava como TI). Tudo coberto por testes automáticos
(17 casos) que rodam contra trechos reais de cada formato.

**Coletor — nova fonte de descoberta (resolve o "não atualiza")**

O coletor agora descobre as portarias por **dois caminhos** e junta tudo (sem
duplicar):

1. **Busca** (`/consulta/-/buscar`): mostra as publicações **do próprio dia**,
   então pega nomeações no mesmo dia. (Em alguns ambientes ela pode responder 502;
   nesse caso o passo 2 cobre.)
2. **Edição diária** (`leiturajornal`): um acesso por dia, bem estável, serve de
   rede de segurança. O índice do dia às vezes demora a sair, por isso a busca
   vem antes.

Antes o coletor usava só a busca (que falhava com 502) ou só a edição diária (que
atrasava no mesmo dia); com os dois juntos, a chance de pegar **no mesmo dia**
aumenta bastante.

**Automação — acordar com os dados já atualizados**

Antes os horários cedo (02h/03h) rodavam **antes** do DOU sair e o próximo era só
10h — sobrava um vão justo na hora de acordar. Agora o robô roda **a cada 30 min,
das 00:00 às 10:00 de Brasília** (inclusive). Assim, quando o DOU sai de manhã, em
pouco tempo um run já pega; e, como o GitHub costuma atrasar/pular agendados, a
alta frequência compensa, deixando o painel atualizado antes de você acordar. A
janela de varredura foi reduzida e a busca limitada às páginas recentes para cada
execução ficar rápida e não empilhar.

**Dados**
- Base evoluiu conforme as publicações do DOU: Hibernon (TRE-SP, 08/06),
  Francisco/CE e Yves/SC (09/06), Marcos/DF (12/06) e as 3 de TI do TRE-MG de
  15/06 (Jheffrey, Luciana e Alexandra) — totalizando **237** nomeações
  (89 Analistas + 148 Técnicos) até 15/06/2026.

## [1.10.2] — 2026-06-08

**Correção (coletor) — cobertura de mais formatos**
- Alguns TREs (ex.: TRE-SP) publicam num formato diferente e nem citam o nome do
  concurso, então escapavam. Agora a busca inclui a **especialidade de TI**
  ("Programação de Sistemas", "Análise de Sistemas de Informação"…), que pega
  qualquer órgão, e o parser entende também o formato "Cargo de X… Especialidade Y…
  Fulano, Nª colocação" (validado na portaria do TRE-SP que listava o "Hibernon").

## [1.10.1] — 2026-06-08

**Correção (coletor)**
- O coletor não estava atualizando: as buscas no DOU usavam várias frases entre
  aspas e retornavam 0 resultados. Trocadas pela frase única do concurso
  ("Concurso Público Nacional Unificado da Justiça Eleitoral"), que traz só as
  nomeações da Justiça Eleitoral, ordenadas por data.
- Filtro de órgão antes de baixar o texto, janela dos últimos 60 dias, e
  proteção contra o limite de requisições do in.gov.br (pausas + novas tentativas).

## [1.10.0] — 2026-06-03

**Novidade**
- **Notificações no navegador**: botão 🔔 no cabeçalho. Quem autorizar e deixar a
  aba aberta (mesmo em segundo plano) recebe um aviso do sistema sempre que o
  painel detecta novas nomeações — sem precisar ficar olhando o site.

## [1.9.3] — 2026-06-03

- Logo: o selo "TI" foi substituído pelo **emblema oficial do TSE** (SVG, com o
  texto "Tribunal Superior Eleitoral" removido) no cabeçalho, no card de
  compartilhamento e na og:image. O **favicon da aba foi mantido** como estava.
- Título atualizado para **"Nomeações · Concurso TSE Unificado TI"**.
- Siglas dos estados alinhadas corretamente na imagem de compartilhamento.
- Adicionado arquivo **LICENSE** (direitos autorais / uso restrito).

## [1.9.2] — 2026-06-03

- **Correção da imagem de compartilhamento**: em vez de "fotografar" a seção da
  página (que saía desalinhada por causa do recorte de texto), o botão agora gera
  um card próprio, com layout limpo e alinhado, pronto para compartilhar.

## [1.9.1] — 2026-06-03

- Crédito **"Desenvolvido por Alexander Reis"** no rodapé, com o ícone do LinkedIn
  linkando para o perfil.

## [1.9.0] — 2026-06-03

**Novidades**
- **Tema claro/escuro**: botão no cabeçalho (🌙/☀️); a preferência fica salva no
  navegador e os gráficos se ajustam ao tema.
- **Compartilhamento**: imagem de prévia (og:image) ao compartilhar o link em
  redes/WhatsApp, e botão **"📷 Compartilhar"** que gera uma imagem das
  "Convocações do dia" para enviar (ou baixar).

## [1.8.0] — 2026-06-03

**Layout profissional em abas** (inspirado no painel da Embrapa)
- Abas: **Visão Geral · Por Estado · Por Cargo · Lista Completa**.
- **Por Estado**: grid de cards por órgão, cada um com total e a barra de divisão
  Analista (índigo) / Técnico (violeta); clicar abre a lista daquele órgão.
- **Por Cargo**: comparativo lado a lado Analista x Técnico (total, %, nº de órgãos,
  última data e os órgãos que mais convocaram em cada cargo).
- Mapa e cards levam direto para a Lista já filtrada pelo órgão.

## [1.7.0] — 2026-06-03

**Novidades**
- **Mapa do Brasil (heatmap)**: cada estado colorido pelo volume de nomeações de TI;
  clicar num estado filtra a lista.
- **Tabela com ordenação e paginação**: clique nas colunas (Nome, Órgão, Cargo, Data)
  para ordenar; navegação por páginas (25 por página) nas 230+ nomeações.

## [1.6.0] — 2026-06-03

**Mais visual e profissional**
- Distinção clara por **cargo** em todo o painel: Analista (índigo) x Técnico (violeta)
  — pílulas coloridas na lista, nos cards do dia e no gráfico de rosca.
- Gráfico "por órgão" virou **barra empilhada Analista × Técnico**, dá pra ver de
  relance o peso de cada cargo em cada tribunal.
- **Órgãos coloridos por região** (Norte, Nordeste, Centro-Oeste, Sudeste, Sul + TSE),
  com legenda — facilita identificar e comparar os tribunais.

## [1.5.0] — 2026-06-03

**Automação de verdade (coletor do DOU)**
- O coletor foi religado à fonte real: a busca do DOU entrega os resultados no
  próprio HTML do servidor (validado), então o robô do GitHub Actions consegue
  ler sem precisar de navegador.
- Novo leitor tolerante ao `id` do bloco de resultados (que o DOU renomeou).
- Extração estruturada por candidato — captura **nome, classificação, cargo e
  especialidade**, filtrando só TI mesmo em portarias com várias áreas.
  Validado contra a PORTARIA 148/DF: dos 17 nomeados, extraiu exatamente os 12 de TI.
- A **classificação** ("Nº lugar") agora aparece ao lado do nome na lista.

**Tela**
- **Auto-atualização**: a página verifica novos dados a cada 5 min e se atualiza
  sozinha (sem F5), com um aviso discreto quando há novidade.

## [1.4.0] — 2026-06-03

**Dados (lidos via navegador, direto da fonte renderizada)**
- Base atualizada para **230 nomeações em 25 órgãos** (antes 201/22).
- Novos órgãos: **RN** (1), **SC** (1) e **DF** (12 analistas — PORTARIA 148).
- Correções/atualizações: **PI** 15→23, **MA** 11→15, **RJ** 2→4, **MT** 2→3.
- Faltam convocar (3): Alagoas, Rio Grande do Sul e Tocantins.

## [1.3.0] — 2026-06-03

**Novidades**
- Gráfico de **ritmo mensal** (nomeações por mês) + indicador de "ritmo recente".
- **Busca sem acento**: encontrar "Joao" acha "João".
- **Link direto por estado**: abrir `.../tse-dashboard/#SP` já mostra filtrado por SP
  (o filtro de estado também atualiza o endereço, facilitando compartilhar).

## [1.2.0] — 2026-06-03

**Correções**
- **Adrian Newey Santos** e **Rafael Souza Santos** (PORTARIA 201 e 202) estavam
  listados em Espírito Santo, mas foram nomeados em **Sergipe** — corrigido.

**Novidades**
- Painel **“Cobertura nacional”**: mostra quantos dos **28 órgãos** (27 TREs + TSE)
  já convocaram em TI e lista os que ainda não convocaram.
- Botão **“Baixar CSV”**, que exporta a lista (respeitando os filtros aplicados).

## [1.1.0] — 2026-06-03

**Novidades**
- Adicionada a seção **“Convocações do dia”**, que destaca as nomeações de hoje
  (ou, se não houver nenhuma hoje, a última divulgação publicada).
- **Favicon** próprio do site.
- Versão do painel exibida no rodapé.

**Automação**
- O robô passou a rodar **5 vezes ao dia** (02h, 03h, 10h, 13h e 18h de Brasília).
- O coletor agora **só atualiza o site quando há novidade**: se nada mudou desde a
  última execução, nada é gravado nem publicado.

**Dados**
- Base ampliada para **todos os estados que já convocaram** (TSE + 21 TREs),
  com as nomeações reais de TI.

## [1.0.0] — 2026-06-02

- Versão inicial: dashboard interativo (KPIs, gráficos, filtros e busca por nome),
  coletor automático do Diário Oficial da União e publicação via GitHub Pages +
  GitHub Actions. Base inicial com as nomeações do TSE.
