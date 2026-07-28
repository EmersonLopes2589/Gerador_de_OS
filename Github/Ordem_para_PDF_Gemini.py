#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║   Compactador de Ordem de Serviço IAMSPE  [Gemini - Grátis] ║
║   Uso: python Ordem_para_PDF_Gemini.py <imagem.jpg>          ║
║        python Ordem_para_PDF_Gemini.py <imagem.jpg> --pdf    ║
║   Saída: ordem_compacta_<caso>.html  (padrão)               ║
║          ordem_compacta_<caso>.pdf   (com flag --pdf)        ║
╚══════════════════════════════════════════════════════════════╝

Dependências:
    pip install Pillow requests weasyprint

Como obter a chave GRATUITA do Gemini:
    1. Acesse https://aistudio.google.com
    2. Clique em "Get API Key" → "Create API key"
    3. Cole a chave na variável GEMINI_API_KEY abaixo,
       ou defina a variável de ambiente GEMINI_API_KEY.
"""

import sys
import os
import base64
import json
import re
import datetime
import time
import requests
from pathlib import Path

# ─── CONFIGURAÇÃO ───────────────────────────────────────────────
from dotenv import load_dotenv

if getattr(sys, 'frozen', False):
    SCRIPT_DIR = Path(sys.executable).parent
else:
    SCRIPT_DIR = Path(__file__).resolve().parent

ENV_FILE = SCRIPT_DIR / "chave_api_key.env"
load_dotenv(ENV_FILE)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

# Modelo principal e fallbacks (todos gratuitos e com suporte a imagem)
MODELS = [
    "gemini-2.5-flash-lite",   # principal — mais rápido e gratuito
    "gemini-2.5-flash",        # 1º fallback
    "gemini-2.0-flash",        # 2º fallback
    "gemini-2.0-flash-lite",   # 3º fallback
]

# Configuração de retry para erros 503 / 429 / 500
MAX_RETRIES   = 5     # máximo de tentativas por modelo
RETRY_WAIT_S  = [5, 10, 20, 40, 60]  # esperas em segundos (backoff exponencial)
# ────────────────────────────────────────────────────────────────

# ══════════════════════════════════════════════════════════════════
#  1. EXTRAÇÃO DE DADOS VIA VISÃO COMPUTACIONAL (Gemini)
# ══════════════════════════════════════════════════════════════════

PROMPT_EXTRACAO = """
Analise esta imagem de uma Ordem de Serviço do sistema IAMSPE e extraia TODOS os dados visíveis.
Retorne APENAS um JSON válido, sem texto adicional, sem markdown, sem ```json.

Formato esperado:
{
  "caso": "número do caso (apenas dígitos)",
  "titulo": "título/serviço do chamado",
  "status": "Aberto | Pendente | Fechado | Em andamento",
  "prioridade": "valor ou vazio",
  "tipo": "valor",
  "categoria": "valor completo incluindo subcategorias",
  "fila": "valor",
  "responsavel": "nome ou Não definido",
  "destinatario": "nome completo",
  "criado_por": "nome",
  "criado_em": "DD/MM/AAAA às HH:MM",
  "atualizado_em": "DD/MM/AAAA às HH:MM",
  "descricao": "texto completo da descrição (preserve quebras de linha com \\n)",
  "tipo_contato": "Telefone/Ramal | E-mail/Teams",
  "contato": "número ou endereço",
  "direcionamento": "Abrir chamado para mim | Abrir chamado para outra pessoa",
  "item_reparo": "valor",
  "desc_equipamento": "valor ou vazio",
  "complexo": "Complexo Hospitalar | Complexo Administrativo (Av. Ibirapuera 981)",
  "hospital": "valor",
  "setor": "valor",
  "quarto": "valor",
  "status_anterior": "status anterior se visível no histórico, ex: Pendente"
}

Se um campo não estiver visível na imagem, use string vazia "".
"""


# Códigos HTTP que merecem retry (sobrecarga / rate-limit / erro temporário)
_RETRY_CODES = {429, 500, 502, 503, 504}


def _chamar_gemini(model: str, imagem_b64: str, media_type: str) -> str:
    """Faz UMA chamada à API Gemini e retorna o texto bruto da resposta."""
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={GEMINI_API_KEY}"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {"inline_data": {"mime_type": media_type, "data": imagem_b64}},
                    {"text": PROMPT_EXTRACAO},
                ]
            }
        ],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 1500},
    }
    resp = requests.post(
        url,
        headers={"Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


def extrair_dados_da_imagem(caminho_imagem: str) -> dict:
    """
    Envia a imagem para o Gemini e extrai os dados estruturados.
    Implementa retry com backoff exponencial para erros temporários (503, 429…)
    e troca de modelo automaticamente se o principal continuar falhando.
    """
    print(f"Lendo imagem: {caminho_imagem}")
    with open(caminho_imagem, "rb") as f:
        imagem_b64 = base64.standard_b64encode(f.read()).decode("utf-8")

    ext = Path(caminho_imagem).suffix.lower()
    media_types = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                   ".png": "image/png", ".webp": "image/webp"}
    media_type = media_types.get(ext, "image/jpeg")

    ultimo_erro = None

    for model in MODELS:
        print(f"Enviando para analise via Gemini Vision... (modelo: {model})")

        for tentativa in range(MAX_RETRIES):
            try:
                raw = _chamar_gemini(model, imagem_b64, media_type)

                # Remove possíveis blocos markdown residuais
                raw = re.sub(r"^```json\s*", "", raw)
                raw = re.sub(r"\s*```$", "", raw)

                dados = json.loads(raw)
                print(f"[OK] Dados extraidos com sucesso! (modelo: {model}, tentativa: {tentativa + 1})")
                return dados

            except requests.HTTPError as e:
                codigo = e.response.status_code
                ultimo_erro = e

                if codigo in _RETRY_CODES:
                    espera = RETRY_WAIT_S[min(tentativa, len(RETRY_WAIT_S) - 1)]
                    motivo = "sobrecarga" if codigo == 503 else f"HTTP {codigo}"
                    msg = (
                        f"[!] API retornou {codigo} ({motivo}) — "
                        f"tentativa {tentativa + 1}/{MAX_RETRIES}. "
                        f"Aguardando {espera}s..."
                    )
                    print(msg)
                    time.sleep(espera)
                    continue  # próxima tentativa no mesmo modelo
                else:
                    # Erro não recuperável (401, 403, 400…) — não adianta retry
                    raise

            except (json.JSONDecodeError, KeyError, IndexError) as e:
                ultimo_erro = e
                espera = RETRY_WAIT_S[min(tentativa, len(RETRY_WAIT_S) - 1)]
                print(
                    f"[!] Resposta invalida da API — tentativa {tentativa + 1}/{MAX_RETRIES}. "
                    f"Aguardando {espera}s..."
                )
                time.sleep(espera)
                continue

            except requests.Timeout:
                ultimo_erro = requests.Timeout("Timeout")
                espera = RETRY_WAIT_S[min(tentativa, len(RETRY_WAIT_S) - 1)]
                print(
                    f"[!] Timeout na requisicao — tentativa {tentativa + 1}/{MAX_RETRIES}. "
                    f"Aguardando {espera}s..."
                )
                time.sleep(espera)
                continue

        # Esgotou as tentativas neste modelo → tenta o próximo
        print(f"[!] Modelo {model} esgotou {MAX_RETRIES} tentativas. Tentando proximo modelo...")

    # Todos os modelos falharam
    # Verifica se foi problema de rate limit (429)
    if ultimo_erro and hasattr(ultimo_erro, 'response') and getattr(ultimo_erro.response, 'status_code', 0) == 429:
        raise RuntimeError(
            "RATE_LIMIT: Limite de requisições da API Gemini gratuita atingido.\n"
            "O plano gratuito tem limite diário de chamadas.\n"
            "Aguarde alguns minutos ou até o próximo dia e tente novamente."
        )
    raise RuntimeError(
        f"Todos os modelos Gemini falharam apos {MAX_RETRIES} tentativas cada.\n"
        f"Ultimo erro: {ultimo_erro}"
    )


