import pywinocr
from PIL import Image
import os
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

def processar_os_final(caminho_imagem):
    print("🚀 Usando o motor nativo do Windows...")
    
    try:
        # 1. Detecta os motores de OCR instalados (o que você instalou vai aparecer aqui)
        engines = pywinocr.get_available_engines()
        if not engines:
            print("❌ Nenhum motor de OCR encontrado. Tente reiniciar o VS Code.")
            return
        
        ocr = engines[0]
        print(f"✅ Motor detectado: {ocr.name}")

        # 2. Lê a imagem
        texto = ocr.image_to_string(
            Image.open(caminho_imagem),
            lang='por' # 'por' para o pacote de português que o Windows tem
        )
        
        # 3. Gera o PDF que você já testou e funcionou
        nome_pdf = "OS_Finalizada.pdf"
        pdf = canvas.Canvas(nome_pdf, pagesize=A4)
        y = 800
        pdf.setFont("Helvetica-Bold", 14)
        pdf.drawString(50, y, "RESUMO DE ORDEM DE SERVIÇO")
        y -= 30
        
        pdf.setFont("Helvetica", 10)
        for linha in texto.split('\n'):
            if len(linha.strip()) > 2:
                if y < 50:
                    pdf.showPage()
                    y = 800
                pdf.drawString(50, y, linha[:95])
                y -= 15
        
        pdf.save()
        print(f"🎉 SUCESSO! PDF criado em: {os.path.abspath(nome_pdf)}")

    except Exception as e:
        print(f"❌ Erro: {e}")

if __name__ == "__main__":
    # Caminho para sua foto nos Downloads
    user = os.path.expanduser("~")
    foto = os.path.join(user, "Downloads", "Ordem.jpg")
    
    if os.path.exists(foto):
        processar_os_final(foto)
    else:
        print(f"❌ Não achei a foto em: {foto}")