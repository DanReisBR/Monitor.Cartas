import html
import json
import os
import re
import sys
import time
import urllib.error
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


FOTOS = {}


class LeitorProdutos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.produtos = {}
        self.link = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            link = attrs.get("href") or ""
            self.link = None
            if link.endswith("/p") and attrs.get("title"):
                self.link = urllib.parse.urljoin(SITE, link)
                self.produtos[self.link] = attrs["title"].strip()
        elif tag == "img" and self.link and attrs.get("src"):
            FOTOS[self.link] = urllib.parse.urljoin(SITE, attrs["src"])

    def handle_endtag(self, tag):
        if tag == "a":
            self.link = None


def sem_minilatas(produtos):
    return {link: nome for link, nome in produtos.items() if "minilata" not in nome.lower()}


def listar_produtos():
    pagina = baixar(URL)
    texto = html.unescape(re.sub(r"<[^>]+>", " ", pagina))
    total = re.search(r"Produtos\s+encontrados:\s*(\d+)", texto)
    busca = re.search(r"""/buscapagina\?[^'"]*PageNumber=""", pagina)
    if not total or not busca:
        sys.exit("A página mudou ou bloqueou o acesso: total ou paginação não encontrados.")

    base = SITE + urllib.parse.quote(html.unescape(busca.group()), safe="/?&=%:,+")
    por_pagina = re.search(r"PS=(\d+)", busca.group())
    por_pagina = int(por_pagina.group(1)) if por_pagina else 12
    esperadas = -(-int(total.group(1)) // por_pagina)

    produtos = {}
    paginas = 0
    for numero in range(1, 21):
        leitor = LeitorProdutos()
        leitor.feed(baixar(base + str(numero)))
        if not set(leitor.produtos) - set(produtos):
            break
        produtos.update(leitor.produtos)
        paginas += 1

    if paginas < esperadas:
        sys.exit(f"Lista incompleta: só {paginas} de {esperadas} páginas carregaram.")
    if len(produtos) != int(total.group(1)):
        print(f"AVISO: o site diz {total.group(1)} produtos, mas a lista tem {len(produtos)}.")
        for link, nome in produtos.items():
            print(" -", nome, link)
    return sem_minilatas(produtos)


def telegram(metodo, campos):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/{metodo}"
    campos["chat_id"] = os.environ["TELEGRAM_CHAT_ID"]
    dados = urllib.parse.urlencode(campos).encode()
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(url, data=dados, timeout=30) as resposta:
                print("Aviso enviado:", resposta.status)
            break
        except urllib.error.HTTPError as erro:
            if erro.code != 429 or tentativa == 2:
                raise
            time.sleep(30)
    time.sleep(1.5)


def avisar(mensagem):
    telegram("sendMessage", {"text": mensagem})


def enviar(titulo, produtos):
    avisar(titulo)
    for link, nome in sorted(produtos.items(), key=lambda p: p[1]):
        legenda = f"{nome}\n{link}"
        if link in FOTOS:
            try:
                telegram("sendPhoto", {"photo": FOTOS[link], "caption": legenda})
                continue
            except urllib.error.HTTPError as erro:
                print("Foto recusada:", erro.code)
        avisar(legenda)


atual = listar_produtos()
anterior = None
if ESTADO.exists():
    salvo = json.loads(ESTADO.read_text(encoding="utf-8"))
    for link, valor in salvo.items():
        if isinstance(valor, dict):
            salvo[link] = valor["nome"]
            if valor.get("foto"):
                FOTOS.setdefault(link, valor["foto"])
    anterior = sem_minilatas(salvo)
print(f"Produtos lidos: {len(atual)}")

if anterior is None or os.environ.get("TESTE") == "true":
    enviar(f"Monitor ativo: {len(atual)} produtos", atual)

if anterior is not None:
    novos = {k: v for k, v in atual.items() if k not in anterior}
    sumiram = {k: v for k, v in anterior.items() if k not in atual}
    if novos:
        enviar(f"🟢 Surgiram ({len(novos)}):", novos)
    if sumiram:
        enviar(f"🔴 Sumiram ({len(sumiram)}):", sumiram)

novo_estado = {link: {"nome": nome, "foto": FOTOS.get(link)} for link, nome in atual.items()}
ESTADO.write_text(json.dumps(novo_estado, ensure_ascii=False, indent=2), encoding="utf-8")
