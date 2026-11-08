#!/bin/sh
# Plug and play: sobe (ou atualiza) as rotinas no servidor Docker Swarm (o mesmo do Portainer).
# Uso, no servidor, dentro desta pasta:   sh instalar.sh            (todas)
#                                         sh instalar.sh sem-resposta
# Precisa de rotinas.env preenchido (copie de rotinas.env.example). Pode rodar de novo quantas vezes quiser:
# troca de chave ou de código só reinicia o serviço; os dados ficam nos volumes.
set -e
cd "$(dirname "$0")"
[ -f rotinas.env ] || { echo "Falta rotinas.env (copie rotinas.env.example e preencha)."; exit 1; }
docker info --format '{{.Swarm.ControlAvailable}}' | grep -q true || { echo "Rode num nó manager do Swarm."; exit 1; }
set -a; . ./rotinas.env; set +a
for var in TWENTY_API_KEY CHATWOOT_API_TOKEN SMTP_USER SMTP_PASSWORD IA_KEY; do
  eval "v=\${$var}"; [ -n "$v" ] || { echo "Preencha $var em rotinas.env"; exit 1; }
done

config() {  # cria a config do código com o hash no nome (configs do Swarm não mudam depois de criadas)
  name="$1_$(sha256sum "$2/codigo.b64" | cut -c1-10)"
  docker config inspect "$name" >/dev/null 2>&1 || docker config create "$name" "$2/codigo.b64" >/dev/null
  echo "$name"
}

for rotina in ${1:-sem-resposta campanhas-criativos}; do
  case "$rotina" in
    sem-resposta) CODIGO_SEM_RESPOSTA=$(config agent_monitor sem-resposta); export CODIGO_SEM_RESPOSTA ;;
    campanhas-criativos) CODIGO_CAMPANHAS=$(config ads_audit campanhas-criativos); export CODIGO_CAMPANHAS ;;
    *) echo "Rotina desconhecida: $rotina"; exit 1 ;;
  esac
  docker stack deploy --prune -c "$rotina/stack.yml" "rotina-$rotina" >/dev/null
  echo "ok: rotina-$rotina (acompanhe: docker service logs -f rotina-${rotina}_rotina)"
done
