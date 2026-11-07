# Bot da call (Vexa) + Copiloto Binary XZ

O que faz:
- **Entra sozinho nas reuniões do Google Meet** registradas no CRM (botão "Agendar reunião", Cal.com ou
  reuniões que vêm do HubSpot): o n8n `Bot da call: agenda o Vexa nas reuniões` olha a cada 5 min as
  Reuniões com link do Meet que começam nos próximos 40 min e pede ao Vexa para entrar ~60 s antes.
- **Grava e transcreve** a call no nosso servidor (faster-whisper, português; o áudio não sai do servidor).
- **Tira dúvidas na hora**, com base na nossa base de conhecimento: alguém fala "Binary, como funciona …?"
  ou escreve "@binary …" no chat do Meet → o copiloto responde no chat do Meet (mensagem com 🤖) e na página
  do vendedor `https://chat.binaryxz.com/copiloto?t=<COPILOTO_PAGE_TOKEN>`. Se a resposta não estiver na
  base, diz que o time vai confirmar (não inventa preço nem prazo).
- **No fim da call**: o n8n `Bot da call: resumo no CRM` grava na Reunião um resumo (necessidades, objeções,
  próximos passos, valores citados, temperatura) e cria uma Nota com a transcrição completa e as perguntas
  respondidas, ligada à Reunião, ao negócio e ao contato.

Peças:
| Peça | Onde |
|---|---|
| Stack do Portainer (Vexa Lite, Postgres, armazenamento, transcrição, copiloto) | `deploy/vexa/vexa-stack.yml` |
| Copiloto (Node 22, sem dependências) | `deploy/vexa/copiloto/index.js` |
| Fluxos n8n (agenda + resumo) | `migracao-hubspot/scripts/n8n_vexa.py` |
| Base de conhecimento | arquivo Markdown montado do site, Drive e PDFs (fica **fora do git**) → config `copiloto_kb_vN` |

## Requisitos
- Servidor com **4 vCPU / 16 GB** (o Vexa abre um Chrome por call e a transcrição usa CPU).
- Rede `RedeBinary` e Traefik já existentes (a página do copiloto usa `chat.binaryxz.com/copiloto`, sem DNS novo).

## Instalação (Portainer)
1. **Configs** (Swarm → Configs → Add config):
   - `copiloto_index_v1` = conteúdo de `deploy/vexa/copiloto/index.js`
   - `copiloto_kb_v1` = a base de conhecimento (Markdown, até 500 KB)
2. **Stack** → Add stack → nome `vexa` → colar `vexa-stack.yml` → variáveis de ambiente:
   `VEXA_DB_PASSWORD`, `VEXA_ADMIN_TOKEN`, `VEXA_STORAGE_KEY`, `VEXA_STORAGE_SECRET` (aleatórios),
   `VEXA_API_KEY` (vazio na 1ª subida), `IA_URL` / `IA_KEY` (proxy DeepSeek do n8n),
   `COPILOTO_PAGE_TOKEN`, `COPILOTO_API_TOKEN`, `COPILOTO_END_WEBHOOK`, `COPILOTO_END_KEY`
   (os dois últimos são os do fluxo "resumo"). Opcional: `WHISPER_MODEL` (padrão `Systran/faster-whisper-small`).
3. Na 1ª subida o Vexa cria o usuário `self-host@vexa.ai` e uma chave `bot,tx` — copiar a chave do log do
   serviço `vexa_vexa` para `VEXA_API_KEY` e atualizar a stack (o copiloto passa a enxergar as calls).
4. n8n: ativar `Bot da call: agenda o Vexa nas reuniões` (o de resumo já fica ativo).

Atualizar o copiloto ou a base: criar `copiloto_index_v2` / `copiloto_kb_v2`, trocar o nome na stack e atualizar.

## Teste
1. Criar uma Reunião de teste com link do Meet para daqui a 10 min (ou pelo botão "Agendar reunião").
2. Entrar na call: o bot "Vexa" pede para entrar — aceitar.
3. Falar "Binary, o que é o Tech Operations?" e escrever "@binary vocês fazem app com Pix?" no chat.
4. Ver as respostas no chat do Meet e em `chat.binaryxz.com/copiloto?t=…`.
5. Sair da call: em ~1–2 min a Reunião ganha o resumo e a Nota com a transcrição.

## Limites conhecidos (Vexa 0.12)
- O bot não fala na call (só chat). Falar está previsto pelo Vexa, não liberado na API ainda.
- Precisa ser admitido na reunião (quem organiza clica em "Admitir").
- Uma call por vez no plano inicial (`max_concurrent_bots` do usuário); aumentar depois do teste.
