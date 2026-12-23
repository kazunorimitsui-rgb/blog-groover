#!/usr/bin/env python3
"""Gera o Blog da Groover (site estático) a partir de conteudo/*.md.

Uso:
  python3 build.py            -> gera docs/ só com artigos status: publicado (é o que vai ao ar)
  python3 build.py --preview  -> gera preview/ com todos os artigos, inclusive rascunhos (não vai ao ar)

Cada artigo é um .md com cabeçalho YAML:
  titulo, slug, descricao, assunto, status (rascunho|revisao|publicado; revisao vai ao ar com noindex, fora do sitemap), atualizado (AAAA-MM-DD),
  resposta_curta, capa {arquivo, alt, legenda}, faq [{p, r}], fontes [{titulo, url}]
"""
import datetime, html, json, pathlib, re, shutil, sys, urllib.parse

import markdown
import yaml

RAIZ = pathlib.Path(__file__).parent
BASE = "https://blog.groover.com.br"
LOJA = "https://www.groover.com.br"
NOME = "Blog da Groover"
EMPRESA = "Groover Instrumentos Musicais"
AUTOR = "Kazu"
WHATSAPP = "5511983210189"

FONTES = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
          '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
          '<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@500;600;700'
          '&family=Open+Sans:ital,wght@0,400;0,600;1,400&display=swap" rel="stylesheet">')

# Páginas de assunto (hubs), na ordem do menu. "ordem" = sequência de leitura (os demais artigos entram depois).
ASSUNTOS = [
    {"nome": "Guitarra", "slug": "guitarra", "img": "formato-strato-giannini-g101.jpg",
     "intro": "Da primeira guitarra à regulagem: siga os guias na ordem ou vá direto ao assunto.",
     "trilha": True,
     "ordem": ["guitarra-para-iniciante", "o-que-comprar-com-a-primeira-guitarra", "formatos-de-guitarra",
               "captador-single-coil-humbucker-p90", "ponte-fixa-tremolo-floyd-rose",
               "corda-de-guitarra-09-ou-010", "regulagem-da-guitarra"]},
    {"nome": "Violão de nylon", "slug": "violao-de-nylon", "img": "blog-04-tonerite-instalado-horizontal.jpg",
     "intro": "Como escolher, madeiras, cordas, captação e cuidados com o violão de nylon.",
     "ordem": ["primeiro-violao-nylon-ou-aco", "violao-barato-ou-caro", "tampo-de-spruce-ou-cedro",
               "jacaranda-da-bahia-no-violao", "cordas-de-violao-de-nylon", "captador-de-violao",
               "violao-de-nylon-com-cutaway", "violao-de-nylon-flat", "violao-para-crianca",
               "violao-canhoto", "cuidados-com-o-violao", "o-violao-abre-com-o-tempo", "pestana-e-rastilho-de-osso"]},
    {"nome": "Violão de aço", "slug": "violao-de-aco", "img": "assunto-violao-aco-giannini-drc.jpg", "intro": "Tampo, leque, cordas e como escolher o violão de aço."},
    {"nome": "Baixo", "slug": "baixo", "img": "assunto-baixo-tagima-tw66.jpg", "intro": "Primeiro baixo, modelos, ativo ou passivo, cordas e amplificador."},
    {"nome": "Microfones", "slug": "microfones", "img": "assunto-microfone-santo-angelo-sas100.jpg", "intro": "Com fio, sem fio, lapela e headset: o que muda e qual escolher."},
    {"nome": "Viola caipira", "slug": "viola-caipira", "img": "assunto-viola-rozini-rv217.jpg", "intro": "História, afinações e como escolher a viola caipira."},
    {"nome": "Cavaquinho", "slug": "cavaquinho", "img": "assunto-cavaquinho-rozini-rc17.jpg", "intro": "História do cavaquinho e como escolher o seu."},
    {"nome": "Groover", "slug": "a-groover", "menu": "Como regulamos",
     "intro": "Como a Groover inspeciona e regula cada instrumento antes do envio."},
]
COMECE = ["guitarra-para-iniciante", "primeiro-violao-nylon-ou-aco", "como-inspecionamos-e-regulamos"]
HEROI_IMG = "blog-05-cg2-cg1-horizontal.jpg"

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]


