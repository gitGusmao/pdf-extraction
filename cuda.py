# Testar detecção CUDA
import subprocess
import os
os.environ['CUDA_VISIBLE_DEVICES'] = '0'
try:
    import torch
    print(f'PyTorch CUDA disponível: {torch.cuda.is_available()}')
    if torch.cuda.is_available():
        print(f'GPU: {torch.cuda.get_device_name(0)}')
        print(f'VRAM total: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB')
except ImportError:
    print('PyTorch não instalado')