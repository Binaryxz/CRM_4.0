# Critério de estágio dos negócios a partir das conversas do Chatwoot

Escopo: Pipeline de vendas; caixas new (59), newsales (58) e NewSales3 (107) da conta 2;
conversas com atividade de 01/01/2026 em diante. Só negócios que já existem no CRM.

## 1. Fatos (extraídos de cada negócio)
| Fato | Quem calcula | Como |
|---|---|---|
| Última mensagem do lead, dias sem resposta | código | última mensagem recebida (não automática) no Chatwoot |
| Lead respondeu de verdade | IA | o lead escreveu algo além de "ok", emoji ou resposta automática |
| Reunião | IA | nenhuma / tentando agendar / agendada / realizada / não compareceu, com data |
| Escopo discutido depois da reunião | IA | requisitos, funcionalidades, prazos do projeto |
| Proposta enviada | IA | proposta, orçamento, carta-proposta ou taxas enviadas, com data |
| Negociando condições | IA | lead contesta preço/prazo/forma de pagamento depois da proposta |
| Contrato enviado | IA | contrato/minuta enviado para assinatura |
| Fechou | IA | pagou, assinou ou já está em atendimento como cliente |
| Recusa explícita | IA | sem interesse, sem orçamento, escolheu outro, número errado, spam |
| Pediu retorno futuro | IA | "me chama em março" etc., com data |
| Evidência | IA | trecho literal da mensagem que sustenta o fato mais avançado |

A IA não decide o estágio: ela só preenche esses fatos, sempre com o trecho de evidência.

Conferências feitas por código, sem depender da IA:
- **Evidência literal:** o trecho citado precisa existir na conversa; se não existir, o fato é descartado.
- **Mensagens padrão:** texto do vendedor enviado em 10 ou mais conversas (tabela de preço,
  apresentação, follow-up automático) é marcado e nunca serve de evidência.
- **Reunião precisa falar de agenda:** a evidência de reunião tem que conter termos de agendamento
  (reunião, horário, call, dia da semana, "às 12", link do Meet...). Pergunta de preço não conta.
- **Datas:** dias sem resposta e primeiro contato vêm dos horários das mensagens no Chatwoot.

## 2. Regras (aplicadas por código, nesta ordem; vale a primeira que bater)
1. Fechou → **Account Management**
2. Recusa explícita (a mais recente da conversa, sem reengajamento depois) → **Negócio perdido**
3. Contrato enviado → **Contrato**
4. Negociando condições **depois de proposta comprovada** → **Negociação**
5. Proposta enviada → **Pré-proposta enviada**
6. Escopo discutido **depois de reunião realizada** → **Definindo escopo** (antes disso é só a necessidade inicial: Conexão)
7. Reunião agendada ou realizada → **Apresentação**
8. Tentando agendar, ou não compareceu e o lead seguiu respondendo → **Agendar reunião**
9. Lead respondeu de verdade → **Conexão**
10. Nada disso: primeiro contato há até 7 dias → **Lead**; senão → **MQL (Inativo)**

## 3. Inatividade (por dias sem mensagem do lead)
- Lead, Conexão e Agendar reunião: mais de **30 dias** → **MQL (Inativo)**
- Apresentação, Definindo escopo, Pré-proposta e Negociação: mais de **90 dias** → **MQL (Inativo)**
- Contrato e Account Management nunca ficam inativos.
- Se o lead pediu retorno numa data futura, não inativa antes dessa data.

## 4. Travas de segurança
- Nunca rebaixa **Account Management, Contrato, Contrato enviado ou Negócio fechado**,
  exceto se a regra 1 confirmar a mesma coisa.
- **Negócio perdido** só reabre com avanço real nos últimos 30 dias: os fatos levam a
  Agendar reunião ou além. Responder "quem sabe no futuro" não reabre.
- Etiqueta **perdido\*** no Chatwoot vale como recusa, salvo reengajamento real (mesma regra acima).
- Etiqueta **cliente** vale como "fechou".
- Só muda se o estágio calculado for diferente do atual. Todo lote gera backup (de → para, motivo, evidência).

## 5. Validação
Execução de 05/11/2026: amostra de 18 mudanças lidas manualmente, 16 corretas (89%). Os 2 erros
(pergunta de preço tratada como agendamento) motivaram a regra "reunião precisa falar de agenda".

Antes de aplicar, uma amostra aleatória de negócios é lida conversa por conversa e comparada
com o resultado das regras. A taxa de acerto vai no relatório da execução.