def data_br(d):
    if isinstance(d, str):
        d = datetime.date.fromisoformat(d)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def e(t):
    return html.escape(str(t or ""), quote=True)


def imagem_de(a):
    """Capa do artigo: campo capa, senão a primeira imagem do corpo."""
    capa = a.get("capa") or {}
    if capa.get("arquivo"):
        return capa["arquivo"]
    if a.get("miniatura"):
        return a["miniatura"]
    m = re.search(r"/assets/img/([^\"')\s]+\.(?:jpg|jpeg|png|webp))", a["corpo"])
    return m.group(1) if m else None


def minutos(a):
    n = len(re.sub(r"<[^>]+>", " ", a["corpo"]).split())
    return max(1, round(n / 200))


def hub_de(assunto):
    for h in ASSUNTOS:
        if h["nome"] == assunto:
            return h
    return None


def artigos_do_hub(h, arts):
    lista = [a for a in arts if a["assunto"] == h["nome"]]
    ordem = h.get("ordem") or []
    pos = {slug: i for i, slug in enumerate(ordem)}
    return sorted(lista, key=lambda a: (pos.get(a["slug"], 999), a["titulo"]))


def cartao(a, classe="cartao"):
    h = hub_de(a["assunto"])
    img = imagem_de(a) or (h or {}).get("img")
    foto = (f'<img src="/assets/img/{e(img)}" alt="" loading="lazy">' if img
            else f'<span class="sem-foto">{e(a["assunto"])}</span>')
    rev = '<span class="rev">em revisão</span>' if a["status"] != "publicado" else ""
    return (f'<a class="{classe}" href="/{a["slug"]}/"><span class="foto">{foto}</span>'
            f'<span class="txt"><span class="rotulo">{e(a["assunto"])} · {minutos(a)} min</span>'
            f'<strong>{e(a["titulo"])}</strong>{rev}</span></a>')


def ler_artigos():
    arts = []
    for arq in sorted((RAIZ / "conteudo").glob("*.md")):
        txt = arq.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", txt, re.S)
        if not m:
            sys.exit(f"{arq.name}: falta o cabeçalho YAML")
        meta = yaml.safe_load(m.group(1))
        meta["corpo"] = m.group(2)
        meta.setdefault("status", "rascunho")
        for campo in ("titulo", "slug", "descricao", "assunto", "atualizado"):
            if not meta.get(campo):
                sys.exit(f"{arq.name}: falta o campo {campo}")
        arts.append(meta)
    return arts


GA_ID = "G-E9ZVEFV2YX"  # mesmo fluxo da loja: blog e loja compartilham o cookie de groover.com.br
GA = """<script async src="https://www.googletagmanager.com/gtag/js?id=GA_ID"></script>
<script>
window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}
var _int=false;try{var _q=location.search;if(_q.indexOf('interno=1')>-1)localStorage.setItem('groover_interno','1');if(_q.indexOf('interno=0')>-1)localStorage.removeItem('groover_interno');_int=localStorage.getItem('groover_interno')==='1';}catch(e){}
gtag('js',new Date());gtag('config','GA_ID',_int?{content_group:'blog-interno',traffic_type:'internal'}:{content_group:'blog'});
document.addEventListener('click',function(ev){var a=ev.target.closest&&ev.target.closest('a');if(!a)return;var h=a.href||'';
if(h.indexOf('wa.me/')>-1){gtag('event','blog_clique_whatsapp',{artigo:document.title});}
else if(h.indexOf('groover.com.br')>-1&&h.indexOf('blog.groover.com.br')<0){gtag('event','blog_clique_loja',{artigo:document.title,destino:h});}
});
</script>""".replace("GA_ID", GA_ID)


MENU = ""


