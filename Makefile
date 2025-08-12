# Makefile para Payment Bot

.PHONY: help install install-poetry setup start start-ngrok start-manual clean test poetry-shell

help: ## Mostra esta mensagem de ajuda
	@echo "Payment Bot - Comandos disponíveis:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

install-poetry: ## Instala as dependências com Poetry
	@echo "📦 Instalando dependências com Poetry..."
	poetry install

install: install-poetry ## Instala as dependências (alias para install-poetry)

setup: ## Configura o ambiente (copia .env.example para .env)
	@echo "⚙️  Configurando ambiente..."
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo "✅ Arquivo .env criado. Configure suas credenciais!"; \
	else \
		echo "⚠️  Arquivo .env já existe."; \
	fi

poetry-shell: ## Ativa o shell do Poetry
	@echo "🐚 Ativando shell Poetry..."
	poetry shell



start: ## Inicia o bot com ngrok automaticamente
	@echo "🚀 Iniciando bot com ngrok..."
	@if [ -x "./start_with_ngrok.sh" ]; then \
		./start_with_ngrok.sh; \
	else \
		python3 start_with_ngrok.py; \
	fi

start-manual: ## Inicia o bot manualmente (sem ngrok)
	@echo "🤖 Iniciando bot manualmente..."
	@echo "⚠️  Certifique-se de que WEBHOOK_BASE_URL no .env está correto!"
	@if [ -f "pyproject.toml" ] && command -v poetry >/dev/null 2>&1; then \
		echo "📦 Usando Poetry..."; \
		poetry run uvicorn src.wpp_webhook:app --host 0.0.0.0 --port 8000 --reload; \
	else \
		echo "🐍 Usando pip..."; \
		uvicorn wpp_webhook:app --host 0.0.0.0 --port 8000 --reload; \
	fi

ngrok-only: ## Inicia apenas o ngrok na porta 8000
	@echo "🌐 Iniciando ngrok..."
	ngrok http 8000

