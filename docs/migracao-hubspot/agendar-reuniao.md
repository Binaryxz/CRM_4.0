# Agendar reunião pelo card do negócio (Google Agenda + Meet)

Como no HubSpot: no negócio, botão **Agendar reunião** → formulário → evento na agenda Google do
responsável pelo negócio, com link do Meet e convite ao contato → **Reunião** registrada no CRM
(ligada a negócio, contato e empresa) → negócio vai para **Apresentação** se estava antes dela
(o workflow dessa etapa cria as tarefas de acompanhamento).

Peças:
- n8n: `[Vendas Soberana] Agendar reunião (botão do negócio) → Google Agenda + CRM`, gerado por
  `migracao-hubspot/scripts/n8n_agendar.py <caminho do webhook> <chave>`.
- CRM: workflow `Agendar reunião` (gatilho manual num negócio, fixado no card), criado por
  `migracao-hubspot/scripts/wf_agendar.py <url do webhook> <chave> --activate` ou à mão (passo 4).

A chave (`x-vs-key`) e a URL do webhook ficam fora do git.

## 1. Google Workspace: conta de serviço com acesso às agendas (uma vez, admin)
1. console.cloud.google.com → projeto (novo ou existente) → **APIs e serviços → Biblioteca** → ativar **Google Calendar API**.
2. **IAM e administrador → Contas de serviço → Criar** (ex.: `n8n-agenda`) → aba **Chaves → Adicionar chave → JSON** (baixa o arquivo).
3. Copiar o **ID do cliente** (número) da conta de serviço.
4. admin.google.com → **Segurança → Controles de acesso e dados → Controles de API → Delegação em todo o domínio → Adicionar novo**:
   - ID do cliente: o número do passo 3
   - Escopo: `https://www.googleapis.com/auth/calendar.events`

## 2. n8n: uma credencial por vendedor
Credentials → **Add credential → Google Service Account API**, para cada vendedor:
- Service Account Email e Private Key: do JSON do passo 1.2
- **Impersonate a User**: ligado, e-mail do vendedor (`gsantos@binaryxz.com`, `aline.viera@binaryxz.com`)
- **Set up for use in HTTP Request node**: ligado, Scope `https://www.googleapis.com/auth/calendar.events`
- Nome: `Google Agenda - Gabriel`, `Google Agenda - Aline`

Para incluir outro vendedor: acrescentar em `SELLERS` no `n8n_agendar.py` (opção do campo Responsável → e-mail),
gerar de novo e reimportar. Negócio sem responsável (ou com responsável sem agenda) vai para a agenda do Gabriel (`DEFAULT`).

## 3. n8n: importar o fluxo
1. Workflows → **Import from file** → JSON gerado pelo `n8n_agendar.py`.
2. Nos nós **Google: Google Agenda - Gabriel / Aline**, escolher a credencial do passo 2.
3. Conferir que os nós **CRM: …** usam a credencial `Vendas Soberana API`.
4. Salvar e **ativar**.

## 4. CRM: o botão
Pelo script (precisa dos arquivos de login do usuário usados pelo `ugql.py`):
`python3 wf_agendar.py https://workflow.binaryxz.com/webhook/<caminho> <chave> --activate`

Ou à mão: Settings → Workflows → **+ Novo** → nome `Agendar reunião`:
1. Gatilho **Manual** → disponível em **um registro** de **Negócios** → ícone de calendário → **Fixar** (aparece no topo do card).
2. Ação **Formulário** com os campos:
   `data` (Data), `horario` (Texto, ex. 14:30), `duracao` (Número, minutos), `titulo` (Texto), `observacoes` (Texto).
3. Ação **Requisição HTTP**: POST na URL do webhook; cabeçalhos `Content-Type: application/json` e `x-vs-key: <chave>`;
   corpo JSON: `dealId` = id do negócio do gatilho e cada campo do formulário com o mesmo nome.
4. Ativar.

## 5. Testar
1. Num negócio de teste com contato que tenha e-mail seu: **Agendar reunião** → amanhã, 10:00, 30 min.
2. Conferir: evento na agenda do responsável com link do Meet; convite chegou no e-mail do contato;
   Reunião nova no negócio (Data/hora, Fim, Link da reunião); negócio em Apresentação se estava antes.
3. Apagar o evento e a Reunião de teste.

## Regras do fluxo
- Horário em Brasília (`-03:00`); aceita `14:30`, `14h30`, `14`. Duração entre 15 e 240 min (padrão 30).
- Título padrão: `Binary XZ | <nome do negócio sem " - [BC]">`.
- Contato sem e-mail: o evento é criado sem convidado e a Reunião anota "convite não enviado".
- Reunião guarda o ID do evento do Google em **Notas internas** (para cancelar/remarcar depois).

## Próximo passo
O bot de transcrição (Vexa) vai entrar sozinho nas Reuniões com link do Meet criadas aqui.
