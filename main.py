import pdfplumber
import openai
import json
from typing import Dict, List, Any
import re

class PDFLLMExtractor:
    def __init__(self, api_key: str, model: str = "gpt-4"):
        self.client = openai.OpenAI(api_key=api_key)
        self.model = model
    
    def extrair_texto_pdf(self, pdf_path: str) -> Dict[str, Any]:
        resultado = {
            "texto_completo": "",
            "paginas": [],
            "tabelas": [],
            "metadados": {}
        }
        
        with pdfplumber.open(pdf_path) as pdf:
            resultado["metadados"] = {
                "total_paginas": len(pdf.pages),
                "metadata": pdf.metadata
            }
            
            for i, page in enumerate(pdf.pages):
                # Texto da página
                texto_pagina = page.extract_text()
                if texto_pagina:
                    resultado["texto_completo"] += f"\n--- PÁGINA {i+1} ---\n{texto_pagina}"
                    resultado["paginas"].append({
                        "numero": i+1,
                        "texto": texto_pagina
                    })
                
                # Extrair tabelas
                tabelas = page.extract_tables()
                if tabelas:
                    for j, tabela in enumerate(tabelas):
                        resultado["tabelas"].append({
                            "pagina": i+1,
                            "tabela_id": j+1,
                            "dados": tabela
                        })
        
        return resultado
    
    def criar_prompt_extracao(self, texto: str, campos_desejados: List[str]) -> str:
        """
        Cria prompt estruturado para extração de dados
        
        Args:
            texto: Texto extraído do PDF
            campos_desejados: Lista de campos a extrair
            
        Returns:
            Prompt formatado
        """
        campos_str = "\n".join([f"- {campo}" for campo in campos_desejados])
        
        prompt = f"""
Você é um especialista em extração de dados de documentos. 
Analise o texto abaixo e extraia APENAS as seguintes informações:

{campos_str}

INSTRUÇÕES:
1. Retorne APENAS um JSON válido
2. Se um campo não for encontrado, use null
3. Para datas, use formato YYYY-MM-DD
4. Para valores monetários, use apenas números (sem símbolos)
5. Seja preciso - não invente informações

TEXTO DO DOCUMENTO:
{texto}

JSON:
"""
        return prompt
    
    def extrair_dados_com_llm(self, texto: str, campos_desejados: List[str]) -> Dict[str, Any]:
        """
        Usa LLM para extrair dados estruturados do texto
        
        Args:
            texto: Texto do PDF
            campos_desejados: Campos a extrair
            
        Returns:
            Dados extraídos estruturados
        """
        prompt = self.criar_prompt_extracao(texto, campos_desejados)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "Você é um especialista em extração de dados. Retorne apenas JSON válido."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,  # Baixa temperatura para consistência
                max_tokens=2000
            )
            
            # Extrair JSON da resposta
            resposta_texto = response.choices[0].message.content.strip()
            
            # Tentar extrair JSON se vier com texto adicional
            json_match = re.search(r'\{.*\}', resposta_texto, re.DOTALL)
            if json_match:
                json_str = json_match.group()
            else:
                json_str = resposta_texto
            
            return json.loads(json_str)
            
        except Exception as e:
            print(f"Erro ao processar com LLM: {e}")
            return {"erro": str(e)}
    
    def processar_pdf_completo(self, pdf_path: str, campos_desejados: List[str]) -> Dict[str, Any]:
        print("🔍 Extraindo texto do PDF...")
        dados_pdf = self.extrair_texto_pdf(pdf_path)
        
        print(dados_pdf)
        
        
        print("🤖 Processando com LLM...")
        dados_extraidos = self.extrair_dados_com_llm(
            dados_pdf["texto_completo"], 
            campos_desejados
        )
        
        return {
            "dados_extraidos": dados_extraidos,
            "metadados_pdf": dados_pdf["metadados"],
            "total_tabelas": len(dados_pdf["tabelas"]),
            "tabelas": dados_pdf["tabelas"] if dados_pdf["tabelas"] else None
        }

def processar_por_secoes(self, pdf_path: str):
    dados_pdf = self.extrair_texto_pdf(pdf_path)
    
    resultados = {}
    for pagina in dados_pdf["paginas"]:
        if pagina["numero"] <= 2:  # Primeiras páginas
            campos = ["dados_pessoais", "endereco"]
        else:  # Demais páginas
            campos = ["historico", "observacoes"]
        
        resultado = self.extrair_dados_com_llm(pagina["texto"], campos)
        resultados[f"pagina_{pagina['numero']}"] = resultado
    
    return resultados

def exemplo_uso():
    """
    Exemplo prático de como usar o extrator
    """
    
    # Configurar extrator
    extractor = PDFLLMExtractor(api_key="")
    
    # Definir campos a extrair (customize conforme sua necessidade)
    campos_para_extrair = [
        "nome_completo",
        "data_nascimento", 
        "cpf",
        "endereco_completo",
        "telefone",
        "email",
        "profissao",
        "estado_civil"
    ]
    
    # Processar PDF
    try:
        resultado = extractor.processar_pdf_completo(
            pdf_path="documento.pdf",
            campos_desejados=campos_para_extrair
        )
        
        # Exibir resultados
        print("✅ Dados extraídos:")
        print(json.dumps(resultado["dados_extraidos"], indent=2, ensure_ascii=False))
        
        if resultado["total_tabelas"] > 0:
            print(f"\n📊 Encontradas {resultado['total_tabelas']} tabelas no documento")
            
    except Exception as e:
        print(f"❌ Erro: {e}")

# Exemplo com Claude (Anthropic)
def exemplo_claude():
    """
    Exemplo usando Claude via API da Anthropic
    """
    import anthropic
    
    class PDFClaudeExtractor:
        def __init__(self, api_key: str):
            self.client = anthropic.Anthropic(api_key=api_key)
        
        def extrair_com_claude(self, texto: str, campos: List[str]) -> Dict:
            prompt = f"""
                Extraia as seguintes informações do texto:
                {', '.join(campos)}

                Retorne apenas JSON válido.

                Texto: {texto}
                """
            
            message = self.client.messages.create(
                model="claude-3-sonnet-20240229",
                max_tokens=1000,
                temperature=0,
                messages=[{"role": "user", "content": prompt}]
            )
            
            return json.loads(message.content[0].text)

if __name__ == "__main__":
    exemplo_uso()