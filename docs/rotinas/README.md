# Rotinas automáticas — Vendas Soberana / Binary XZ

Tudo o que roda sozinho em volta do CRM: o que faz, quando roda, onde aparece o resultado e como subir de novo do
zero. As chaves ficam **só** no `rotinas.env` do servidor (nunca no Git).

## Subir em 3 passos (plug and play)

No servidor do Portainer (Hostinger, nó manager do Swarm), por SSH:

```bash
git clone https://github.com/Binaryxz/CRM_4.0.git && cd CRM_4.0/docs/rotinas
```

```bash
cp rotinas.env.example rotinas.env && nano rotinas.env
```

Cole as chaves (ou use o `rotinas.env` já preenchido que foi entregue fora do Git) e rode:

```bash
sh instalar.sh
```

Na primeira subida cada rotina roda na hora e manda um e-mail de teste para `EMAIL_TESTE`. Depois segue o horário.
As stacks aparecem no Portainer como `rotina-sem-resposta` e `rotina-campanhas-criativos`.

- **Trocar uma chave:** edite `rotinas.env` e rode `sh instalar.sh` de novo.
- **Atualizar o código:** `sh atualizar-codigo.sh <agent_monitor> <agent_audit_ads>`, depois `sh instalar.sh`.
- **Ver o que está acontecendo:** `docker service logs -f rotina-sem-resposta_rotina`.
- **Parar:** `docker stack rm rotina-sem-resposta` (os dados ficam no volume).

Sem SSH: no Portainer, crie as configs (Configs → Add config, colando o `codigo.b64` de cada pasta) e as stacks
(Stacks → Add stack, colando o `stack.yml` e carregando o `rotinas.env` em *Environment variables → Load variables
from .env file*), acrescentando `CODIGO_SEM_RESPOSTA` / `CODIGO_CAMPANHAS` com o nome da config criada.

## As rotinas

| # | Rotina | Quando | Resultado | Onde roda |
|---|---|---|---|---|
| 1 | Clientes sem resposta + resposta sugerida (todas as caixas do Chatwoot e o Wati) | todo dia, 19h | PDF por e-mail (Gabriel e Aline) | stack `rotina-sem-resposta` |
| 1b | Ranking dos códigos de anúncio por reuniões + **ranking semanal (terça a terça)** | todo dia, logo após a rotina 1 | CRM → **Códigos de anúncio** e **Ranking semanal** | stack `rotina-sem-resposta` |
| 2 | Melhores campanhas: funil por código, horários, 1ª resposta; qualificado/venda pela **etapa do negócio no CRM** | toda segunda, 8h | e-mail + CRM → Códigos de anúncio (campanha, anúncio, qualificados, vendas) | stack `rotina-campanhas-criativos` |
| 3 | Criativos novos no **mesmo modelo dos nossos anúncios da Biblioteca** (vídeo para WhatsApp, "Converse conosco", gancho + ✅ + chamada), com base no que mais qualifica e nos concorrentes | toda segunda, 8h (concorrentes 1× por mês) | e-mail com texto pronto, roteiro do vídeo e código novo | stack `rotina-campanhas-criativos` |
| 4 | Etapa dos negócios pela conversa (IA lê as 8 caixas e move o negócio) | todo dia | etapa no CRM | n8n `[Vendas Soberana] Etapa diária` (qibH0yQSO6WhvjLF) |

### Regras de contagem
- **Código de anúncio:** o que vem no fim da mensagem pronta do WhatsApp ("…mais informações sobre isso **BIN03**?"). O
  lead fica com o código da 1ª mensagem que mandou.
- **Reunião agendada:** convite do Meet enviado na conversa (o modal de agendamento do CRM gera essa mensagem). Conta na
  semana em que o convite saiu.
- **Semana:** terça 00h até a terça seguinte (horário de Brasília).
- **Qualificado:** etiqueta `mql`/`qualificado` **ou** negócio em Agendar reunião ou além. **Venda:** etiqueta `cliente`
  **ou** negócio em Account Management/Negócio fechado.

### No CRM
- **Códigos de anúncio:** posição, leads, respondidos, reuniões, taxa, reuniões na semana, qualificados, vendas, campanha,
  texto e ID do anúncio. Criado por `migracao-hubspot/scripts/codigos_anuncio_setup.py`.
- **Ranking semanal:** uma linha por semana e código (`03/11 a 10/11 · BTX02`) com agendamentos, leads e posição. Para ver
  a semana: filtre *Início (terça)* e ordene por *Posição*.

## Outras automações (n8n em workflow.binaryxz.com)

| Fluxo | ID | Gerado por (`migracao-hubspot/scripts/`) |
|---|---|---|
| Etapa diária (rotina 4) | qibH0yQSO6WhvjLF | `n8n_etapa_diaria.py` |
| Agendar reunião (modal do CRM / Cal.com) | CKxK5mq4XwwJQlLO | `n8n_agendar.py` |
| Agendamento Cal.com → CRM + Felipe entra na call | KiEf3J9qIll4g4Re | `n8n_calcom.py` |
| Vexa: agenda e resumo da call no CRM | RygLqoHDUfbAcV5N, guHAefhdWkxZAz2R | `n8n_vexa.py` |
| Base de conhecimento: lê arquivos anexados | dtVnQjiA5gfuYIRu | `n8n_kb_arquivos.py` |
| Links de agenda nos negócios | hvCgXa9SdyDu8uHu | `n8n_links_agenda.py` |
| IA (proxy DeepSeek usado pelas rotinas) | webhook `vs-ia-etapa-…` | — |

Felipe (bot das calls, Vexa + copiloto): `deploy/vexa/README.md`.

## Chaves usadas (todas em `rotinas.env`)

| Variável | De onde vem | Obrigatória |
|---|---|---|
| `TWENTY_API_KEY` | CRM → Settings → APIs & Webhooks | sim |
| `CHATWOOT_API_TOKEN` | Chatwoot → Perfil → Token de acesso | sim |
| `WATI_API_URL`, `WATI_API_TOKEN` | Wati → API Docs | para incluir o Wati |
| `SMTP_USER`, `SMTP_PASSWORD` | Zoho Mail | sim |
| `IA_KEY` | cabeçalho `x-vs-key` do webhook de IA no n8n | sim |
| `META_ACCESS_TOKEN`, `META_AD_ACCOUNT_ID` | Meta Business → Usuários do sistema → token só com `ads_read` | não (sem ela: sem gasto/custo) |
| `APIFY_TOKEN` | Apify → Settings → API & Integrations | não (sem ela: sem concorrentes) |

Ao trocar qualquer chave, atualize o `rotinas.env` e rode `sh instalar.sh`.
