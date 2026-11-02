# Migração HubSpot → Vendas Soberana (passagem de bastão)

Estado em 02/11/2026. Para continuar numa sessão nova do Claude Code, abra uma sessão no
repositório **Binaryxz/CRM_4.0** e peça: *"leia migracao-hubspot/LEIA-ME.md e continue"*.

## Segredos (nunca no repositório)
Cadastre no ambiente da sessão (menu do ambiente → Edit → variáveis/Network secrets):

| Variável | O que é |
|---|---|
| `N8N_API_KEY` | chave da API do n8n (workflow.binaryxz.com) |
| `TWENTY_API_KEY` | chave de API da Vendas Soberana (Settings → APIs & Webhooks) |
| `NEON_DATABASE_URL` | string direta do Neon (Ohio, sem `-pooler`) |
| `TWENTY_REDIS_URL` | endereço do Redis Cloud |
| `EVOLUTION_API_KEY` | chave global da Evolution |
| `CHATWOOT_TOKEN` | token de API do Chatwoot (usuário Gabriel) |
| `PORTAINER_PASSWORD` | senha admin do Portainer (cpanel.binaryxz.com) |

Os scripts daqui leem arquivos em `/tmp/...scratchpad`; na sessão nova, crie esses
arquivos a partir das variáveis (`.twenty_key`, `.neon_url`, `.export_path` etc.).

## Infraestrutura
- CRM: https://sales.app.runonflux.io (Flux Orbit, app `sales`, nó nos EUA).
- Banco: Neon Ohio. Redis: Redis Cloud 250 MB (**mudar política para `noeviction`**).
- Credenciais extras do CRM no nó: `/app/vendas-soberana.env` (provisório). Salvar os mesmos
  valores no Environment do Flux assim que o limite de atualizações permitir.
- Chave `ENCRYPTION_KEY` e senhas do Neon/Redis apareceram em chat: **trocar**.

## Importação
- Feito: estrutura (23 etapas, 5 pipelines, 95 atributos, Responsável com 22 donos),
  15.726 empresas, ~3.500 contatos, 100 negócios.
- **Não importar pela API REST**: cada registro gera jobs pesados no Redis e derrubou o login.
- Usar `scripts/sqlimport.py`: lê o HubSpot pelo webhook temporário do n8n
  ("[Vendas Soberana] Exportação HubSpot") e grava direto no Neon (sem fila).
  `dados/state.json` guarda o mapa ID HubSpot → ID do CRM e o ponto de retomada.
- Falta: contatos, negócios, tarefas (30.269), ligações (3.506), reuniões (1.822),
  notas (1.474), e-mails (251), metas; recriar os 63 workflows (`docs/migracao-hubspot/`);
  limpar ~89 empresas duplicadas e os registros "Teste A/B"; ligar o espelho
  `[Vendas Soberana] Espelho HubSpot → CRM` (n8n, id Ek8Ottrbk1ECdy8s).

## FUP caixa new (Chatwoot conta 2, inbox 59)
- Fila `n8n_fup_new` (banco chatwoot do pgvector). Placar: 169 enviados, 174 pendentes.
- Fluxo de envio n8n `t5X8IgKCfbc4zVat` (**desligado**), vigia `fup-new/guard.sh`.
- Problema conhecido: envios pela Evolution ficam com 1 tique (SERVER_ACK) para contatos `@lid`.