def pagina(titulo, descricao, url, corpo, jsonld=None, imagem=None, tipo="article", noindex=False):
    og_img = f"{BASE}/assets/img/{imagem}" if imagem else f"{BASE}/assets/img/logo-groover.png"
    ld = ""
    if jsonld:
        ld = '<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False) + "</script>"
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
{GA}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titulo)}</title>
<meta name="description" content="{e(descricao)}">
<link rel="canonical" href="{e(url)}">
{'<meta name="robots" content="noindex">' if noindex else ''}
<meta property="og:type" content="{tipo}">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(descricao)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(og_img)}">
<meta property="og:site_name" content="{NOME}">
<meta property="og:locale" content="pt_BR">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/assets/img/favicon.png">
{FONTES}
<link rel="stylesheet" href="/assets/style.css">
{ld}
<script src="/assets/busca.js" defer></script>
</head>
<body>
<header class="topo"><div class="dentro">
  <a class="logo" href="/"><img src="/assets/img/logo-groover.png" alt="Groover" width="115" height="32"><span>Blog</span></a>
  <div class="busca"><input id="busca-campo" type="search" placeholder="Buscar no blog" aria-label="Buscar no blog" autocomplete="off"><div id="busca-resultados" class="busca-resultados" hidden></div></div>
  <a class="botao" href="{LOJA}">Ir para a loja</a>
</div>
<nav class="menu" aria-label="Assuntos"><div class="dentro">{MENU}</div></nav>
</header>
{corpo}
<footer class="rodape"><div class="dentro">
  <span>{EMPRESA} · o prazer de tocar</span>
  <span><a href="{LOJA}">groover.com.br</a> · instrumentos inspecionados e regulados antes do envio</span>
</div></footer>
</body>
</html>
"""


def html_artigo(a, todos):
    url = f"{BASE}/{a['slug']}/"
    md = markdown.Markdown(extensions=["tables", "attr_list", "md_in_html", "toc"])
    corpo_html = md.convert(a["corpo"])
    secoes = [(t["id"], t["name"]) for t in md.toc_tokens if t["level"] == 2]
    capa = a.get("capa") or {}
    capa_html = ""
    if capa.get("arquivo"):
        leg = f"<figcaption>{e(capa.get('legenda'))}</figcaption>" if capa.get("legenda") else ""
        capa_html = (f'<figure class="capa"><img src="/assets/img/{e(capa["arquivo"])}" '
                     f'alt="{e(capa.get("alt"))}">{leg}</figure>')
    resposta = (f'<div class="resposta"><span class="rotulo">Resposta curta</span><p>{e(a["resposta_curta"])}</p></div>'
                if a.get("resposta_curta") else "")
    faq = a.get("faq") or []
    faq_html = ""
    if faq:
        itens = "".join(f"<details><summary>{e(q['p'])}</summary><p>{e(q['r'])}</p></details>" for q in faq)
        faq_html = f'<section class="faq" id="perguntas-frequentes"><h2>Perguntas frequentes</h2>{itens}</section>'
        secoes.append(("perguntas-frequentes", "Perguntas frequentes"))
    fontes = a.get("fontes") or []
    fontes_html = ""
    if fontes:
        lis = "".join((f'<li><a href="{e(f["url"])}" target="_blank" rel="noopener nofollow">{e(f["titulo"])}</a></li>' if f.get("url") else f'<li>{e(f["titulo"])}</li>') for f in fontes)
        fontes_html = f'<section class="fontes"><h2>Fontes</h2><ul>{lis}</ul></section>'

    hub = hub_de(a["assunto"])
    serie = artigos_do_hub(hub, todos) if hub else [a]
    i = next((k for k, x in enumerate(serie) if x["slug"] == a["slug"]), 0)
    ant = serie[i - 1] if i > 0 else None
    prox = serie[i + 1] if i + 1 < len(serie) else None
    nav_serie = ""
    if ant or prox:
        nav_serie = '<nav class="serie-nav" aria-label="Próximo e anterior">'
        nav_serie += (f'<a href="/{ant["slug"]}/"><span>Anterior</span><strong>{e(ant["titulo"])}</strong></a>' if ant else "<span></span>")
        nav_serie += (f'<a class="prox" href="/{prox["slug"]}/"><span>Próximo</span><strong>{e(prox["titulo"])}</strong></a>' if prox else "")
        nav_serie += "</nav>"
    trilha_extra = ""
    if hub and hub.get("trilha") and a["slug"] in (hub.get("ordem") or []):
        trilha_extra = f' › <span>passo {hub["ordem"].index(a["slug"]) + 1} de {len(hub["ordem"])}</span>'
    trilha = f'<a href="/">Blog</a> › ' + (f'<a href="/{hub["slug"]}/">{e(hub["nome"])}</a>' if hub else e(a["assunto"])) + trilha_extra

    indice = ""
    if len(secoes) >= 3:
        indice = ('<div class="lateral-bloco"><strong class="rotulo">Neste artigo</strong>'
                  + "".join(f'<a href="#{e(i_)}">{e(n)}</a>' for i_, n in secoes) + "</div>")
    lista_hub = ""
    if hub and len(serie) > 1:
        itens = []
        for k, x in enumerate(serie[:12]):
            atual = ' class="atual"' if x["slug"] == a["slug"] else ""
            num = f"{k + 1} " if hub.get("trilha") and x["slug"] in (hub.get("ordem") or []) else ""
            itens.append(f'<a href="/{x["slug"]}/"{atual}>{num}{e(x["titulo"])}</a>')
        lista_hub = (f'<div class="lateral-bloco"><a class="rotulo" href="/{hub["slug"]}/">{e(hub["nome"])}</a>'
                     + "".join(itens) + "</div>")
    wa = f'https://wa.me/{WHATSAPP}?text={urllib.parse.quote("Olá! Li o artigo " + chr(34) + a["titulo"] + chr(34) + " no blog da Groover e tenho uma dúvida: ")}'

    corpo = f"""<div class="art-topo">
