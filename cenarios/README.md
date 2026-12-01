# Cenários da demonstração

| Arquivo | Nós | Conexões | Vizinhos por nó | Estrutura |
| --- | ---: | ---: | --- | --- |
| `anel_12_atalhos.json` | 12 | 15 | 2 a 4 | Anel e três atalhos |
| `malha_12.json` | 12 | 21 | 2 a 5 | Grade 3 × 4 e quatro diagonais |
| `hubs_12.json` | 12 | 16 | 1 a 6 | Dois hubs, rotas alternativas e uma ponta |

Os três cenários são usados por `make visual` e `make demonstrar`.

## Recursos

Todos têm a mesma distribuição, para facilitar a comparação:

- `r1` a `r12`: cada recurso fica no nó correspondente.
- `manual`: réplicas em `n2`, `n7` e `n11`.
- `dados`: réplicas em `n4` e `n9`.

Use `r5`, partindo de `n1` no anel, para observar a diferença entre TTL 2 e 4.
Use `manual` para destacar vários proprietários no desenho.
No hub duplo, `n4` não tem saída além de voltar ao hub `n1`.

## Exemplos básicos

`basicos/` preserva as três configurações originais de oito nós. Para usar uma
delas no terminal:

```bash
PYTHONPATH=src python3 -m p2p_search buscar cenarios/basicos/anel_8.json \
  --node-id n1 --resource-id r5 --ttl 4 --algo flooding
```
