# Busca de recursos em redes P2P

Simulador de busca de recursos em redes P2P não estruturadas. O projeto compara
os quatro algoritmos disponíveis na interface e no terminal:

- `flooding`: propaga a busca pelos vizinhos até encontrar o recurso ou esgotar o TTL;
- `informed_flooding`: usa a mesma propagação, mas consulta e atualiza caches locais.
- `random_walk`: escolhe um vizinho aleatoriamente por consulta;
- `informed_random_walk`: passeio aleatório com consulta ao cache.

## Interface visual para apresentar ao professor

Na raiz do projeto, execute:

```bash
make visual
```

Abra **http://127.0.0.1:8000** no navegador. A interface usa HTML, CSS e JavaScript,
servidos pelo próprio Python. Não precisa instalar Node, React ou bibliotecas
adicionais, e funciona sem internet depois que o projeto estiver na máquina.

O comando mantém a recarga automática do Python e dos cenários. Quando esses
arquivos mudam, o servidor reinicia e limpa os caches em memória; atualize a
página para carregar o novo estado. HTML, CSS e JavaScript são lidos diretamente
do disco. Uma checagem de versão impede usar uma página nova com um servidor
antigo, que ainda tenha os algoritmos anteriores carregados.

Se havia um servidor aberto antes dessa atualização, encerre-o uma vez com
Ctrl+C e execute `make visual` novamente. Recarregar apenas o navegador não
atualiza o código Python de um processo antigo.

Na página você pode:

- alternar entre as topologias em anel, malha e hub;
- escolher o nó de origem pelo seletor ou clicando no desenho;
- escolher recurso, TTL, algoritmo e semente do passeio aleatório;
- ativar ou desativar o backtracking;
- acompanhar consultas em azul, respostas em verde e retornos em âmbar;
- pausar, avançar passo a passo ou concluir a animação;
- consultar os recursos e o cache de cada nó;
- repetir a busca, limpar o cache e comparar as últimas dez execuções.

### Roteiro rápido da demonstração

1. Escolha **Anel com atalhos**, origem **n1**, recurso **r5**, TTL **4** e **Flooding**.
2. Execute a busca e observe as mensagens e o retorno da localização à origem.
3. Selecione **Flooding informado** e clique em **Limpar cache** para começar
   com os caches contendo somente os recursos locais.
4. Execute a busca e depois clique em **Repetir busca**. A origem já conhece a
   localização, então a segunda execução pode terminar com zero mensagens.
5. Limpe o cache e reduza o TTL para **2**, mantendo a origem **n1**, o recurso
   **r5** e o backtracking ativo. Os ramos retornam a informação de falha.
6. Selecione **Random walk**, semente **42**, e compare o caminho e os contadores.
   Desmarque **Ativar backtracking** para observar o passeio aleatório clássico,
   que pode revisitar nós. Troque a topologia e repita a comparação.

A interface chama os mesmos algoritmos Python usados pelo terminal. A animação
agrupa os envios do flooding por camada, mantendo os nós fixos. Marcadores se
movem continuamente, e a pausa preserva a posição das mensagens. O registro
detalhado fica recolhido para priorizar o desenho. Os contadores incluem os
envios duplicados, as respostas e os retornos de backtracking. O caminho verde
ao final identifica a rota da resposta; em um
cache hit, essa rota pode terminar no nó que conhece a localização, antes de
alcançar o proprietário do recurso.

Os caches ficam em memória, separados por cenário e sessão do navegador. Ao
encerrar o servidor, esse estado é descartado. O histórico da página é apagado
ao recarregá-la. As buscas feitas na página não alteram os CSVs em `resultados/`.

Encerre o servidor com **Ctrl+C**. Se a porta estiver ocupada, escolha outra:

```bash
PYTHONPATH=src python3 -m p2p_search visualizar --porta 8001
```

Depois abra **http://127.0.0.1:8001**. Os arquivos HTML não devem ser abertos
diretamente: use o endereço do servidor para conectar a página ao Python.

## Execução rápida

É necessário ter Python 3.10 ou mais recente. Na raiz do projeto, execute:

```bash
make demonstrar
```

Esse único comando:

1. executa o cenário em anel;
2. executa o cenário em malha;
3. executa o cenário com dois hubs;
4. compara os quatro algoritmos;
5. mostra o resumo no terminal;
6. atualiza os CSVs e gráficos na pasta `resultados/`.

Para rodar testes automatizados, validar as configurações e executar os três
cenários em sequência:

```bash
make apresentar
```

## Estrutura do projeto

