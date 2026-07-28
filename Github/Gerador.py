#!/usr/bin/env python3
"""
Gerador de Ordem de Servico IAMSPE.

Uso:
    python Gerador.py
    python Gerador.py Ordem.jpg
    python Gerador.py Ordem.jpg --pdf
    python Gerador.py Ordem.jpg --both

Sem argumentos, abre uma janela para selecionar a imagem e gera HTML + PDF.
Com uma imagem, gera HTML e abre no navegador.
"""

import importlib.util
import os
import sys
import webbrowser
from pathlib import Path

# Importacoes usadas pelo script carregado dinamicamente.
# Elas ajudam o PyInstaller a incluir as dependencias no .exe.
import requests  # noqa: F401
from dotenv import load_dotenv  # noqa: F401


if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
else:
    APP_DIR = Path(__file__).resolve().parent
    BUNDLE_DIR = APP_DIR

GEMINI_SCRIPT = BUNDLE_DIR / "Ordem_para_PDF_Gemini.py"
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def carregar_motor_gemini():
    if not GEMINI_SCRIPT.exists():
        print(f"Erro: arquivo base nao encontrado: {GEMINI_SCRIPT}")
        sys.exit(1)

    spec = importlib.util.spec_from_file_location("ordem_para_pdf_gemini", GEMINI_SCRIPT)
    if spec is None or spec.loader is None:
        print("Erro: nao foi possivel carregar o script Gemini.")
        sys.exit(1)

    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def escolher_imagem() -> str:
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        caminho = filedialog.askopenfilename(
            title="Selecione a imagem da Ordem de Servico",
            initialdir=str(APP_DIR),
            filetypes=[("Imagens", "*.jpg *.jpeg *.png *.webp")],
        )
        root.destroy()
        return caminho
    except Exception as e:
        print(f"Nao foi possivel abrir o seletor de imagem: {e}")
        return ""


def validar_imagem(caminho: str) -> Path:
    imagem = Path(caminho)
    if not imagem.is_file():
        print(f"Erro: arquivo nao encontrado: {imagem}")
        sys.exit(1)

    if imagem.suffix.lower() not in SUPPORTED_EXTENSIONS:
        print(f"Erro: formato nao suportado: {imagem.suffix}. Use JPG, PNG ou WEBP.")
        sys.exit(1)

    return imagem


def main():
    args = sys.argv[1:]
    gerar_pdf = "--pdf" in args
    gerar_ambos = "--both" in args
    abrir_html = "--no-open" not in args
    args = [a for a in args if a not in ("--pdf", "--both", "--no-open")]

    if not args:
        caminho_escolhido = escolher_imagem()
        if not caminho_escolhido:
            print("Nenhuma imagem selecionada. Encerrando.")
            sys.exit(0)
        args = [caminho_escolhido]
        gerar_ambos = True

    imagem = validar_imagem(args[0])
    motor = carregar_motor_gemini()

    if not getattr(motor, "GEMINI_API_KEY", ""):
        print(f"Erro: chave Gemini nao encontrada em {APP_DIR / 'chave_api_key.env'}")
        sys.exit(1)

    print("Extraindo dados da imagem...")
    dados = motor.extrair_dados_da_imagem(str(imagem))

    print("Gerando layout...")
    html = motor.gerar_html(dados)
    caso = dados.get("caso", "sem_numero") or "sem_numero"

    if gerar_pdf and not gerar_ambos:
        saida_pdf = imagem.parent / f"ordem_compacta_{caso}.pdf"
        motor.gerar_pdf(html, saida_pdf)
        print(f"PDF gerado: {saida_pdf.resolve()}")
        return

    saida_html = imagem.parent / f"ordem_compacta_{caso}.html"
    saida_html.write_text(html, encoding="utf-8")
    print(f"HTML gerado: {saida_html.resolve()}")

    if abrir_html:
        webbrowser.open(saida_html.resolve().as_uri())

    if gerar_ambos:
        saida_pdf = imagem.parent / f"ordem_compacta_{caso}.pdf"
        motor.gerar_pdf(html, saida_pdf)
        print(f"PDF gerado: {saida_pdf.resolve()}")


if __name__ == "__main__":
    main()
