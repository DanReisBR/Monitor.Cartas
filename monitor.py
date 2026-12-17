import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

SITE = "https://www.copagloja.com.br"
URL = SITE + "/pokemon/30-anos"
ESTADO = Path("produtos.json")


def baixar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resposta:
        return resposta.read().decode("utf-8", errors="replace")


class LeitorProdutos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.produtos = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        link = attrs.get("href") or ""
        if tag == "a" and link.endswith("/p") and attrs.get("title"):
            self.produtos[urllib.parse.urljoin(SITE, link)] = attrs["title"].strip()


def listar_produtos():
    pagina = baixar(URL)
    texto = html.unescape(re.sub(r"<[^>]+>", " ", pagina))
    total = re.search(r"Produtos\s+encontrados:\s*(\d+)", texto)
    busca = re.search(r"""/buscapagina\?[^'"]*PageNumber=""", pagina)
    if not total or not busca:
        sys.exit("A página mudou ou bloqueou o acesso: total ou paginação não encontrados.")

    base = SITE + urllib.parse.quote(html.unescape(busca.group()), safe="/?&=%:,+")
    produtos = {}
    for numero in range(1, 21):
        leitor = LeitorProdutos()
        leitor.feed(baixar(base + str(numero)))
        if not set(leitor.produtos) - set(produtos):
            break
        produtos.update(leitor.produtos)

    if len(produtos) != int(total.group(1)):
        sys.exit(f"Lista incompleta: li {len(produtos)} de {total.group(1)} produtos.")
    return produtos


def avisar(mensagem):
    dados = urllib.parse.urlencode({
        "chat_id": os.environ["TELEGRAM_CHAT_ID"],
        "text": mensagem,
    }).encode()
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    with urllib.request.urlopen(url, data=dados, timeout=30) as resposta:
        print("Aviso enviado:", resposta.status)

def formatar(titulo, produtos):
    itens = [f"• {nome}\n{link}" for link, nome in sorted(produtos.items(), key=lambda p: p[1])]
    return [titulo] + itens


def enviar(blocos):
    mensagem = ""
    for bloco in blocos:
        if mensagem and len(mensagem) + len(bloco) > 3500:
            avisar(mensagem)
            mensagem = ""
        mensagem += bloco + "\n\n"
    avisar(mensagem)


atual = listar_produtos()
anterior = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else None
print(f"Produtos lidos: {len(atual)}")

if anterior is None or os.environ.get("TESTE") == "true":
    enviar(formatar(f"Monitor ativo: {len(atual)} produtos", atual))

if anterior is not None:
    novos = {k: v for k, v in atual.items() if k not in anterior}
    sumiram = {k: v for k, v in anterior.items() if k not in atual}
    blocos = []
    if novos:
        blocos += formatar(f"🟢 Surgiram ({len(novos)}):", novos)
    if sumiram:
        blocos += formatar(f"🔴 Sumiram ({len(sumiram)}):", sumiram)
    if blocos:
        enviar(blocos + [f"Total agora: {len(atual)}"])

ESTADO.write_text(json.dumps(atual, ensure_ascii=False, indent=2), encoding="utf-8")
