import os
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
import winocr # Usa o motor que já vem no seu Windows 10/11

def processar_print_os(caminho_imagem):
    print(f"Iniciando leitura de: {caminho_imagem}")
    
    if not os.path.exists(caminho_imagem):
        print("❌ Arquivo não encontrado!")
        return

    try:
        # 1. Extrai o texto usando o motor do próprio Windows
        # Isso substitui o Tesseract e o EasyOCR
        print("Extraindo texto (OCR do Windows)...")
        resultado = winocr.recognize_pillow(Image.open(caminho_imagem), lang="pt-BR")
        texto = resultado.text
        
        # 2. Configura o PDF
        nome_pdf = "OS_Final_Compactada.pdf"
        pdf = canvas.Canvas(nome_pdf, pagesize=A4)
        largura, altura = A4
        y = altura - 50
        
        pdf.setFont("Helvetica-Bold", 14)
        pdf.drawString(50, y, "ORDEM DE SERVIÇO - RESUMO")
        y -= 30
        
        pdf.setFont("Helvetica", 10)
        
        # 3. Filtra e escreve as linhas no PDF
        linhas = [l.strip() for l in texto.split('\n') if len(l.strip()) > 2]
        
        for linha in linhas:
            if y < 50:
                pdf.showPage()
                y = altura - 50
                pdf.setFont("Helvetica", 10)
            
            # Limita o tamanho da linha para não sair da folha
            pdf.drawString(50, y, linha[:95]) 
            y -= 15
            
        pdf.save()
        print(f"✅ Sucesso! PDF gerado: {os.path.abspath(nome_pdf)}")

    except Exception as e:
        print(f"❌ Erro: {e}")

# EXECUÇÃO (Certifique-se que o nome do arquivo está certo)
arquivo_alvo = r"c:\Users\emerson.lopes\AppData\Local\Programs\Python\Python313\Ordem.jpg"
processar_print_os(arquivo_alvo)