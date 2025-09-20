#!/bin/bash
# install_pdf_extract_robust.sh

echo "🔧 Instalação robusta do PDF-Extract-Kit..."

# Ativar ambiente
conda activate pdf-extract

# Instalar dependências essenciais
echo "📦 Instalando dependências..."
conda install -c conda-forge pytorch torchvision torchaudio -y
conda install -c conda-forge opencv pandas numpy scipy -y
pip install transformers accelerate

# Clonar repositório
echo "📥 Clonando repositório..."
rm -rf PDF-Extract-Kit  # Remove se existir
git clone https://github.com/opendatalab/PDF-Extract-Kit.git
cd PDF-Extract-Kit

# Verificar se pyproject.toml existe e é válido
if [ -f "pyproject.toml" ]; then
    echo "🔍 Verificando pyproject.toml..."
    python -c "
import tomllib
try:
    with open('pyproject.toml', 'rb') as f:
        tomllib.load(f)
    print('✅ pyproject.toml válido')
except Exception as e:
    print(f'❌ pyproject.toml inválido: {e}')
    print('🔧 Renomeando arquivo problemático...')
    import os
    os.rename('pyproject.toml', 'pyproject.toml.broken')
"
fi

# Tentar diferentes métodos de instalação
echo "🚀 Tentando instalação..."

# Método 1: requirements.txt primeiro
if [ -f "requirements.txt" ]; then
    echo "📋 Instalando via requirements.txt..."
    pip install -r requirements.txt
fi

# Método 2: setup.py se existir
if [ -f "setup.py" ]; then
    echo "🛠️ Instalando via setup.py..."
    python setup.py develop --user 2>/dev/null || python setup.py install --user
fi

# Método 3: Adicionar ao PYTHONPATH
echo "🔗 Configurando PYTHONPATH..."
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
echo "export PYTHONPATH=\"\${PYTHONPATH}:$(pwd)\"" >> ~/.bashrc

# Testar instalação
echo "✅ Testando instalação..."
python -c "
import sys
import os
sys.path.insert(0, os.getcwd())

try:
    # Tentar importar diferentes módulos
    import torch
    print('✅ PyTorch: OK')
    
    import cv2
    print('✅ OpenCV: OK')
    
    # Tentar importar PDF-Extract-Kit
    try:
        from pdf_extract_kit.registry import MODELS
        print('✅ PDF-Extract-Kit: OK')
    except ImportError:
        try:
            import pdf_extract_kit
            print('✅ PDF-Extract-Kit: OK (módulo principal)')
        except ImportError:
            print('⚠️ PDF-Extract-Kit: Não importado, mas dependências OK')
            print('💡 Use PYTHONPATH para acessar as funções')
            
except Exception as e:
    print(f'❌ Erro: {e}')
"

echo "🏁 Instalação concluída!"
echo "💡 Se houver problemas, use: export PYTHONPATH=\"\${PYTHONPATH}:$(pwd)\""