<div class="trilha">{trilha}</div>
<h1>{e(a['titulo'])}</h1>
<div class="meta">Por {AUTOR}, da Groover · Atualizado em {data_br(a['atualizado'])} · {minutos(a)} min de leitura{' <span class="rev">· em revisão</span>' if a['status'] != 'publicado' else ''}</div>
</div>
<div class="art-grade">
<main class="art-texto">
{capa_html}
{resposta}
<article>{corpo_html}</article>
{faq_html}
<div class="autor"><strong>{AUTOR}, fundador da Groover</strong><p>Todo instrumento de corda que sai da Groover passa por inspeção e regulagem na nossa bancada. É dessa rotina que saem os guias do blog.</p></div>
{nav_serie}
<div class="loja-cta"><h2>Instrumento pronto para tocar</h2><p>Na Groover, cada violão, guitarra e baixo é inspecionado e regulado antes de sair.</p><a class="botao" href="{LOJA}">Conhecer a loja</a></div>
{fontes_html}
</main>
<aside class="lateral">
{indice}
{lista_hub}
<div class="lateral-bloco duvida"><strong>Ficou com dúvida?</strong><p>Fale com quem regula os instrumentos antes do envio.</p><a class="botao botao-wa" href="{wa}">Chamar no WhatsApp</a></div>
</aside>
</div>"""

    org = {"@type": "Organization", "name": EMPRESA, "url": LOJA,
           "logo": f"{BASE}/assets/img/logo-groover.png"}
    img = imagem_de(a)
    migalhas = [{"@type": "ListItem", "position": 1, "name": NOME, "item": BASE + "/"}]
    if hub:
        migalhas.append({"@type": "ListItem", "position": 2, "name": hub["nome"], "item": f"{BASE}/{hub['slug']}/"})
    migalhas.append({"@type": "ListItem", "position": len(migalhas) + 1, "name": a["titulo"], "item": url})
    grafo = [
        {"@type": "Article", "headline": a["titulo"], "description": a["descricao"],
         "inLanguage": "pt-BR", "mainEntityOfPage": url,
         "dateModified": str(a["atualizado"]), "datePublished": str(a.get("publicado_em", a["atualizado"])),
         "author": {"@type": "Person", "name": AUTOR, "worksFor": org},
         "publisher": org,
         **({"image": f"{BASE}/assets/img/{img}"} if img else {})},
        {"@type": "BreadcrumbList", "itemListElement": migalhas},
    ]
    if faq:
        grafo.append({"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q["p"],
             "acceptedAnswer": {"@type": "Answer", "text": q["r"]}} for q in faq]})
    return pagina(f"{a['titulo']} | {NOME}", a["descricao"], url, corpo,
                  {"@context": "https://schema.org", "@graph": grafo}, img, noindex=a["status"] != "publicado")


def html_hub(h, arts):
    lista = artigos_do_hub(h, arts)
    ordem = h.get("ordem") or []
    itens = ""
    for a in lista:
        n = f'<span class="num">{ordem.index(a["slug"]) + 1}</span>' if h.get("trilha") and a["slug"] in ordem else ""
        itens += cartao(a, "cartao linha").replace('<span class="txt">', f'{n}<span class="txt">', 1) if n else cartao(a, "cartao linha")
    corpo = f"""<section class="hub-topo"><div class="dentro">