```text
busca-p2p/
├── cenarios/                 # Topologias usadas nos três experimentos
│   ├── anel_12_atalhos.json  # Anel de 12 nós e três atalhos
│   ├── malha_12.json        # Grade 3 × 4 com diagonais
│   ├── hubs_12.json         # Dois grupos interligados
│   └── basicos/            # Exemplos originais de 8 nós
├── interface/                # Página visual para a demonstração
│   ├── index.html            # Estrutura da página
│   ├── styles.css            # Aparência e adaptação a telas menores
│   ├── app.js                # Desenho da rede, controles e animação
│   └── README.md             # Como usar a página
├── resultados/               # CSVs e gráficos gerados automaticamente
│   ├── graficos/
│   ├── README.md
│   ├── resumo.csv
│   └── resultados_detalhados.csv
├── src/p2p_search/           # Código da aplicação
│   ├── charts.py             # Criação dos gráficos SVG
│   ├── cli.py                # Comandos do terminal
│   ├── config.py             # Leitura e validação dos cenários
│   ├── experiments.py        # Execução e comparação dos experimentos
│   ├── network.py            # Flooding, cache e contagem de mensagens
│   ├── web.py                # Servidor local e API para a interface
│   └── result.py             # Estrutura do resultado de uma busca
├── tests/                    # Testes automatizados
├── Makefile                  # Comandos curtos para execução
└── pyproject.toml            # Configuração do projeto Python
```

## Os três cenários

### 1. Anel com atalhos — 12 nós, 15 conexões

O anel mantém a sequência `n1` a `n12` e acrescenta três atalhos entre `n2`,
`n6` e `n10`. Os nós possuem de dois a quatro vizinhos. Os atalhos encurtam
alguns caminhos e permitem comparar a propagação por rotas diferentes.

### 2. Malha em grade — 12 nós, 21 conexões

Os peers formam uma grade de três linhas por quatro colunas, com quatro
diagonais adicionais. Cada nó possui de dois a cinco vizinhos. O desenho em
grade ajuda a distinguir caminhos curtos, ciclos e consultas duplicadas.

### 3. Hub duplo — 12 nós, 16 conexões

Os nós `n1` e `n7` são os hubs, cada um com cinco peers no seu grupo. Além da
ligação entre os hubs, existem duas conexões entre peers de grupos distintos
e três conexões locais. O nó `n4` é uma ponta da rede, útil para demonstrar
o backtracking. Os graus variam de um a seis.

### Recursos e comparação

Os três cenários usam a mesma distribuição: `r1` a `r12` são recursos próprios
de cada nó, `manual` possui réplicas em `n2`, `n7` e `n11`, e `dados` está em
`n4` e `n9`. Isso permite comparar as topologias com a mesma carga e demonstrar
que a busca pode encontrar qualquer réplica do recurso.

Na interface, cada cenário tem um desenho fixo específico: anel, grade ou dois
grupos. Os três exemplos originais de oito nós continuam em `cenarios/basicos/`
e podem ser usados nos comandos de terminal.

## Como a comparação funciona

Em cada cenário, o programa cria a mesma carga determinística para os quatro
algoritmos. Cada nó busca todos os recursos da rede durante três repetições.

Os algoritmos começam com redes separadas. Assim, o cache de um algoritmo não
contamina o resultado do outro. Os caches das versões informadas permanecem entre
suas buscas para mostrar o ganho após o aprendizado. Os passeios usam a mesma
semente por operação nas duas versões. O backtracking fica ativo no experimento.

As métricas apresentadas são:

- taxa de sucesso;
- média de mensagens trocadas;
- média de nós envolvidos;
- quantidade de respostas obtidas pelo cache.

Uma mensagem representa um envio entre dois vizinhos. Quando o recurso é
encontrado, as mensagens usadas para informar a localização ao nó de origem
também são contabilizadas.

## Backtracking e TTL

O backtracking está ativo por padrão e pode ser desligado na página.

- **Flooding:** se nenhum nó alcançado encontrar o recurso, as falhas voltam
  pela árvore de descoberta. Cada nó devolve uma mensagem ao seu pai, depois
  dos descendentes, até chegar à origem. Consultas duplicadas são descartadas.
  Esse retorno não reinicia a busca nem aumenta seu alcance.
- **Random walk com backtracking:** explora um ramo por vez com escolhas
  aleatórias. Ao chegar ao limite de profundidade ou esgotar os vizinhos de um
  ramo, volta ao nó anterior e tenta os vizinhos restantes. Continua até achar
  o recurso ou esgotar todas as alternativas dentro do alcance. Um nó pode ser
  reexplorado se for alcançado depois por um caminho mais curto, com mais TTL.
- **Random walk sem backtracking:** é o passeio clássico: escolhe entre todos
  os vizinhos, pode revisitar nós e para ao esgotar o TTL, sem retorno de falha.

No flooding e no passeio com backtracking, TTL limita a profundidade de cada
caminho a partir da origem. Ao voltar, o TTL disponível é calculado novamente
pela profundidade do nó: os outros ramos continuam tendo seu próprio alcance.
O total de consultas pode ultrapassar o TTL, pois tentativas em ramos distintos
são contabilizadas separadamente. O random walk clássico, sem backtracking,
continua limitado a TTL envios de consulta.

