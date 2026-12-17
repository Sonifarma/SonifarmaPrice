# Historico de precos, coleta agendada e posicionamento (V1.9.0)

Tudo continua somente leitura: nenhum preco e alterado no Alpha7.

## Historico de precos online
Cada coleta nova dos sites (Drogal, Drogaria Sao Paulo, Droga Raia, Todo Dia) passa a ser guardada na
tabela `precos_historico` de `data\mercado.sqlite3`. Antes, cada consulta substituia a anterior.
Na ficha do produto, o quadro **Historico de precos online** mostra, por rede/vendedor: preco atual,
menor, maior, variacao entre a primeira e a ultima coleta do periodo e quantas vezes o preco mudou
(30, 90, 180 dias ou 1 ano). O historico comeca a partir desta versao.

API: `GET /api/mercado/online/historico?ean=7891234567890&dias=90`

## Coleta agendada
Recoleta, sem abrir o painel, os produtos ja consultados online nos ultimos 60 dias e os listados em
`data\produtos_monitorados.csv` (opcional, colunas `ean;descricao`). Usa as redes com loja cadastrada
dentro do raio a partir do centro da pesquisa, com os mesmos limites de acesso das consultas manuais.

No PowerShell, na pasta `C:\SonifarmaPrice`:

```powershell
# Testar uma coleta agora
.\.venv\Scripts\python.exe -m app.coleta_agendada executar --raio 2
# Agendar todo dia as 06:00 (Agendador de Tarefas do Windows, tarefa SonifarmaPrice_ColetaPrecos)
.\.venv\Scripts\python.exe -m app.coleta_agendada agendar --hora 06:00 --raio 2
# Conferir e remover o agendamento
.\.venv\Scripts\python.exe -m app.coleta_agendada status
.\.venv\Scripts\python.exe -m app.coleta_agendada remover
```

A tarefa roda com o usuario do Windows que a criou e somente quando ele esta conectado ao servidor
(mesma sessao em que o Price ja roda). O resultado fica em `logs\coleta.log`. Limite padrao: 300 produtos
por execucao (`--limite`). Raia e Todo Dia usam navegador e demoram mais; prefira horario fora do pico.

## Relatorio de posicionamento
Na aba **Pesquisa de mercado**, quadro **Posicionamento de precos**: para cada produto com preco online
coletado no periodo, mostra nosso preco e custo atuais do Alpha7, o menor preco online e a rede,
a diferenca em %, a margem atual e a margem caso o preco fosse igualado ao menor. Diferenca de ate 2%
conta como **Alinhado**. O botao **Baixar CSV (Excel)** exporta a mesma tabela com separador `;`.

APIs: `GET /api/posicionamento?dias=30` e `GET /api/posicionamento.csv?dias=30`.
Quando um EAN aparece em mais de uma embalagem no Alpha7, vale a primeira embalagem ativa.
