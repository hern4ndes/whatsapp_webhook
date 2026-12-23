**[English](README.md)** | Português

# WhatsApp Webhook

Liga o [agent-service-toolkit](https://github.com/JoshuaC215/agent-service-toolkit) à [Z-API](https://www.z-api.io/), para que qualquer agente publicado no toolkit converse pelo WhatsApp.

O toolkit já serve agentes LangGraph por HTTP, e a Z-API já envia e recebe mensagens do WhatsApp. Este webhook é a peça entre os dois: não tem IA, só leva a mensagem até o agente e traz a resposta. Se você quiser, ele também [avisa quando um pagamento é confirmado](#extra-aviso-de-pagamento).

```mermaid
flowchart LR
    W[WhatsApp] <--> Z[Z-API]
    Z <--> H[Este webhook]
    H <--> T[agent-service-toolkit]
    T <--> A[Seu agente]
```

## O que acontece a cada mensagem

1. A pessoa escreve no WhatsApp, e a Z-API envia a mensagem para este webhook.
2. O webhook descobre a qual conversa aquele telefone pertence. Se não houver, cria uma nova.
3. Ele envia o texto ao agente no agent-service-toolkit, junto com o identificador da conversa, para o agente lembrar do contexto.
4. A resposta do agente volta para a pessoa pela Z-API.

Bom saber:

- Para trocar de agente, basta mudar `AGENT_ID` no `.env`.
- `sair` encerra a conversa.
- Só mensagens de texto vão para o agente. Grupos, canais e listas de transmissão são ignorados.

## Exemplo em uso

![Conversa no WhatsApp: a pessoa confirma a consulta, recebe o link de pagamento e depois o aviso de pagamento confirmado](docs/whatsapp.png)

*Primeira versão em uso com um agente de agendamento de consultas, com pagamento de teste. A parte de pagamento veio do [stripe-payment-bot](https://github.com/hern4ndes/stripe-payment-bot).*

## Como rodar

Você precisa de Python 3.11 ou mais novo, [Poetry](https://python-poetry.org/), uma instância da Z-API e um agente rodando no agent-service-toolkit.

1. Baixe, instale e crie o arquivo de configuração:

   ```bash
   git clone https://github.com/hern4ndes/whatsapp_webhook.git
   cd whatsapp_webhook
   poetry install
   cp .env.example .env
   ```

2. Preencha o `.env`:

   | Variável | De onde vem |
   |---|---|
   | `ZAPI_INSTANCE_ID`, `ZAPI_INSTANCE_TOKEN`, `ZAPI_CLIENT_TOKEN` | Painel da Z-API |
   | `AGENT_URL` | Endereço do agent-service-toolkit. O padrão é `http://localhost:8080` |
   | `AGENT_ID` | Nome do agente, como está registrado em `src/agents/agents.py` no toolkit |
   | `WEBHOOK_SECRET` | Gere com `openssl rand -hex 32` |
   | `PUBLIC_URL` | Endereço HTTPS deste servidor |

   Para testar no seu computador, rode `ngrok http 7000` e use em `PUBLIC_URL` o endereço que ele mostrar.

3. Inicie o servidor:

   ```bash
   poetry run uvicorn whatsapp_webhook.app:create_app --factory --port 7000 --no-access-log
   ```

Ao iniciar, ele configura sozinho o webhook na Z-API. **Isso substitui o webhook de mensagens recebidas que já estiver configurado na instância.**

## Extra: aviso de pagamento

É opcional e fica desligado por padrão. Com `STRIPE_API_KEY` preenchida, o servidor consulta o Stripe a cada 30 segundos. Para saber quem avisar, o link de pagamento precisa ter o telefone nos metadados:

```python
stripe.PaymentLink.create(
    line_items=[...],
    metadata={"phone_number": phone_number},
)
```

O webhook envia o telefone ao agente em `agent_config["phone_number"]`. O [stripe-payment-bot](https://github.com/hern4ndes/stripe-payment-bot) já faz isso e explica como rodá-lo no toolkit.

## Segurança

- As credenciais ficam só no `.env`, que não vai para o Git.
- O endereço do webhook contém o `WEBHOOK_SECRET`. Sem ele, ninguém consegue simular uma mensagem. Não compartilhe esse endereço.
- O `--no-access-log` evita que esse endereço apareça nos logs. Se houver um proxy na frente, confira os logs dele também.

## Estrutura

| Arquivo | Conteúdo |
|---|---|
| `app.py` | Servidor e inicialização |
| `conversation.py` | Sessões, comandos e respostas |
| `zapi.py` | Comunicação com a Z-API |
| `agent.py` | Comunicação com o agent-service-toolkit |
| `payments.py` | Aviso de pagamento do Stripe (opcional) |
| `config.py` | Leitura do `.env` |

## Limitações

- As conversas ficam em memória: ao reiniciar o servidor, cada pessoa começa uma nova.
- Rode com um único processo, porque as sessões não são compartilhadas entre processos.
- Se o servidor ficar mais de 10 minutos fora do ar, os pagamentos feitos nesse intervalo podem não gerar aviso.
