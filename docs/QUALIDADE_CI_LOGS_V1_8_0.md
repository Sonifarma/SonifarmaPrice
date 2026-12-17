# Testes automaticos e log do servidor (V1.8.0)

## Testes no GitHub (CI)
A cada PR e a cada envio para a `main`, o GitHub roda `.github/workflows/testes.yml`:
testes Python (sem internet), teste SQL com PostgreSQL simulado (PGlite) e testes de navegador
(Playwright/Chromium) contra o servidor de teste com dados ficticios. So integre um PR com o
selo verde, porque o atualizador do servidor baixa diretamente a `main`.

Para rodar localmente: `python -m pytest -q tests` e, para o navegador, `bash tests/run_browser_tests.sh`
(variaveis PLAYWRIGHT_MODULE, CHROMIUM_EXECUTABLE e PYTHON_EXECUTABLE quando necessario).
O teste SQL compara datas em UTC: rode com `TZ=UTC`.

## Testes sem internet
`tests/conftest.py` bloqueia qualquer acesso a internet durante os testes. Uma fonte real
(Drogal, Drogaria Sao Paulo, Raia, Todo Dia) nunca e consultada por engano; os testes usam
respostas simuladas.

## Log do servidor
O servidor grava `logs\price.log` na pasta do Price (5 arquivos de ate 2 MB, os mais antigos sao
descartados). Falhas do Alpha7, das fontes online e de CSV recusado ficam registradas com o motivo.
Envie esse arquivo ao suporte quando uma tela mostrar erro. A pasta `logs` nao vai para o Git e
nao e substituida na atualizacao. Para desligar: `PRICE_LOG=0` no `.env`.