# ══════════════════════════════════════════════════════════════════
#  2. GERAÇÃO DO HTML COMPACTO  (idêntico ao original)
# ══════════════════════════════════════════════════════════════════

def iniciais(nome: str) -> str:
    if not nome or nome.lower() in ("não definido", "nao definido", ""):
        return "ND"
    partes = nome.split()
    return "".join(p[0] for p in partes[:2]).upper()


def classe_status(status: str) -> str:
    s = status.lower()
    if "aberto" in s:
        return "badge-aberto"
    if "fechado" in s or "encerrado" in s:
        return "badge-fechado"
    if "andamento" in s:
        return "badge-andamento"
    return "badge-pendente"


def gerar_html(d: dict) -> str:
    hoje = datetime.date.today().strftime("%d/%m/%Y")
    caso = d.get("caso", "—")
    titulo = d.get("titulo", "Ordem de Serviço")
    status = d.get("status", "—")
    status_anterior = d.get("status_anterior", "Pendente") or "Pendente"

    resp_ini = iniciais(d.get("responsavel", ""))
    dest_ini = iniciais(d.get("destinatario", ""))

    desc_raw = d.get("descricao", "").replace("<", "&lt;").replace(">", "&gt;")
    desc_html = desc_raw.replace("\n", "<br>")

    desc_equip_row = ""
    if d.get("desc_equipamento"):
        desc_equip_row = f"""
            <div class="p-field">
              <div class="p-label">Descrição do equipamento</div>
              <div class="p-value">{d['desc_equipamento']}</div>
            </div>"""

    css_status = classe_status(status)

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<title>Ordem de Serviço #{caso} – {titulo}</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'IBM Plex Sans', sans-serif;
    font-size: 11px; color: #1a202c; background: #fff;
    padding: 14px 18px; max-width: 780px; margin: 0 auto;
  }}
  .header {{
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 2.5px solid #1a56a0; padding-bottom: 8px; margin-bottom: 12px;
  }}
  .header-left {{ display: flex; align-items: center; gap: 10px; }}
  .header-icon {{
    width: 36px; height: 36px; background: #1a56a0; border-radius: 6px;
    display: flex; align-items: center; justify-content: center;
    color: #fff; font-weight: 700; font-size: 14px;
  }}
  .header-title {{ font-size: 16px; font-weight: 700; color: #1a56a0; }}
  .header-sub   {{ font-size: 9.5px; color: #4a5568; margin-top: 1px; }}
  .caso-badge {{
    background: #1a56a0; color: #fff; padding: 4px 12px;
    border-radius: 20px; font-size: 11px; font-weight: 600;
    font-family: 'IBM Plex Mono', monospace;
  }}
  .grid-3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8px; margin-bottom: 8px; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }}
  .card {{ border: 1px solid #cbd5e0; border-radius: 6px; overflow: hidden; }}
  .card-header {{
    background: #1a56a0; color: #fff; font-weight: 700;
    font-size: 9px; text-transform: uppercase; letter-spacing: .06em; padding: 4px 10px;
  }}
  .card-body {{ padding: 7px 10px; background: #fff; }}
  .p-field {{ margin-bottom: 5px; }}
  .p-field:last-child {{ margin-bottom: 0; }}
  .p-label {{ font-size: 8px; text-transform: uppercase; letter-spacing: .05em; color: #4a5568; font-weight: 600; margin-bottom: 1px; }}
  .p-value {{ font-size: 11px; font-weight: 500; line-height: 1.35; }}
  .mono {{ font-family: 'IBM Plex Mono', monospace; }}
  .badge {{
    display: inline-block; padding: 2px 8px; border-radius: 12px;
    font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: .04em;
  }}
  .badge-aberto    {{ background: #dbeafe; color: #1e40af; }}
  .badge-fechado   {{ background: #dcfce7; color: #166534; }}
  .badge-andamento {{ background: #fef9c3; color: #854d0e; }}
  .badge-pendente  {{ background: #f3e8ff; color: #6b21a8; }}
  .p-avatar {{ display: flex; align-items: center; gap: 6px; font-size: 11px; font-weight: 500; }}
  .p-av-circle {{
    width: 24px; height: 24px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 9px; font-weight: 700; color: #fff; flex-shrink: 0;
  }}
  .av-blue {{ background: #1a56a0; }}
  .av-gray {{ background: #718096; }}
  .p-tl {{ display: flex; align-items: center; gap: 4px; font-size: 10px; }}
  .p-tl-dot {{ width: 8px; height: 8px; border-radius: 50%; background: #cbd5e0; }}
  .p-tl-dot-green {{ background: #059669; }}
  .desc-box {{ border: 1px solid #cbd5e0; border-radius: 6px; margin-bottom: 8px; overflow: hidden; }}
  .desc-title {{
    background: #1a56a0; color: #fff; font-weight: 700;
    font-size: 9px; text-transform: uppercase; letter-spacing: .06em; padding: 4px 10px;
  }}
  .desc-text {{ padding: 8px 10px; font-size: 10.5px; line-height: 1.6; white-space: pre-wrap; }}
  .footer {{
    display: flex; justify-content: space-between; align-items: center;
    border-top: 1px solid #e2e8f0; margin-top: 10px; padding-top: 6px;
    font-size: 8.5px; color: #718096;
  }}
  @media print {{
    body {{ padding: 0; }}
    @page {{ margin: 10mm; }}
  }}
</style>
</head>
<body>

<div class="header">
  <div class="header-left">
    <div class="header-icon">OS</div>
    <div>
      <div class="header-title">Ordem de Serviço</div>
      <div class="header-sub">IAMSPE – Gestão de Chamados &nbsp;|&nbsp; {titulo}</div>
    </div>
  </div>
  <div class="caso-badge">#{caso}</div>
</div>

<div class="grid-3">
  <div class="card">
    <div class="card-header">Status</div>
    <div class="card-body">
      <div class="p-field">
        <div class="p-label">Status atual</div>
        <div class="p-value"><span class="badge {css_status}">{status}</span></div>
      </div>
    </div>
  </div>

  <div class="card">
    <div class="card-header">Classificação</div>
    <div class="card-body">
      <div class="p-field">
        <div class="p-label">Prioridade</div>
        <div class="p-value">{d.get('prioridade') or '—'}</div>
      </div>
      <div class="p-field">
        <div class="p-label">Tipo</div>
        <div class="p-value">{d.get('tipo', '—')}</div>
      </div>
      <div class="p-field">
        <div class="p-label">Categoria</div>
        <div class="p-value">{d.get('categoria', '—')}</div>
      </div>
      <div class="p-field">
        <div class="p-label">Fila</div>
        <div class="p-value">{d.get('fila', '—')}</div>
      </div>
    </div>
  </div>

  <div class="card">
    <div class="card-header">Responsáveis</div>
    <div class="card-body">
      <div class="p-field">
        <div class="p-label">Responsável</div>
        <div class="p-avatar">
          <div class="p-av-circle av-gray">{resp_ini}</div>
          <div>{d.get('responsavel') or 'Não definido'}</div>
        </div>
      </div>
      <div class="p-field" style="margin-top:8px">
        <div class="p-label">Destinatário</div>
        <div class="p-avatar">
          <div class="p-av-circle av-blue">{dest_ini}</div>
          <div>{d.get('destinatario', '—')}</div>
        </div>
      </div>
    </div>
  </div>
</div>

<div class="card" style="margin-bottom:8px">
  <div class="card-header">Datas</div>
  <div class="card-body" style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px">
    <div class="p-field">
      <div class="p-label">Criado em</div>
      <div class="p-value mono">{d.get('criado_em', '—')}</div>
    </div>
    <div class="p-field">
      <div class="p-label">Criado por</div>
      <div class="p-value">{d.get('criado_por', '—')}</div>
    </div>
    <div class="p-field">
      <div class="p-label">Atualizado em</div>
      <div class="p-value mono">{d.get('atualizado_em', '—')}</div>
    </div>
    <div class="p-field">
      <div class="p-label">Histórico de Status</div>
      <div class="p-tl">
        <div class="p-tl-dot"></div>
        <span>{status_anterior}</span>
        <span>→</span>
        <div class="p-tl-dot p-tl-dot-green"></div>
        <span style="color:#059669;font-weight:600">{status}</span>
      </div>
    </div>
  </div>
</div>

<div class="desc-box">
  <div class="desc-title">Descrição</div>
  <div class="desc-text">{desc_html}</div>
</div>

<div class="grid-2">
  <div class="card">
    <div class="card-header">Informações Adicionais – Contato</div>
    <div class="card-body">
      <div class="p-field">
        <div class="p-label">Contato do solicitante</div>
        <div class="p-value">{d.get('tipo_contato', '—')}</div>
      </div>
      <div class="p-field">
        <div class="p-label">Telefone / Ramal / E-mail</div>
        <div class="p-value mono">{d.get('contato', '—')}</div>
      </div>
      <div class="p-field">
        <div class="p-label">Direcionamento</div>
        <div class="p-value">{d.get('direcionamento', '—')}</div>
      </div>
      <div class="p-field">
        <div class="p-label">Identificação do item para reparo</div>
        <div class="p-value">{d.get('item_reparo', '—')}</div>
      </div>
      {desc_equip_row}
    </div>
  </div>

  <div class="card">
    <div class="card-header">Localização</div>
    <div class="card-body">
      <div class="p-field">
        <div class="p-label">Complexo</div>
        <div class="p-value">{d.get('complexo', '—')}</div>
      </div>
      <div class="p-field">
        <div class="p-label">Hospital / Unidade</div>
        <div class="p-value">{d.get('hospital', '—')}</div>
      </div>
      <div class="p-field">
        <div class="p-label">Setor</div>
        <div class="p-value">{d.get('setor', '—')}</div>
      </div>
      <div class="p-field">
        <div class="p-label">Quarto / Sala / Corredor</div>
        <div class="p-value">{d.get('quarto', '—')}</div>
      </div>
    </div>
  </div>
</div>

<div class="footer">
  <div>Sistema: <strong>IAMSPE – Gestão de Chamados</strong></div>
  <div>Impresso em: <strong>{hoje}</strong></div>
  <div>Caso <strong>#{caso}</strong> &nbsp;|&nbsp; Status: <strong>{status}</strong></div>
</div>

</body>
</html>"""


# ══════════════════════════════════════════════════════════════════
#  3. GERAÇÃO DE PDF
# ══════════════════════════════════════════════════════════════════

def gerar_pdf(html: str, caminho_saida: Path) -> None:
    """Converte HTML em PDF usando Chrome ou Edge (headless)."""
    import subprocess
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".html", delete=False, mode="w", encoding="utf-8") as tmp:
        tmp.write(html)
        tmp_path = Path(tmp.name)

    candidatos = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]

    browser = None
    for c in candidatos:
        if Path(c).exists():
            browser = c
            break

    if not browser:
        print("❌  Chrome ou Edge não encontrado nos caminhos padrão.")
        tmp_path.unlink(missing_ok=True)
        sys.exit(1)

    try:
        subprocess.run([
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--print-to-pdf={caminho_saida}",
            "--print-to-pdf-no-header",
            str(tmp_path),
        ], check=True, capture_output=True)
    finally:
        tmp_path.unlink(missing_ok=True)


# ══════════════════════════════════════════════════════════════════
#  4. MAIN
# ══════════════════════════════════════════════════════════════════

def main():
    args = sys.argv[1:]
    gerar_como_pdf = "--pdf" in args
    args = [a for a in args if a != "--pdf"]

    if not args:
        print(__doc__)
        print("❌  Erro: informe o caminho da imagem.")
        print("   Exemplo: python Ordem_para_PDF_Gemini.py Ordem.jpg")
        sys.exit(1)

    caminho = args[0]
    if not os.path.isfile(caminho):
        print(f"❌  Arquivo não encontrado: {caminho}")
        sys.exit(1)

    ext = Path(caminho).suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        print(f"❌  Formato não suportado: {ext}. Use JPG, PNG ou WEBP.")
        sys.exit(1)

    if not GEMINI_API_KEY or GEMINI_API_KEY == "SUA_CHAVE_AQUI":
        print(f"Arquivo de chave esperado: {ENV_FILE}")
        print("❌  Configure sua chave GRATUITA da API Gemini:")
        print("    1. Acesse https://aistudio.google.com")
        print("    2. Clique em 'Get API Key' → 'Create API key'")
        print("    • Edite a variável GEMINI_API_KEY no início do script, OU")
        print("    • set GEMINI_API_KEY=AIza...   (Windows)")
        print("    • export GEMINI_API_KEY=AIza...  (Linux/Mac)")
        sys.exit(1)

    print("\n" + "═" * 58)
    print("   Compactador de Ordem de Serviço IAMSPE  [Gemini]")
    print("═" * 58)

    try:
        dados = extrair_dados_da_imagem(caminho)
    except requests.HTTPError as e:
        # Erro HTTP nao recuperavel (ex: 401 chave invalida, 403 sem permissao)
        print(f"[ERRO] Falha na API Gemini: HTTP {e.response.status_code}")
        print(f"       Detalhe: {e.response.text[:300]}")
        raise  # propaga para __main__ mostrar popup
    except RuntimeError as e:
        # Todos os modelos e tentativas esgotados (pode ser rate limit ou outro)
        print(f"[ERRO] {e}")
        if "RATE_LIMIT" not in str(e):
            print("       Verifique sua conexao com a internet e tente novamente em alguns minutos.")
        raise  # propaga para __main__ mostrar popup
    except Exception as e:
        print(f"[ERRO] Inesperado: {e}")
        raise  # propaga para __main__ mostrar popup

    print("Gerando layout compacto...")
    html = gerar_html(dados)

    caso = dados.get("caso", "sem_numero")
    pasta = Path(caminho).parent

    if gerar_como_pdf:
        saida = pasta / f"ordem_compacta_{caso}.pdf"
        print("📄  Convertendo para PDF...")
        gerar_pdf(html, saida)
        print(f"\n✅  PDF gerado com sucesso!\n   📄  {saida.resolve()}")
    else:
        saida = pasta / f"ordem_compacta_{caso}.html"
        saida.write_text(html, encoding="utf-8")
        print(f"\n✅  HTML gerado com sucesso!\n   📄  {saida.resolve()}")
        print("\n💡  Abra no navegador e use Ctrl+P para imprimir.")
        print("💡  Para gerar PDF direto: python Ordem_para_PDF_Gemini.py Ordem.jpg --pdf")

    print("═" * 58 + "\n")


if __name__ == "__main__":
    import tkinter as tk
    from tkinter import filedialog, messagebox

    root = tk.Tk()
    root.withdraw()  # esconde a janela principal
    root.attributes("-topmost", True)  # janela aparece na frente

    caminho_escolhido = filedialog.askopenfilename(
        title="Selecione a imagem da Ordem de Serviço",
        filetypes=[("Imagens", "*.jpg *.jpeg *.png *.webp")],
    )

    if not caminho_escolhido:
        print("❌  Nenhuma imagem selecionada. Encerrando.")
        sys.exit(0)

    sys.argv = ["script", caminho_escolhido, "--pdf"]

    try:
        main()
        # Notifica o usuário com sucesso
        caso_num = Path(caminho_escolhido).stem
        saida = Path(caminho_escolhido).parent
        messagebox.showinfo(
            "✅ Concluído",
            f"Arquivo gerado com sucesso!\n\nPasta: {saida}",
        )
    except SystemExit as e:
        if e.code and e.code != 0:
            messagebox.showerror(
                "Erro",
                f"O programa encerrou com código {e.code}.\n\nVerifique:\n• Arquivo chave_api_key.env na mesma pasta do .exe\n• Conexão com a internet",
            )
    except Exception as e:
        import traceback
        erro_detalhado = traceback.format_exc()
        print(f"[ERRO INESPERADO] {erro_detalhado}")
        msg_erro = str(e).replace("RATE_LIMIT: ", "")
        titulo_erro = "⚠️ Limite de Requisições Atingido" if "RATE_LIMIT" in str(e) else "Erro"
        messagebox.showerror(titulo_erro, msg_erro)
