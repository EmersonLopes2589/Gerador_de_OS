from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

def gerar_pdf_teste():
    pdf = canvas.Canvas("Teste_Simples.pdf", pagesize=A4)
    pdf.drawString(100, 800, "Se você está lendo isso, o PDF funcionou!")
    pdf.save()
    print("✅ PDF gerado na pasta do script!")

# ESTA LINHA TEM QUE FICAR ENCOSTADA NA ESQUERDA (SEM ESPAÇOS)
gerar_pdf_teste()