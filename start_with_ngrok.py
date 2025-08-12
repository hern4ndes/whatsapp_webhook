#!/usr/bin/env python3
"""
Script para iniciar o Payment Bot com ngrok automaticamente
"""

import os
import sys
import time
import json
import signal
import subprocess
import requests
from pathlib import Path

def check_ngrok_installed():
    """Verifica se o ngrok está instalado"""
    try:
        subprocess.run(['ngrok', 'version'], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False

def check_env_file():
    """Verifica e cria arquivo .env se necessário"""
    env_path = Path('.env')
    example_path = Path('.env.example')
    
    if not env_path.exists():
        if example_path.exists():
            print("⚠️  Arquivo .env não encontrado. Copiando de .env.example...")
            env_path.write_text(example_path.read_text())
            print("📝 Configure suas credenciais no arquivo .env antes de continuar!")
            return False
        else:
            print("❌ Arquivos .env e .env.example não encontrados!")
            return False
    return True

def start_ngrok(port=8000):
    """Inicia o ngrok e retorna a URL pública"""
    print(f"🌐 Iniciando ngrok na porta {port}...")
    
    # Inicia ngrok em background
    process = subprocess.Popen([
        'ngrok', 'http', str(port), '--log=stdout'
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    
    # Aguarda inicialização
    time.sleep(3)
    
    try:
        # Obtém a URL do ngrok via API local
        response = requests.get('http://localhost:4040/api/tunnels')
        data = response.json()
        
        for tunnel in data['tunnels']:
            if tunnel['proto'] == 'https':
                return process, tunnel['public_url']
                
    except Exception as e:
        print(f"❌ Erro ao obter URL do ngrok: {e}")
        process.terminate()
        return None, None
    
    print("❌ Não foi possível obter URL HTTPS do ngrok")
    process.terminate()
    return None, None

def update_env_file(webhook_url):
    """Atualiza o arquivo .env com a nova URL do webhook"""
    env_path = Path('.env')
    
    if not env_path.exists():
        return False
    
    try:
        content = env_path.read_text()
        lines = content.split('\n')
        
        # Procura e atualiza a linha WEBHOOK_BASE_URL
        updated = False
        for i, line in enumerate(lines):
            if line.startswith('WEBHOOK_BASE_URL='):
                lines[i] = f'WEBHOOK_BASE_URL={webhook_url}'
                updated = True
                break
        
        if not updated:
            lines.append(f'WEBHOOK_BASE_URL={webhook_url}')
        
        env_path.write_text('\n'.join(lines))
        return True
        
    except Exception as e:
        print(f"⚠️  Erro ao atualizar .env: {e}")
        return False

def start_fastapi(port=8000):
    """Inicia o servidor FastAPI"""
    print("🤖 Iniciando o bot...")
    
    try:
        # Verifica se está em um ambiente Poetry
        result = subprocess.run(['poetry', 'env', 'info'], 
                              capture_output=True, text=True)
        
        if result.returncode == 0:
            print("📦 Usando ambiente Poetry...")
            subprocess.run([
                'poetry', 'run', 'uvicorn', 'wpp_webhook:app', 
                '--host', '0.0.0.0', 
                '--port', str(port), 
                '--reload'
            ])
        else:
            print("🐍 Usando ambiente Python padrão...")
            subprocess.run([
                'uvicorn', 'wpp_webhook:app', 
                '--host', '0.0.0.0', 
                '--port', str(port), 
                '--reload'
            ])
    except KeyboardInterrupt:
        print("\n🛑 Bot interrompido pelo usuário")

def main():
    print("🚀 Iniciando Payment Bot com ngrok...")
    
    # Verificações iniciais
    if not check_ngrok_installed():
        print("❌ ngrok não encontrado. Instale o ngrok primeiro:")
        print("   - Download: https://ngrok.com/download")
        print("   - Ou use: snap install ngrok (Ubuntu/Debian)")
        sys.exit(1)
    
    if not check_env_file():
        sys.exit(1)
    
    port = 8000
    ngrok_process = None
    
    try:
        # Inicia ngrok
        ngrok_process, webhook_url = start_ngrok(port)
        
        if not webhook_url:
            sys.exit(1)
        
        print(f"✅ ngrok iniciado com sucesso!")
        print(f"🔗 URL pública: {webhook_url}")
        
        # Atualiza arquivo .env
        if update_env_file(webhook_url):
            print("✅ Arquivo .env atualizado automaticamente!")
        else:
            print(f"📝 Atualize manualmente seu .env com: WEBHOOK_BASE_URL={webhook_url}")
        
        print("")
        print("📊 Dashboard do ngrok: http://localhost:4040")
        print("")
        
        # Inicia FastAPI
        start_fastapi(port)
        
    except KeyboardInterrupt:
        print("\n🛑 Parando serviços...")
    finally:
        if ngrok_process:
            ngrok_process.terminate()
            print("✅ ngrok parado")

if __name__ == "__main__":
    main()
