#!/usr/bin/env bash
# Roda os testes de navegador contra o servidor de teste (dados ficticios).
# A ordem importa: o teste da fila cadastra o centro usado pelo cadastro manual de concorrentes.
set -u
PY="${PYTHON_EXECUTABLE:-python}"
PRICE_LOG=0 "$PY" tests/serve_product_review.py > servidor-teste.log 2>&1 &
servidor=$!
trap 'kill "$servidor" 2>/dev/null' EXIT
for i in $(seq 1 30); do curl -sf http://127.0.0.1:18770/api/status > /dev/null && break; sleep 1; done
status=0
for teste in tests/test_competitors_layout.cjs tests/test_help_browser.cjs tests/test_product_review_browser.cjs tests/test_product_live_search_browser.cjs tests/test_manual_competitors_browser.cjs tests/test_history_positioning_browser.cjs; do
  echo "== $teste"
  node "$teste" || status=1
done
[ "$status" = 0 ] || cat servidor-teste.log
exit $status