<div class="trilha"><a href="/">Blog</a> › {e(h['nome'])}</div>
<h1>{e(h['nome'])}</h1><p>{e(h['intro'])}</p>
<span class="rotulo">{len(lista)} guia{'s' if len(lista) != 1 else ''}</span>
</div></section>
<main class="largo"><div class="grade-linhas">{itens}</div></main>"""
    url = f"{BASE}/{h['slug']}/"
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{h['nome']} | {NOME}", "url": url,
          "inLanguage": "pt-BR", "hasPart": [{"@type": "Article", "headline": a["titulo"], "url": f"{BASE}/{a['slug']}/"} for a in lista]}
    return pagina(f"{h['nome']}: guias da Groover | {NOME}", h["intro"], url, corpo, ld,
                  h.get("img") or next((imagem_de(a) for a in lista if imagem_de(a)), None), tipo="website")


def html_indice(arts):
    por_slug = {a["slug"]: a for a in arts}
    blocos = ""
    tiles = ""
    for h in ASSUNTOS:
        lista = artigos_do_hub(h, arts)
        if not lista or h["slug"] == "a-groover":
            continue
        img = h.get("img") or next((imagem_de(a) for a in lista if imagem_de(a)), None)
        foto = f'<img src="/assets/img/{e(img)}" alt="" loading="lazy">' if img else f'<span class="sem-foto">{e(h["nome"])}</span>'
        tiles += (f'<a class="tile" href="/{h["slug"]}/"><span class="foto">{foto}</span>'
                  f'<span class="tile-nome">{e(h["nome"])} <small>{len(lista)} guia{"s" if len(lista) != 1 else ""}</small></span></a>')
    if tiles:
        blocos += f'<section><h2>Escolha o seu instrumento</h2><div class="grade-tiles">{tiles}</div></section>'
    comece = [por_slug[s] for s in COMECE if s in por_slug]
    if comece:
        blocos += ('<section id="comece"><h2>Comece por aqui</h2><p class="sub">Os guias para quem vai comprar o primeiro instrumento.</p>'
                   f'<div class="grade-destaques">{"".join(cartao(a, "cartao destaque") for a in comece)}</div></section>')
    for h in ASSUNTOS:
        if h.get("trilha"):
            passos = [por_slug[s] for s in h["ordem"] if s in por_slug]
            if passos:
                lis = "".join(f'<li><a href="/{a["slug"]}/"><span>{k + 1}</span>{e(a["titulo"].split(":")[0])}</a></li>' for k, a in enumerate(passos))
                blocos += (f'<section class="trilha-guia"><div><span class="rotulo">Guia completo</span><h2>{e(h["nome"])}, do zero à regulagem</h2>'
                           f'<p>{len(passos)} guias em ordem de leitura. Comece no primeiro e siga a trilha.</p></div><ol>{lis}</ol></section>')
    recentes = sorted(arts, key=lambda x: str(x["atualizado"]), reverse=True)[:6]
    if recentes:
        blocos += f'<section><h2>Mais recentes</h2><div class="grade-linhas">{"".join(cartao(a, "cartao linha") for a in recentes)}</div></section>'
    blocos += ('<section class="quem"><span class="rotulo">Quem escreve</span><h2>Kazu, fundador da Groover</h2>'
               '<p>Todo instrumento de corda que sai da Groover passa por inspeção e regulagem na nossa bancada. É dessa rotina que saem os guias do blog.</p>'
               f'<a href="{LOJA}">Conheça a Groover</a></section>')
    regula = por_slug.get("como-inspecionamos-e-regulamos")
    corpo = f"""<section class="heroi"><div class="dentro">
