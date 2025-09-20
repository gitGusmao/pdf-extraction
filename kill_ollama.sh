#!/bin/bash

echo "🔍 Verificando se o Ollama está rodando..."

# Verifica processos do ollama
PROCESS_IDS=$(pgrep ollama)

if [ -z "$PROCESS_IDS" ]; then
    echo "❌ Nenhum processo do Ollama está rodando."
else
    echo "✅ Ollama está rodando com os PIDs: $PROCESS_IDS"
    echo "🔪 Matando processos do Ollama..."
    kill -9 $PROCESS_IDS
    echo "✔️ Ollama finalizado."
fi

# Se existir serviço systemd
if systemctl list-units --type=service | grep -q ollama; then
    echo "🔍 Verificando serviço systemd do Ollama..."
    sudo systemctl stop ollama
    echo "✔️ Serviço Ollama parado via systemctl."
fi
