# Resultados dos experimentos

Esta pasta é atualizada automaticamente por:

```bash
make demonstrar
```

Arquivos gerados:

- `resumo.csv`: uma linha por cenário e algoritmo, com as médias usadas nos gráficos.
- `resultados_detalhados.csv`: uma linha para cada operação de busca.
- `graficos/mensagens_medias.svg`: comparação da média de mensagens.
- `graficos/nos_medios.svg`: comparação da média de nós envolvidos.
- `graficos/taxa_cache.svg`: percentual de respostas obtidas pelo cache.

Cada algoritmo recebe uma rede nova no início do cenário. O cache de cada
versão informada é preservado entre suas buscas para demonstrar o aprendizado.

O comando compara os quatro algoritmos com backtracking ativo. Os passeios
usam sementes reproduzíveis. O CSV detalhado separa consultas, respostas e
retornos. Rode `make demonstrar` para atualizar os arquivos existentes após
alterações no código; resultados anteriores podem conter apenas dois algoritmos
ou os cenários básicos de oito nós. Os novos cenários usam 12 nós: anel com
atalhos, malha em grade e hub duplo.

O passeio com backtracking agora usa TTL por caminho e esgota os ramos
admissíveis antes de informar falha. Recalcule os resultados após essa mudança;
os arquivos existentes podem refletir o limite global de consultas anterior.
