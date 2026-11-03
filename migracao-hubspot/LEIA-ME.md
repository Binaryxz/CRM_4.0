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

## Importação (concluída em 03/11/2026)
| Item | No CRM |
|---|---|
| Empresas / contatos / negócios | 15.727 / 37.828 / 15.928 |
| Tarefas / notas | 30.275 / 1.474 (com vínculos a contatos, empresas e negócios) |
| Ligações / reuniões / e-mails / mensagens | 3.506 / 1.824 / 251 / 2.694 (objetos Ligação, Reunião, E-mail (HubSpot), Mensagem) |
| Propriedades | 432 campos `hs*` (99 empresa, 147 contato, 186 negócio) + todas as propriedades cruas em **Dados HubSpot** |

Scripts: `sqlimport.py` (registros), `actimport.py` (atividades), `propsdump.py` + `propsclone.py` (propriedades).
Todos gravam direto no Neon e são idempotentes (rodar de novo atualiza, não duplica).
Não importar pela API REST (enche o Redis e derruba o login).

## Workflows
- 22 "etapa → tarefa" (`wfbuild.py`): 19 ativos, 3 rascunho (desligados no HubSpot).
- 3 "Operacional" FUP 6 dias (`wfgen.py --guard`): ativos, com trava (só move para MQL Inativo se o negócio ainda estiver na etapa).
- Status do lead, temperatura, ciclo MQL/SQL do contato, lembretes 48 h / 5 dias (`wfcustom.py`): ativos.
- "Oficial - Lead para MQL": rascunho (o critério do HubSpot nunca se cumpria; revisar).
- 19 campanhas de WhatsApp (`wfdisparo.py`): rascunho manual; detalhes em `docs/migracao-hubspot/campanhas-whatsapp.md`.
- Webhooks n8n de apoio: prazo em dias úteis, tabela de conversão, envio WhatsApp (DESLIGADO).
- Code steps estão desligados no servidor (falta `LOGIC_FUNCTION_TYPE=LOCAL` no Environment do Flux).
- Workflow da instalação "Create company when adding a new person": desativado (gerava empresas falsas).

## Falta
- Limpar ~89 empresas duplicadas e os registros "Teste A/B".
- Ligar o espelho `[Vendas Soberana] Espelho HubSpot → CRM` (n8n Ek8Ottrbk1ECdy8s) até o desligamento do HubSpot
  (cuidado: ele grava pela API, então dispara os workflows do CRM).
- Apagar o fluxo temporário de exportação (n8n WxIy9bJMVzgjcDz7) ao final.
- Traduzir os rótulos dos campos `hs*` (vieram em inglês do HubSpot).
- Metas (goal_targets) do HubSpot.

## FUP caixa new (Chatwoot conta 2, inbox 59)
- Fila `n8n_fup_new` (banco chatwoot do pgvector). Placar: 169 enviados, 174 pendentes.
- Fluxo de envio n8n `t5X8IgKCfbc4zVat` (**desligado**), vigia `fup-new/guard.sh`.
- Problema conhecido: envios pela Evolution ficam com 1 tique (SERVER_ACK) para contatos `@lid`.
