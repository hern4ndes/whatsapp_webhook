English | **[Português](README.pt-BR.md)**

# WhatsApp Webhook

Connects [agent-service-toolkit](https://github.com/JoshuaC215/agent-service-toolkit) to [Z-API](https://www.z-api.io/), so that any agent running on the toolkit can talk over WhatsApp.

The toolkit already serves LangGraph agents over HTTP, and Z-API already sends and receives WhatsApp messages. This webhook is the piece between them: it has no AI of its own, it just takes the message to the agent and brings the answer back. Optionally, it also [notifies people when a payment is confirmed](#optional-payment-notifications).

```mermaid
flowchart LR
    W[WhatsApp] <--> Z[Z-API]
    Z <--> H[This webhook]
    H <--> T[agent-service-toolkit]
    T <--> A[Your agent]
```

## What happens with each message

1. Someone writes on WhatsApp, and Z-API sends the message to this webhook.
2. The webhook finds the conversation for that phone number, or creates a new one.
3. It sends the text to the agent on agent-service-toolkit, along with the conversation ID, so the agent remembers the context.
4. The agent's answer goes back to the person through Z-API.

Good to know:

- To switch agents, just change `AGENT_ID` in `.env`.
- Sending `sair` ("leave" in Portuguese) ends the conversation.
- Only text messages reach the agent. Groups, channels and broadcast lists are ignored.
- The webhook's own messages, such as errors, are in Brazilian Portuguese. You can change them in `conversation.py`, `payments.py` and `config.py`.

## In use

![WhatsApp conversation in Portuguese: the user confirms an appointment, receives a payment link, and gets a message once the payment is confirmed](docs/whatsapp.png)

*The first version, running with an appointment scheduling agent and a test payment. The user confirms the appointment, gets the link, and is notified once it is paid. The payment part came from [stripe-payment-bot](https://github.com/hern4ndes/stripe-payment-bot).*

## Getting started

You need Python 3.11 or later, [Poetry](https://python-poetry.org/), a Z-API instance and an agent running on agent-service-toolkit.

1. Clone, install and create the configuration file:

   ```bash
   git clone https://github.com/hern4ndes/whatsapp_webhook.git
   cd whatsapp_webhook
   poetry install
   cp .env.example .env
   ```

2. Fill in `.env`:

   | Variable | Where it comes from |
   |---|---|
   | `ZAPI_INSTANCE_ID`, `ZAPI_INSTANCE_TOKEN`, `ZAPI_CLIENT_TOKEN` | Z-API dashboard |
   | `AGENT_URL` | Address of agent-service-toolkit. Defaults to `http://localhost:8080` |
   | `AGENT_ID` | Agent name, as registered in `src/agents/agents.py` in the toolkit |
   | `WEBHOOK_SECRET` | Generate it with `openssl rand -hex 32` |
   | `PUBLIC_URL` | HTTPS address of this server |

   To test on your own computer, run `ngrok http 7000` and use the address it shows as `PUBLIC_URL`.

3. Start the server:

   ```bash
   poetry run uvicorn whatsapp_webhook.app:create_app --factory --port 7000 --no-access-log
   ```

On startup, it sets up the webhook in Z-API by itself. **This replaces any webhook for received messages already configured on that instance.**

## Optional: payment notifications

Off by default. With `STRIPE_API_KEY` set, the server checks Stripe every 30 seconds. To know who to notify, the payment link needs the phone number in its metadata:

```python
stripe.PaymentLink.create(
    line_items=[...],
    metadata={"phone_number": phone_number},
)
```

The webhook sends the phone number to the agent in `agent_config["phone_number"]`. [stripe-payment-bot](https://github.com/hern4ndes/stripe-payment-bot) already does this and explains how to run it on the toolkit.

## Security

- Credentials live only in `.env`, which is not committed to Git.
- The webhook address contains `WEBHOOK_SECRET`. Without it, nobody can fake a message. Do not share that address.
- `--no-access-log` keeps that address out of the logs. If there is a proxy in front, check its logs too.

## Structure

Files are in `src/whatsapp_webhook/`.

| File | Contents |
|---|---|
| `app.py` | Server and startup |
| `conversation.py` | Sessions, commands and replies |
| `zapi.py` | Communication with Z-API |
| `agent.py` | Communication with agent-service-toolkit |
| `payments.py` | Stripe payment notifications (optional) |
| `config.py` | Reads `.env` |

## Limitations

- Conversations are kept in memory: when the server restarts, everyone starts a new one.
- Run a single process, because sessions are not shared between processes.
- If the server is down for more than 10 minutes, payments made in that window may not trigger a notification.
