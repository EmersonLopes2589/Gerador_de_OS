# Gerador de Ordens de Serviço (OS) em PDF

Sistema para geração de Ordens de Serviço em PDF utilizando Google Gemini API.

## Descrição

Este projeto gera automaticamente Ordens de Serviço em formato PDF, convertendo dados estruturados para documentos formatados usando a API Google Gemini.

## Arquivos Principais

- `Ordem_para_PDF_Gemini.py` - Script principal de geração
- `Gerador.py` - Módulo de geração
- `Print.py` - Utilitários de impressão
- `winocr.py` - Reconhecimento óptico de caracteres
- `TestePDF.py` - Testes de PDF

## Requisitos

- Python 3.x
- Google Gemini API Key
- PyPDF2 (para manipulação de PDFs)
- Bibliotecas de OCR

## Uso

Configure sua API Key e execute:
```bash
python Ordem_para_PDF_Gemini.py
```

## Exemplos

O projeto inclui exemplos de saída em:
- `ordem_compacta_256762.pdf` - Exemplo de PDF gerado
- `ordem_compacta_256762.html` - Versão HTML
