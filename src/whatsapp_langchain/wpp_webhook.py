import threading
import time
from fastapi import FastAPI, Request
import httpx
import os
import asyncio
from datetime import datetime

import stripe


from .models.whatsapp_message_model import WhatsAppMessage
from .models.chatbot_model import AIResponse
from dotenv import load_dotenv
import requests
import uuid
import re
import qrcode
import io
import base64
import aiohttp
print("🔄 Carregando variáveis de ambiente...")
load_dotenv()

ACTIVE_SESSIONS = {}

ZAPI_ID_INSTANCE = os.getenv("ZAPI_ID_INSTANCE")
ZAPI_TOKEN_INSTANCE = os.getenv("ZAPI_TOKEN_INSTANCE")
ZAPI_ACOUNT_TOKEN = os.getenv("ZAPI_ACOUNT_TOKEN")
ZAPI_API_URL = f"https://api.z-api.io/instances/{ZAPI_ID_INSTANCE}/token/{ZAPI_TOKEN_INSTANCE}/send-text"
ZAPI_BASE_URL = f"https://api.z-api.io/instances/{ZAPI_ID_INSTANCE}/token/{ZAPI_TOKEN_INSTANCE}"

AGENT_NAME = os.getenv("AGENT_NAME", "research_agent")
AGENT_SERVICE_PORT = os.getenv("AGENT_SERVICE_PORT", 8080)

URL_CHAT_BOT = f"http://0.0.0.0:{AGENT_SERVICE_PORT}/invoke?agent_id={AGENT_NAME}"

# URL base do seu webhook (deve ser atualizada com o domínio real)
WEBHOOK_BASE_URL = "https://seu-endereco.example.com"
# WEBHOOK_BASE_URL = os.getenv("WEBHOOK_BASE_URL", "https://seu-endereco.example.com")

stripe.api_key = os.getenv("STRIPE_API_KEY")
# Para debug - armazena últimos webhooks recebidos

async def gerar_otp():
    url = "https://maquina.example.com/token?drink_type=1&drink_ml=330"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            data = await resp.json()
            return str(data.get("token"))
        
class PaymentMonitor:
    def __init__(self):
        self.processed_payments = set()
        self.monitoring = False
        self.monitor_thread = None
    
    def check_new_payments(self):
        """Verifica novos pagamentos automaticamente."""
        print("🔄 Verificando novos pagamentos...")
        try:
            # Busca sessões dos últimos 10 minutos
            sessions = stripe.checkout.Session.list(
                created={'gte': int(time.time()) - 600},  # Últimos 10 minutos
                limit=20
            )
            print(f"🔄 Sessões encontradas: {len(sessions.data)}")

            for session in sessions.data:
                print(f"🔄 Verificando sessão: {session.id}")
                if session.payment_status == 'paid' and session.id not in self.processed_payments:
                    self.processed_payments.add(session.id)
                    asyncio.run(self.notify_payment_success(session))
                    
        except Exception as e:
            print(f"❌ Erro no monitoramento: {e}")

    async def notify_payment_success(self, session):
        """Notifica pagamento bem-sucedido."""
        try:
            print(f"🔔 Pagamento confirmado: {session.id}")
            amount_total = session.amount_total / 100
            currency = session.currency.upper()
            customer_name = session.customer_details.name if session.customer_details else "Cliente"
            
            
            # Busca detalhes do produto
            line_items = stripe.checkout.Session.list_line_items(session.id)
            product_name = "Produto"
            if line_items.data:
                product_name = line_items.data[0].description
            
            # Busca customer_id dos metadados
            customer_id = "N/A"
            if hasattr(session, 'payment_link') and session.payment_link:
                try:
                    payment_link = stripe.PaymentLink.retrieve(session.payment_link)
                    customer_id = payment_link.metadata.get('customer_id', 'N/A')
                    phone_number = payment_link.metadata.get('phone_number', 'N/A')
                except:
                    pass
            token = await gerar_otp()
            mensagem_confirmation = f"""Excelente! Seu token é: *{token}*
        
Digite este código na máquina e experimente nossa cerveja 🍺!"""
            
            print(mensagem_confirmation)
            print(f"🔍 Customer ID: {customer_id}, Phone: {phone_number}")
            await enviar_mensagem_zapi(phone_number, mensagem_confirmation)

        except Exception as e:
            print(f"❌ Erro ao notificar: {e}")
    
    def start_monitoring(self):
        """Inicia o monitoramento em background."""
        if not self.monitoring:
            self.monitoring = True
            print("🔄 Iniciando monitoramento de pagamentos...")
            self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.monitor_thread.start()
            print("🔄 Monitoramento de pagamentos ATIVADO!")
            
    
    def stop_monitoring(self):
        """Para o monitoramento."""
        self.monitoring = False
        print("⏹️ Monitoramento de pagamentos DESATIVADO.")
    
    def _monitor_loop(self):
        """Loop principal do monitoramento."""
        while self.monitoring:
            self.check_new_payments()
            time.sleep(5)  # Verifica a cada 30 segundos

