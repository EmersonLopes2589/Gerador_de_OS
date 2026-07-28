# 📄 Gerador de Ordens de Serviço em PDF

Projeto para geração automática de **Ordens de Serviço (OS)** em formato **PDF**, utilizando a **Google Gemini API** para conversão de dados estruturados em documentos formatados.

---

## 🚀 Novidades da última atualização
- Ajustes no script principal `Ordem_para_PDF_Gemini.py`
- Melhorias na integração com a API Gemini
- Correções em funções de OCR e manipulação de PDF
- Inclusão de exemplos de saída em PDF e HTML

---

## 📂 Estrutura do Projeto
- **Ordem_para_PDF_Gemini.py** → Script principal de geração
- **Gerador.py** → Módulo auxiliar de geração
- **Print.py** → Utilitários de impressão
- **winocr.py** → Reconhecimento óptico de caracteres
- **TestePDF.py** → Testes de PDF
- **ordem_compacta_256762.pdf** → Exemplo de PDF gerado
- **ordem_compacta_256762.html** → Exemplo em HTML

---

## 🛠 Requisitos
- **Python 3.x**
- **Chave de API do Google Gemini**
- Bibliotecas:
  - `PyPDF2`
  - `reportlab`
  - `pytesseract` (para OCR)

---

## ▶️ Como usar
1. Configure sua **API Key** do Google Gemini.  
2. Instale as dependências:
   ```bash
   pip install -r requirements.txt
