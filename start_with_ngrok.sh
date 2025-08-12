#!/bin/bash

# Script para iniciar o bot com ngrok automaticamente

echo "🚀 Iniciando Payment Bot com ngrok..."

# Verifica se o ngrok está instalado
if ! command -v ngrok &> /dev/null; then
    echo "❌ ngrok não encontrado. Instale o ngrok primeiro:"
    echo "   - Download: https://ngrok.com/download"
    echo "   - Ou use: snap install ngrok (Ubuntu/Debian)"
    exit 1
fi

# Verifica se o arquivo .env existe
if [ ! -f .env ]; then
    echo "⚠️  Arquivo .env não encontrado. Copiando de .env.example..."
    cp .env.example .env
    echo "📝 Configure suas credenciais no arquivo .env antes de continuar!"
    exit 1
fi

# Porta do FastAPI
PORT=7000

echo "🌐 Iniciando ngrok na porta $PORT..."

# Inicia o ngrok em background
ngrok http $PORT --log=stdout > ngrok.log &
NGROK_PID=$!

# Aguarda alguns segundos para o ngrok inicializar
sleep 3

# Obtém a URL do ngrok
NGROK_URL=$(curl -s http://localhost:4040/api/tunnels | python3 -c "
import sys, json
try:
    data = json.load(sys.stdin)
    for tunnel in data['tunnels']:
        if tunnel['proto'] == 'https':
            print(tunnel['public_url'])
            break
except:
    print(data)
")

if [ -z "$NGROK_URL" ]; then

    echo "❌ Erro ao obter URL do ngrok. Verifique se o ngrok está funcionando."
    kill $NGROK_PID 2>/dev/null
    exit 1
fi

echo "✅ ngrok iniciado com sucesso!"
echo "🔗 URL pública: $NGROK_URL"
echo "📝 Atualize seu .env com: WEBHOOK_BASE_URL=$NGROK_URL"

# Atualiza automaticamente o .env se possível
if command -v sed &> /dev/null; then
    sed -i "s|WEBHOOK_BASE_URL=.*|WEBHOOK_BASE_URL=$NGROK_URL|" .env
    echo "✅ Arquivo .env atualizado automaticamente!"
fi

echo ""
echo "🤖 Iniciando o bot..."
echo "📊 Dashboard do ngrok: http://localhost:4040"
echo ""

# Função para limpar processos ao sair
cleanup() {
    echo ""
    echo "🛑 Parando serviços..."
    kill $NGROK_PID 2>/dev/null
    echo "✅ ngrok parado"
    exit 0
}

# Captura sinais para limpeza
trap cleanup SIGINT SIGTERM

# Inicia o FastAPI
echo "🤖 Iniciando o bot..."

# Verifica se está em um projeto poetry
if [ -f "pyproject.toml" ] && command -v poetry &> /dev/null; then
    echo "📦 Usando ambiente Poetry..."
    poetry run python -m uvicorn src.whatsapp_langchain.wpp_webhook:app  --port $PORT --reload
else
    echo "🐍 Usando ambiente Python padrão..."
    python -m uvicorn src.whatsapp_langchain.wpp_webhook:app --host 0.0.0.0 --port $PORT --reload
fi