Exemplo de conferência: na malha de 12 nós, origem `n1`, recurso `r12`, TTL 2,
random walk, semente 42 e backtracking ativo, a busca explora oito nós distintos
e gera nove consultas e nove retornos. O recurso continua fora do alcance:
`n12` exige pelo menos três saltos desde `n1`. Com TTL 3, o backtracking pode
alcançá-lo. Se aparecerem apenas duas consultas e dois retornos nesse exemplo
com TTL 2, o servidor ainda está executando a implementação antiga.

Por exemplo, com TTL 1, uma origem com dois vizinhos pode consultar o primeiro,
voltar e consultar o segundo. São duas idas, mas cada caminho tem apenas um salto.
A busca só informa falha depois de tentar ambos. Todos os envios de ida, volta
e resposta entram no total de mensagens.

O alcance não aumenta automaticamente: com TTL 2, um recurso que exige três
saltos ainda pode ficar fora da busca. Para permitir a exploração da rede inteira
em qualquer cenário conectado, use TTL igual a `num_nodes - 1` ou maior. A versão
com backtracking é uma busca em profundidade com ordem aleatória, uma extensão
explícita do passeio clássico.

O resultado separa `query_messages`, `response_messages` e `backtrack_messages`.
O campo `messages` é a soma dos três. Por exemplo, numa linha, buscar um recurso
a três saltos com TTL 2 gera duas consultas e dois retornos de falha.

## Resultados e gráficos

Depois de executar `make demonstrar`, a pasta `resultados/` contém:

- `resumo.csv`: médias por cenário e algoritmo;
- `resultados_detalhados.csv`: todas as operações de busca;
- `graficos/mensagens_medias.svg`;
- `graficos/nos_medios.svg`;
- `graficos/taxa_cache.svg`.

Os gráficos usam a mesma escala e as mesmas cores para facilitar a comparação:

- azul escuro: `flooding`;
- azul claro: `informed_flooding`.
- marrom: `random_walk`;
- verde: `informed_random_walk`.

Após alterar os algoritmos ou a política de mensagens, execute `make demonstrar`
para recalcular os arquivos. Os CSVs e gráficos já existentes podem corresponder
à versão anterior, com dois algoritmos e sem retorno de falha.

![Média de mensagens](resultados/graficos/mensagens_medias.svg)

![Média de nós envolvidos](resultados/graficos/nos_medios.svg)

![Taxa de respostas obtidas pelo cache](resultados/graficos/taxa_cache.svg)

## Executar uma busca individual

```bash
export PYTHONPATH=src
python3 -m p2p_search buscar cenarios/anel_12_atalhos.json \
  --node-id n1 \
  --resource-id r5 \
  --ttl 4 \
  --algo flooding
```

Busca informada:

```bash
python3 -m p2p_search buscar cenarios/anel_12_atalhos.json \
  --node-id n1 \
  --resource-id r5 \
  --ttl 4 \
  --algo informed_flooding
```

Passeio aleatório reproduzível:

```bash
python3 -m p2p_search buscar cenarios/anel_12_atalhos.json \
  --node-id n1 --resource-id r5 --ttl 6 --algo random_walk --seed 42
```

Acrescente `--sem-backtracking` para executar o passeio clássico. A mesma opção
desativa o retorno de falha do flooding.

## Demonstrar o funcionamento do cache

O modo interativo preserva o cache entre várias buscas:

```bash
PYTHONPATH=src python3 -m p2p_search interativo cenarios/anel_12_atalhos.json
```

Dentro do modo interativo:

```text
buscar n1 r5 4 informed_flooding
cache n1
buscar n1 r5 0 informed_flooding
sair
```

A primeira busca encontra o recurso e atualiza o cache. A segunda pode responder
com zero mensagens porque `n1` já conhece a localização de `r5`.

## Outros comandos

Somente testes automatizados:

```bash
make testar
```

Somente validação dos três arquivos de configuração:

```bash
make validar
```

Comparar arquivos de cenário escolhidos manualmente:

```bash
PYTHONPATH=src python3 -m p2p_search comparar \
  cenarios/anel_12_atalhos.json cenarios/hubs_12.json \
  --ttl 6 --repeticoes 3 --saida resultados
```

## Formato dos cenários

```json
{
  "num_nodes": 3,
  "min_neighbors": 1,
  "max_neighbors": 2,
  "resources": {
    "n1": ["r1"],
    "n2": ["r2"],
    "n3": ["r3"]
  },
  "edges": [["n1", "n2"], ["n2", "n3"]]
}
```

O programa aceita JSON sem dependências externas. YAML também é aceito quando
`PyYAML` está instalado.
