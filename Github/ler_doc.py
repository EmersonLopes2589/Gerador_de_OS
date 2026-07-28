from docx import Document
import os

caminho = r'C:\Users\emerson.lopes\Desktop\Serviços da Enfermaria\FÉRIAS\FÉRIAS 2027\AVISO MARCAÇÃO DE FÉRIAS.doc'

print(f"Arquivo existe: {os.path.exists(caminho)}")
print(f"Tamanho: {os.path.getsize(caminho)} bytes")

try:
    doc = Document(caminho)
    print("\n=== PARÁGRAFOS ===")
    for i, p in enumerate(doc.paragraphs):
        if p.text.strip():
            print(f"[{i}] {p.text}")

    print("\n=== TABELAS ===")
    for i, table in enumerate(doc.tables):
        print(f"\nTabela {i}:")
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    print(f"  | {cell.text}")
except Exception as e:
    print(f"Erro: {e}")