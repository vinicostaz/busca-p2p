.PHONY: apresentar demonstrar testar validar visual

PYTHONPATH := src
export PYTHONPATH

visual:
	python3 -m p2p_search visualizar

# Comando principal para apresentação: testa, valida e executa os três cenários.
apresentar: testar validar demonstrar

demonstrar:
	python3 -m p2p_search demonstrar

testar:
	python3 -m unittest discover -s tests -v

validar:
	python3 -m p2p_search validar cenarios/anel_12_atalhos.json
	python3 -m p2p_search validar cenarios/malha_12.json
	python3 -m p2p_search validar cenarios/hubs_12.json
