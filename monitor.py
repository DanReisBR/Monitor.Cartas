import html
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://www.copagloja.com.br/pokemon/30-anos"
ESTADO = Path("estado.txt")
VALOR_INICIAL = 15


def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resposta:
        return resposta.read().decode("utf-8", errors="replace")


def contar_produtos():
    texto = html.unescape(re.sub(r"<[^>]+>", " ", baixar(URL)))
    achado = re.search(r"Produtos\s+encontrados:\s*(\d+)", texto)
    if not achado:
        sys.exit("Contagem não encontrada: a página pode ter mudado ou bloqueado o acesso.")
    return int(achado.group(1))


def avisar(mensagem):
    dados = urllib.parse.urlencode({
        "chat_id": os.environ["TELEGRAM_CHAT_ID"],
        "text": mensagem,
    }).encode()
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    with urllib.request.urlopen(url, data=dados, timeout=30) as resposta:
        print("Aviso enviado:", resposta.status)


anterior = int(ESTADO.read_text()) if ESTADO.exists() else VALOR_INICIAL
atual = contar_produtos()
print(f"Anterior: {anterior} | Atual: {atual}")

if os.environ.get("TESTE") == "true":
    avisar(f"Teste do monitor: {atual} produtos agora. {URL}")

if atual != anterior:
    avisar(f"Copag 30 Anos: os produtos mudaram de {anterior} para {atual}. {URL}")

ESTADO.write_text(str(atual))