<div class="heroi-txt">
<span class="rotulo">Blog da Groover</span>
<h1>Guia prático de quem inspeciona e regula instrumentos todos os dias</h1>
<p>Violão, guitarra, baixo, viola, cavaquinho e microfones. Respostas diretas, com o que vemos na bancada.</p>
<div class="acoes"><a class="botao" href="#comece">Comece por aqui</a>{f'<a class="botao vazado" href="/{regula["slug"]}/">Como regulamos</a>' if regula else ''}</div>
</div>
<img src="/assets/img/{HEROI_IMG}" alt="Violões Carvalho Lutheria CG1 e CG2 lado a lado">
</div></section>
<main class="largo home">{blocos}</main>"""
    ld = {"@context": "https://schema.org", "@type": "Blog", "name": NOME, "url": BASE + "/",
          "inLanguage": "pt-BR", "publisher": {"@type": "Organization", "name": EMPRESA, "url": LOJA}}
    return pagina(f"{NOME} | Violão, guitarra, baixo e mais",
                  "Guia prático de violão, guitarra, baixo, viola, cavaquinho e microfones, de quem inspeciona e regula instrumentos todos os dias.",
                  BASE + "/", corpo, ld, HEROI_IMG, tipo="website")


def texto_puro(md):
    t = re.sub(r"<[^>]+>", " ", md)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"[#*_>|`-]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def indice_busca(a):
    """Entrada do índice de busca (busca.json) usado por assets/busca.js."""
    titulos = re.findall(r"^#{2,3}\s+(.+)$", a["corpo"], re.M)
    faq = " ".join(f.get("p", "") for f in (a.get("faq") or []))
    return {"t": a["titulo"], "s": a["slug"], "a": a["assunto"], "d": a["descricao"],
            "r": a.get("resposta_curta") or "", "h": " ".join(titulos) + " " + faq,
            "x": texto_puro(a["corpo"])[:6000]}


INDEXNOW_KEY = "3797904f0a922c56acf78ee78c767b9b"


def main():
    preview = "--preview" in sys.argv
    destino = RAIZ / ("preview" if preview else "docs")
    todos = ler_artigos()
    arts = todos if preview else [a for a in todos if a["status"] in ("publicado", "revisao")]

    # limpa páginas antigas, preserva assets e arquivos de configuração
    if destino.exists():
        for p in destino.iterdir():
            if p.is_dir() and p.name != "assets":
                shutil.rmtree(p)
    destino.mkdir(exist_ok=True)
    if preview:
        shutil.copytree(RAIZ / "docs" / "assets", destino / "assets", dirs_exist_ok=True)

    global MENU
    MENU = "".join(f'<a href="/{h["slug"]}/">{e(h.get("menu", h["nome"]))}</a>'
                   for h in ASSUNTOS if any(a["assunto"] == h["nome"] for a in arts))
    hubs = [h for h in ASSUNTOS if any(a["assunto"] == h["nome"] for a in arts)]
    for h in hubs:
        d = destino / h["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(html_hub(h, arts), encoding="utf-8")
    for a in arts:
        d = destino / a["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(html_artigo(a, arts), encoding="utf-8")
    (destino / "index.html").write_text(html_indice(arts), encoding="utf-8")
    # artigos.json: lido pelo Supabase (conhecimento.blog_artigo) para o CRM e as diretorias (Kazu, 22/12/2026)
    (destino / "artigos.json").write_text(json.dumps([{
        "slug": a["slug"], "titulo": a["titulo"], "url": f"{BASE}/{a['slug']}/", "assunto": a["assunto"],
        "status": a["status"], "atualizado": str(a.get("atualizado") or ""), "descricao": a["descricao"],
        "resposta_curta": a.get("resposta_curta") or "", "faq": a.get("faq") or [],
        "texto": texto_puro(a["corpo"])[:20000]} for a in arts], ensure_ascii=False), encoding="utf-8")
    (destino / "busca.json").write_text(json.dumps([indice_busca(a) for a in arts], ensure_ascii=False), encoding="utf-8")

    urls = ([BASE + "/"] + [f"{BASE}/{h['slug']}/" for h in hubs if any(a["assunto"] == h["nome"] and a["status"] == "publicado" for a in arts)]
            + [f"{BASE}/{a['slug']}/" for a in arts if a["status"] == "publicado"])
    mapa = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    (destino / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{mapa}</urlset>',
        encoding="utf-8")
    (destino / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    if not preview:
        (destino / "CNAME").write_text("blog.groover.com.br\n", encoding="utf-8")
        (destino / ".nojekyll").write_text("", encoding="utf-8")
        # IndexNow (Bing, Yandex etc.): chave pública de verificação, Kazu 22/12/2026
        (destino / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")
    print(f"{destino.name}: {len(arts)} artigo(s)")


if __name__ == "__main__":
    main()
