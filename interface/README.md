# Interface visual

Execute a partir da raiz de `busca-p2p`:

```bash
make visual
```

Abra http://127.0.0.1:8000 no navegador. Para encerrar, pressione Ctrl+C no
terminal que executa o servidor.

O servidor agora recarrega automaticamente quando arquivos Python ou cenários
são alterados. Esse reinício limpa os caches. Recarregue a página em seguida.
Uma verificação de versão bloqueia respostas de servidores antigos, evitando
que uma interface atualizada mostre resultados de uma lógica anterior.

Se o servidor já estava aberto antes de essa função existir, encerre-o com
Ctrl+C e execute `make visual` de novo uma vez.

A página usa três cenários de 12 nós: anel com atalhos (15 conexões), malha
3 × 4 com diagonais (21) e hub duplo (16). Cada cenário possui um desenho fixo
próprio. Selecione `manual` ou `dados` para visualizar os recursos replicados.

## Arquivos

- `index.html`: estrutura e controles da página.
- `styles.css`: estilo da interface e da rede.
- `app.js`: chamadas ao servidor, desenho SVG e reprodução dos eventos.
- `../src/p2p_search/web.py`: servidor HTTP local e estado dos caches.

A página usa os algoritmos de `network.py`, com registro dos eventos reais da
busca. A consulta não é reimplementada em JavaScript. A animação agrupa os envios
simultâneos da mesma camada do flooding. O random walk percorre um caminho por
vez. Consultas, respostas e retornos de falha são contabilizados separadamente.

O desenho é criado uma vez por topologia. `requestAnimationFrame` move somente
os marcadores das mensagens, sem recriar os nós a cada passo. Pausar preserva a
posição das mensagens. Trocar de aba pausa a execução para não saltar etapas.

## Algoritmos e backtracking

Estão disponíveis flooding, flooding informado, random walk e random walk informado.
No passeio aleatório, a semente permite repetir as escolhas.

Com backtracking ativo, o flooding devolve falhas pela árvore de descoberta
quando nenhum nó alcançado encontra o recurso. O random walk evita revisitas,
retorna quando o ramo termina ou chega à profundidade máxima e tenta os vizinhos
restantes. Só informa falha após esgotar todos os ramos permitidos pelo TTL.
O TTL é por caminho, não um orçamento global de consultas: retornar a um nó
permite explorar outro ramo com o alcance disponível naquela profundidade.
Uma chegada por caminho mais curto permite reexplorar o nó. Idas, respostas e
retornos contam como mensagens, por isso seu total pode ser maior que o TTL.

Com TTL 1, por exemplo, a origem consulta um vizinho, volta e tenta o próximo.
Para buscar em toda a rede de 12 nós, permita TTL 11 ou maior.

Desative o backtracking para usar o random walk clássico, que pode revisitar
nós, ou para encerrar flooding sem mensagens de retorno de falha.

Clique nos nós para escolher a origem. Durante a animação, o clique apenas
mostra os recursos e o cache do nó no painel lateral, sem mudar a busca em curso.

O cache aprendido aparece ao concluir a reprodução. O servidor mantém o cache
separado por cenário e sessão do navegador. O botão “Limpar cache” atua somente
no cenário selecionado, sem apagar o histórico da página.

Não abra `index.html` diretamente no gerenciador de arquivos: o servidor é
necessário para executar as buscas Python.
