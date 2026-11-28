#!/bin/sh
# Gera os pacotes de código (codigo.b64, sem chaves nem dados) a partir dos repositórios das rotinas.
# Uso: sh atualizar-codigo.sh <pasta do agent_monitor> <pasta do agent_audit_ads>   e depois sh instalar.sh
set -e
cd "$(dirname "$0")"
here=$(pwd)
(cd "$1" && tar czf - --exclude=__pycache__ pyproject.toml README.md agent_monitor | base64 -w0) > "$here/sem-resposta/codigo.b64"
(cd "$2" && tar czf - --exclude=__pycache__ pyproject.toml README.md ads_audit data/competitors.csv | base64 -w0) \
  > "$here/campanhas-criativos/codigo.b64"
ls -l sem-resposta/codigo.b64 campanhas-criativos/codigo.b64