# Instância do monitor
payment_monitor = PaymentMonitor()



app = FastAPI()

async def configurar_webhook_zapi(webhook_url: str, include_delivery: bool = False):
    """
    Configura o webhook na Z-API para receber mensagens.
    
    Args:
        webhook_url: URL do webhook que receberá as mensagens
        include_delivery: Se True, usa o endpoint que inclui mensagens enviadas por mim
    """
    endpoint = "update-webhook-received-delivery" if include_delivery else "update-webhook-received"
    url = f"{ZAPI_BASE_URL}/{endpoint}"
    
    payload = {
        "value": webhook_url
    }
    
    headers = {
        "client-token": ZAPI_ACOUNT_TOKEN,
        "content-type": "application/json"
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.put(url, json=payload, headers=headers)
            print(f"Configuração do webhook - Status: {response.status_code}")
            print(f"Resposta: {response.text}")
            
            if response.status_code == 200:
                return {"status": "success", "data": response.json()}
            else:
                return {"status": "error", "message": f"Erro HTTP {response.status_code}: {response.text}"}
                
        except Exception as e:
            print(f"Erro ao configurar webhook: {e}")
            return {"status": "error", "message": str(e)}

@app.on_event("startup")
async def startup_event():
    """Configura o webhook automaticamente quando o bot subir."""
    print("🚀 Iniciando configuração do webhook...")
    
    # URL do webhook que receberá as mensagens
    webhook_url = f"{WEBHOOK_BASE_URL}/webhooks/zapi/webhook"

    # Validação HTTPS
    if not webhook_url.startswith("https://"):
        print("⚠️  AVISO: Z-API requer URLs HTTPS. Use ngrok para desenvolvimento local.")
        print(f"   URL atual: {webhook_url}")
        print("   Execute: ./start_with_ngrok.sh ou python3 start_with_ngrok.py")
    
    # Configura o webhook
    resultado = await configurar_webhook_zapi(webhook_url)
    
    if resultado["status"] == "success":
        print(f"✅ Webhook configurado com sucesso para: {webhook_url}")
        if webhook_url.startswith("https://"):
            print("🔒 URL HTTPS detectada - Z-API aceita esta configuração")
            payment_monitor.start_monitoring()
    else:
        print(f"❌ Erro ao configurar webhook: {resultado['message']}")
        print("⚠️  Verifique suas credenciais e configurações da Z-API")
        if not webhook_url.startswith("https://"):
            print("💡 Dica: Use HTTPS. Execute: make start ou ./start_with_ngrok.sh")
            payment_monitor.stop_monitoring()


@app.post("/webhooks/zapi/webhook")
async def receive_zapi_message(request: Request):
    """
    Recebe mensagens da Z-API via webhook.
    A Z-API pode enviar diferentes estruturas de dados dependendo do tipo de evento.
    """
    
    try:
        data = await request.json()
        message_obj =  WhatsAppMessage.model_validate(data)  
        print(f"✅ Mensagem Recebida   - Sender Name: {message_obj.senderName}, Sender Phone: {message_obj.phone}, Text: {message_obj.text.message}")


        if ACTIVE_SESSIONS.get(message_obj.phone) is None:
            print("🔄 Criando nova sessão...")
            
            session = {
                "id": message_obj.phone,
                "thread_id": str(uuid.uuid4())
            }
            ACTIVE_SESSIONS[message_obj.phone] = session
            # await enviar_mensagem_zapi(message_obj.phone, "Seja bem-vindo ao Seu Assistente Virtual de marcação de consultas e exames, em que podemos ajudar você?")
        elif message_obj.text.message.upper() == "SAIR" or message_obj.text.message.upper() == "sair bot" or message_obj.text.message.upper() == "sair do bot":
            print("🔄 Encerrando sessão...")
            if message_obj.phone in ACTIVE_SESSIONS:
                
                del ACTIVE_SESSIONS[message_obj.phone]
                await enviar_mensagem_zapi(message_obj.phone, "Sessão encerrada. Você pode iniciar uma nova sessão a qualquer momento.")
            else:
                await enviar_mensagem_zapi(message_obj.phone, "Nenhuma sessão ativa encontrada.")
        
        session = ACTIVE_SESSIONS.get(message_obj.phone)
        if session:

            print(f"🔄 Sessão existente encontrada: {session['id']}, Thread ID: {session['thread_id']}")  
            headers = {
                "accept": "application/json",
                "Content-Type": "application/json"
            }

            data = {
                "message": message_obj.text.message,
                "thread_id": session["thread_id"],
                "agent_config": {
                    "phone_number": message_obj.phone
                    
                },
            }
            print(f"🔄 Enviando mensagem para o bot: {data}")
            response = requests.post(URL_CHAT_BOT, headers=headers, json=data)
            print(response.text)
            if response.status_code == 200:
                
                # Verifica se a resposta do bot contém um token no formato <token>...</token>
                aIResponse = AIResponse.model_validate(response.json())
                token_match = re.search(r"<token>(.*?)</token>", aIResponse.content)
                print(f"🔍 Verificando token na resposta do bot...")
                if token_match:
                    print(f"🔍 Token encontrado na resposta do bot.")
                    token = token_match.group(1)
                    print(f"🔑 Token encontrado na resposta: {token}")
                    # Gera o QR code a partir do token
                    qr = qrcode.QRCode(version=1, box_size=10, border=5)
                    qr.add_data(token)
                    qr.make(fit=True)
                    img = qr.make_image(fill='black', back_color='white')

                    # Salva a imagem em memória e converte para base64
                    buffer = io.BytesIO()
                    img.save(buffer, format="PNG")
                    buffer.seek(0)
                    img_base64 = base64.b64encode(buffer.read()).decode('utf-8')

                    # Monta a mensagem com o QR code em base64 (pode ser adaptado para enviar como mídia se a API suportar)
 
                    
                    # await enviar_mensagem_zapi(message_obj.phone, )
                    await enviar_mensagem_foto(message_obj.phone, aIResponse.content.replace(token_match.group(0), token).strip(), img_base64)
                    
                    return {"status": "ok", "message": "Mensagem enviada com QR code"}
                print(f"✅ Resposta do Bot - Status: {aIResponse.run_id}, Message: {aIResponse.content}")
                await enviar_mensagem_zapi(message_obj.phone,aIResponse.content)
        

    
    
        return {"status": "ok", "message": "Mensagem enviada"}
        

    except Exception as e:
        print(f"❌ Erro ao processar webhook: {e}")
        print(f"🔍 Request data: {await request.body()}")
        return {"status": "error", "message": str(e)}


async def enviar_mensagem_zapi(telefone, mensagem):
    payload = {
        "phone": telefone,
        "message": mensagem
    }
    headers = {
        "client-token": ZAPI_ACOUNT_TOKEN,
        "content-type": "application/json"
    }
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(ZAPI_API_URL, json=payload, headers=headers)
            print(f"Resposta do Z-API: {response.text}")
            return response.json()
        except Exception as e:
            print(f"Erro ao enviar mensagem: {e}")
            return {"error": str(e)}

async def enviar_mensagem_foto(telefone, mensagem, image_base64):
    payload = {
        "phone": telefone,
        "image": "data:image/png;base64," + image_base64,
        "caption": mensagem,
        "message": " "
        
    }
    headers = {
        "client-token": ZAPI_ACOUNT_TOKEN,
        "content-type": "application/json"
    }
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(ZAPI_API_URL, json=payload, headers=headers)
            print(f"Resposta do Z-API para foto: {response.text}")
            return response.json()
        except Exception as e:
            print(f"Erro ao enviar mensagem: {e}")
            return {"error": str(e)}
        
def processar_mensagem(texto):
    """
    Processa a mensagem recebida e gera uma resposta.
    
    Args:
        texto: Pode ser string ou dict
    
    Returns:
        str: Resposta para enviar
    """
    # Garante que temos uma string para processar
    if isinstance(texto, dict):
        # Se for dict, tenta extrair a mensagem
        texto = texto.get("message") or texto.get("text") or str(texto)
    
    if not texto or not isinstance(texto, str):
        return "Não entendi sua mensagem."
    
    # Converte para string se necessário e processa
    texto = str(texto).strip()
    
    if not texto:
        return "Não entendi sua mensagem."
    
    # Lógica simples de resposta automática
    texto_lower = texto.lower()
    
    if "oi" in texto_lower or "olá" in texto_lower or "hello" in texto_lower:
        return "Olá! Como posso ajudar você hoje?"
    
    if "tchau" in texto_lower or "bye" in texto_lower:
        return "Tchau! Tenha um ótimo dia!"
     
    if "ajuda" in texto_lower or "help" in texto_lower:
        return "Estou aqui para ajudar! Envie sua dúvida ou pergunta."
    
    # Resposta padrão
    return f"Recebi sua mensagem: '{texto}'. Como posso ajudar?"
