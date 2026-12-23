# WhatsApp Agent Webhook

Liga um agente de IA ao WhatsApp. Recebe as mensagens pela [Z-API](https://www.z-api.io/), conversa com um agente publicado no [agent-service-toolkit](https://github.com/JoshuaC215/agent-service-toolkit) e avisa a pessoa quando o pagamento dela é confirmado no Stripe.

![Conversa no WhatsApp: a pessoa confirma a consulta, recebe o link de pagamento e depois o aviso de pagamento confirmado](docs/whatsapp.png)

*Primeira versão em uso, em um projeto de agendamento de consultas, com pagamento de teste.*

## Como funciona

```mermaid
flowchart LR
    W[WhatsApp] <--> Z[Z-API]
    Z <--> H[Este webhook]
    H <--> A[agent-service-toolkit]
    A -->|cria o link| S[Stripe]
    S -->|pagamento confirmado| H
```

- Cada telefone tem a própria conversa, e o agente lembra do contexto.
- `sair` encerra a conversa.
- Mensagens de grupos, canais e listas de transmissão são ignoradas.
- Só mensagens de texto vão para o agente.

## O agente de pagamentos

O agente que cria os links de pagamento está em outro repositório: **[stripe-payment-bot](https://github.com/hern4ndes/stripe-payment-bot)**. Lá estão o fluxo em LangGraph e as ferramentas do Stripe. Para usá-lo aqui, publique o agente no agent-service-toolkit e grave o telefone nos metadados do link, como mostrado em [Aviso de pagamento](#aviso-de-pagamento).

## Como rodar

Você precisa de Python 3.11 ou mais novo, [Poetry](https://python-poetry.org/), uma instância da Z-API e um agente rodando no agent-service-toolkit.

1. Instale e crie o arquivo de configuração:

   ```bash
   poetry install
   cp .env.example .env
   ```

2. Preencha o `.env`. A Z-API exige um endereço HTTPS. Para testar no seu computador, use o ngrok e copie o endereço dele para `PUBLIC_URL`:

   ```bash
   ngrok http 7000
   ```

3. Inicie o servidor:

   ```bash
   poetry run uvicorn whatsapp_webhook.app:create_app --factory --port 7000 --no-access-log
   ```

Ao iniciar, ele configura sozinho o webhook na Z-API. **Isso substitui o webhook de mensagens recebidas que já estiver configurado na instância.**

## Aviso de pagamento

Com `STRIPE_API_KEY` preenchida, o servidor consulta o Stripe a cada 30 segundos. Para saber quem avisar, o link de pagamento precisa ter o telefone nos metadados:

```python
stripe.PaymentLink.create(
    line_items=[...],
    metadata={"phone_number": phone_number},
)
```

O webhook envia o telefone ao agente em `agent_config["phone_number"]`.

## Segurança

- As credenciais ficam só no `.env`, que não vai para o Git.
- O endereço do webhook contém o `WEBHOOK_SECRET`. Sem ele, ninguém consegue simular uma mensagem. Não compartilhe esse endereço.
- O `--no-access-log` evita que esse endereço apareça nos logs. Se houver um proxy na frente, confira os logs dele também.

## Estrutura

| Arquivo | Conteúdo |
|---|---|
| `app.py` | Servidor e inicialização |
| `conversation.py` | Sessões, comandos e respostas |
| `zapi.py` | Envio de mensagens pela Z-API |
| `agent.py` | Chamada ao agente |
| `payments.py` | Aviso de pagamento do Stripe |
| `config.py` | Leitura do `.env` |

## Limitações

- As conversas ficam em memória: ao reiniciar o servidor, cada pessoa começa uma nova.
- Rode com um único processo, porque as sessões não são compartilhadas entre processos.
- Se o servidor ficar mais de 10 minutos fora do ar, os pagamentos feitos nesse intervalo podem não gerar aviso.
