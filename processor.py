#!/usr/bin/env python3
"""
Processador de PDF para dados PII - LGPD Compliant
Processa lotes de PDFs extraindo dados sensíveis localmente
"""

import os
import re
import json
import logging
from datetime import datetime
from pathlib import Path
import pdfplumber
import ollama
import hashlib
from typing import Dict, List, Any

from prompt_engineered_extractor import PromptEngineeredExtractor

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/pdf_processor.log'),
        logging.StreamHandler()
    ]
)

class ProcessadorPDFLGPD:
    def __init__(self, modelo="llama3.1"):
        self.modelo = modelo
        self.pasta_input = Path("pdfs_input")
        self.pasta_output = Path("dados_extraidos")
        self.pasta_logs = Path("logs")
        
        # Criar pastas se não existirem
        for pasta in [self.pasta_input, self.pasta_output, self.pasta_logs]:
            pasta.mkdir(exist_ok=True)
        
        self.campos_documento = [
            "nome_completo",
            "cpf",
            "rg",
            "data_nascimento",
            "endereco_completo",
            "cep",
            "telefone",
            "email",
            "estado_civil",
            "profissao",
            "salario",
            "cnpj",
            "razao_social"
        ]
    
    def gerar_hash_arquivo(self, caminho_arquivo: str) -> str:
        """Gera hash do arquivo para rastreamento"""
        with open(caminho_arquivo, 'rb') as f:
            return hashlib.md5(f.read()).hexdigest()
    
    def extrair_texto_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """Extrai texto e estruturas do PDF"""
        logging.info(f"Extraindo texto de: {pdf_path}")
        
        resultado = {
            "arquivo": str(pdf_path),
            "hash": self.gerar_hash_arquivo(pdf_path),
            "texto_completo": "",
            "paginas": [],
            "tabelas": [],
            "metadados": {},
            "timestamp": datetime.now().isoformat()
        }
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                resultado["metadados"] = {
                    "total_paginas": len(pdf.pages),
                    "metadata": pdf.metadata or {}
                }
                
                for i, page in enumerate(pdf.pages):
                    texto_pagina = page.extract_text()
                    if texto_pagina:
                        resultado["texto_completo"] += f"\n--- PÁGINA {i+1} ---\n{texto_pagina}"
                        resultado["paginas"].append({
                            "numero": i+1,
                            "texto": texto_pagina.strip()
                        })
                    
                    # Extrair tabelas
                    tabelas = page.extract_tables()
                    if tabelas:
                        for j, tabela in enumerate(tabelas):
                            resultado["tabelas"].append({
                                "pagina": i+1,
                                "tabela_id": j+1,
                                "dados": tabela,
                                "linhas": len(tabela),
                                "colunas": len(tabela[0]) if tabela else 0
                            })
                
        except Exception as e:
            logging.error(f"Erro ao extrair PDF {pdf_path}: {e}")
            resultado["erro"] = str(e)
        
        return resultado
    
    def criar_prompt_extracao(self, texto: str) -> str:
        """Cria prompt otimizado para documentos brasileiros"""
        campos_formatados = []
        for campo in self.campos_documento:
            if campo == "cpf":
                campos_formatados.append("cpf (formato: xxx.xxx.xxx-xx)")
            elif campo == "cnpj":
                campos_formatados.append("cnpj (formato: xx.xxx.xxx/xxxx-xx)")
            elif campo == "telefone":
                campos_formatados.append("telefone (formato: (xx) xxxxx-xxxx)")
            elif campo == "data_nascimento":
                campos_formatados.append("data_nascimento (formato: dd/mm/aaaa)")
            elif campo == "cep":
                campos_formatados.append("cep (formato: xxxxx-xxx)")
            else:
                campos_formatados.append(campo)
        
        engine = PromptEngineeredExtractor()
        prompt = engine.criar_prompt_otimizado(texto, campos_formatados, estrategia="anonimizado")
        print(prompt)
        # prompt = f"""
        #     Você é um especialista em extração de dados de documentos brasileiros.
        #     Analise cuidadosamente o texto e extraia as seguintes informações:

        #     {chr(10).join(['- ' + campo for campo in campos_formatados])}

        #     REGRAS IMPORTANTES:
        #     1. Retorne APENAS um JSON válido, sem texto explicativo
        #     2. Use null para campos não encontrados
        #     3. Mantenha formatação brasileira para datas, CPF, CNPJ, telefones
        #     4. Para endereços, inclua rua, número, bairro, cidade, estado
        #     5. Para salários, use apenas números (sem R$, vírgulas)
        #     6. Seja preciso - não invente informações

        #     TEXTO DO DOCUMENTO:
        #     {texto[:8000]}  # Limita texto para não sobrecarregar o modelo

        #     JSON:
        # """
            
        return prompt
    
    def extrair_com_ollama(self, texto: str) -> Dict[str, Any]:
        """Extrai dados usando Ollama"""
        prompt = self.criar_prompt_extracao(texto)
        
        try:
            logging.info("Processando com Ollama...")
            response = ollama.generate(
                model=self.modelo,
                prompt=prompt,
                options={
                    "temperature": 0.1,
                    "top_p": 0.9,
                    "num_predict": 1000
                }
            )
            
            resposta_texto = response['response'].strip()
            
            # Tentar extrair JSON
            import re
            json_match = re.search(r'\{.*\}', resposta_texto, re.DOTALL)
            
            if json_match:
                dados = json.loads(json_match.group())
                logging.info("Dados extraídos com sucesso")
                return dados
            else:
                logging.warning("JSON não encontrado na resposta")
                return {"erro": "Formato de resposta inválido", "resposta_bruta": resposta_texto}
                
        except json.JSONDecodeError as e:
            logging.error(f"Erro ao decodificar JSON: {e}")
            return {"erro": f"JSON inválido: {e}"}
        except Exception as e:
            logging.error(f"Erro no Ollama: {e}")
            return {"erro": f"Erro de processamento: {e}"}
    
    def validar_dados_extraidos(self, dados: Dict[str, Any]) -> Dict[str, Any]:
        """Valida dados extraídos (CPF, CNPJ, etc.)"""
        validacao = {"status": "ok", "alertas": []}
        
        # Validar CPF
        if dados.get("cpf"):
            cpf = re.sub(r'[^0-9]', '', dados["cpf"])
            if len(cpf) != 11:
                validacao["alertas"].append("CPF com formato inválido")
        
        # Validar CNPJ
        if dados.get("cnpj"):
            cnpj = re.sub(r'[^0-9]', '', dados["cnpj"])
            if len(cnpj) != 14:
                validacao["alertas"].append("CNPJ com formato inválido")
        
        # Validar email
        if dados.get("email"):
            import re
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, dados["email"]):
                validacao["alertas"].append("Email com formato inválido")
        
        if validacao["alertas"]:
            validacao["status"] = "com_alertas"
        
        return validacao
    
    def processar_arquivo(self, arquivo_pdf: Path) -> Dict[str, Any]:
        """Processa um único arquivo PDF"""
        logging.info(f"🔍 Processando: {arquivo_pdf.name}")
        
        # Extrair texto
        dados_pdf = self.extrair_texto_pdf(str(arquivo_pdf))
        
        if "erro" in dados_pdf:
            return dados_pdf
        
        # Extrair dados com LLM
        dados_extraidos = self.extrair_com_ollama(dados_pdf["texto_completo"])
        
        # Validar dados
        validacao = self.validar_dados_extraidos(dados_extraidos)
        
        # Resultado final
        resultado = {
            "arquivo_original": arquivo_pdf.name,
            "hash_arquivo": dados_pdf["hash"],
            "timestamp_processamento": datetime.now().isoformat(),
            "metadados_pdf": dados_pdf["metadados"],
            "dados_extraidos": dados_extraidos,
            "validacao": validacao,
            "total_tabelas": len(dados_pdf["tabelas"]),
            "tabelas": dados_pdf["tabelas"] if dados_pdf["tabelas"] else None,
            "processamento_local": True,
            "lgpd_compliant": True
        }
        
        return resultado
    
    def processar_lote(self) -> Dict[str, Any]:
        """Processa todos os PDFs da pasta input"""
        logging.info("🚀 Iniciando processamento em lote...")
        
        arquivos_pdf = list(self.pasta_input.glob("*.pdf"))
        
        if not arquivos_pdf:
            logging.warning("Nenhum PDF encontrado na pasta pdfs_input/")
            return {"erro": "Nenhum arquivo PDF encontrado"}
        
        resultados = {
            "timestamp_inicio": datetime.now().isoformat(),
            "total_arquivos": len(arquivos_pdf),
            "arquivos_processados": [],
            "erros": [],
            "estatisticas": {
                "sucessos": 0,
                "falhas": 0,
                "com_alertas": 0
            }
        }
        
        for arquivo in arquivos_pdf:
            try:
                resultado = self.processar_arquivo(arquivo)
                
                if "erro" in resultado:
                    resultados["erros"].append({
                        "arquivo": arquivo.name,
                        "erro": resultado["erro"]
                    })
                    resultados["estatisticas"]["falhas"] += 1
                else:
                    # Salvar resultado individual
                    nome_saida = f"{arquivo.stem}_dados.json"
                    caminho_saida = self.pasta_output / nome_saida
                    
                    with open(caminho_saida, 'w', encoding='utf-8') as f:
                        json.dump(resultado, f, indent=2, ensure_ascii=False)
                    
                    resultados["arquivos_processados"].append(nome_saida)
                    resultados["estatisticas"]["sucessos"] += 1
                    
                    if resultado["validacao"]["status"] == "com_alertas":
                        resultados["estatisticas"]["com_alertas"] += 1
                
                logging.info(f"✅ Processado: {arquivo.name}")
                
            except Exception as e:
                logging.error(f"❌ Erro ao processar {arquivo.name}: {e}")
                resultados["erros"].append({
                    "arquivo": arquivo.name,
                    "erro": str(e)
                })
                resultados["estatisticas"]["falhas"] += 1
        
        resultados["timestamp_fim"] = datetime.now().isoformat()
        
        # Salvar relatório geral
        with open(self.pasta_output / "relatorio_processamento.json", 'w', encoding='utf-8') as f:
            json.dump(resultados, f, indent=2, ensure_ascii=False)
        
        return resultados
    
    def gerar_relatorio_resumo(self) -> str:
        """Gera relatório resumido para auditoria LGPD"""
        try:
            with open(self.pasta_output / "relatorio_processamento.json", 'r', encoding='utf-8') as f:
                dados = json.load(f)
            
            resumo = f"""
                📊 RELATÓRIO DE PROCESSAMENTO - LGPD COMPLIANT

                🕐 Período: {dados['timestamp_inicio']} - {dados['timestamp_fim']}
                📁 Arquivos processados: {dados['estatisticas']['sucessos']}/{dados['total_arquivos']}
                ✅ Sucessos: {dados['estatisticas']['sucessos']}
                ❌ Falhas: {dados['estatisticas']['falhas']}  
                ⚠️  Com alertas: {dados['estatisticas']['com_alertas']}

                🔒 COMPLIANCE LGPD:
                - ✅ Processamento 100% local
                - ✅ Nenhum dado enviado para terceiros
                - ✅ Logs de auditoria disponíveis
                - ✅ Hash de integridade dos arquivos

                📄 Arquivos gerados:
                {chr(10).join(['- ' + arquivo for arquivo in dados['arquivos_processados']])}
            """
            
            return resumo
            
        except FileNotFoundError:
            return "❌ Relatório de processamento não encontrado"

def main():
    """Função principal"""
    print("🔒 Processador de PDF - LGPD Compliant")
    print("=====================================")
    
    # Verificar se Ollama está rodando
    try:
        ollama.list()
        print("✅ Ollama conectado")
    except:
        print("❌ Ollama não está rodando. Execute: ollama serve")
        return
    
    # Inicializar processador
    processador = ProcessadorPDFLGPD()
    
    # Processar arquivos
    resultado = processador.processar_lote()
    
    # Exibir resultados
    if "erro" in resultado:
        print(f"❌ {resultado['erro']}")
    else:
        print("\n" + processador.gerar_relatorio_resumo())
        print(f"\n📁 Dados salvos em: {processador.pasta_output}")

if __name__ == "__main__":
    main()