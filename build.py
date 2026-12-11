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

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]


def data_br(d):
    if isinstance(d, str):
        d = datetime.date.fromisoformat(d)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def e(t):
    return html.escape(str(t or ""), quote=True)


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
gtag('js',new Date());gtag('config','GA_ID',{content_group:'blog'});
document.addEventListener('click',function(ev){var a=ev.target.closest&&ev.target.closest('a');if(!a)return;var h=a.href||'';
if(h.indexOf('wa.me/')>-1){gtag('event','blog_clique_whatsapp',{artigo:document.title});}
else if(h.indexOf('groover.com.br')>-1&&h.indexOf('blog.groover.com.br')<0){gtag('event','blog_clique_loja',{artigo:document.title,destino:h});}
});
</script>""".replace("GA_ID", GA_ID)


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
</div></header>
{corpo}
<footer class="rodape">
  <img src="/assets/img/logo-groover.png" alt="Groover" width="86" height="24">
  <div>{EMPRESA} · O Prazer de Tocar</div>
  <div><a href="{LOJA}">groover.com.br</a> · instrumentos inspecionados e regulados antes do envio</div>
</footer>
</body>
</html>
"""


def html_artigo(a, todos):
    url = f"{BASE}/{a['slug']}/"
    md = markdown.Markdown(extensions=["tables", "attr_list", "md_in_html"])
    corpo_html = md.convert(a["corpo"])
    capa = a.get("capa") or {}
    capa_html = ""
    if capa.get("arquivo"):
        leg = f"<figcaption>{e(capa.get('legenda'))}</figcaption>" if capa.get("legenda") else ""
        capa_html = (f'<figure class="capa"><img src="/assets/img/{e(capa["arquivo"])}" '
                     f'alt="{e(capa.get("alt"))}">{leg}</figure>')
    resposta = f'<p class="resposta">{e(a["resposta_curta"])}</p>' if a.get("resposta_curta") else ""
    faq = a.get("faq") or []
    faq_html = ""
    if faq:
        itens = "".join(f"<details><summary>{e(q['p'])}</summary><p>{e(q['r'])}</p></details>" for q in faq)
        faq_html = f'<section class="faq"><h2>Perguntas frequentes</h2>{itens}</section>'
    fontes = a.get("fontes") or []
    fontes_html = ""
    if fontes:
        lis = "".join((f'<li><a href="{e(f["url"])}" target="_blank" rel="noopener nofollow">{e(f["titulo"])}</a></li>' if f.get("url") else f'<li>{e(f["titulo"])}</li>') for f in fontes)
        fontes_html = f'<section class="fontes"><h2>Fontes</h2><ul>{lis}</ul></section>'
    rel = [x for x in todos if x["assunto"] == a["assunto"] and x["slug"] != a["slug"]][:6]
    rel_html = ""
    if rel:
        lis = "".join(f'<li><a href="/{x["slug"]}/">{e(x["titulo"])}</a></li>' for x in rel)
        rel_html = f"<section><h2>Leia também</h2><ul>{lis}</ul></section>"

    corpo = f"""<main>
<div class="trilha"><a href="/">Blog</a> › {e(a['assunto'])}</div>
<h1>{e(a['titulo'])}</h1>
<div class="meta">Por {AUTOR}, da Groover · Atualizado em {data_br(a['atualizado'])}{' <span class="rev">· em revisão</span>' if a['status'] != 'publicado' else ''}</div>
{capa_html}
{resposta}
<article>{corpo_html}</article>
{faq_html}
{rel_html}
<div class="autor"><div><strong>{AUTOR}</strong> é fundador da Groover. Toda semana, a nossa bancada inspeciona e regula os instrumentos antes do envio; é dessa experiência que vêm os textos deste blog.</div></div>
<div class="duvida"><h2>Ficou com dúvida?</h2><p>Fale com a gente no WhatsApp. Respondemos quem está escolhendo instrumento, cordas ou acessórios.</p><a class="botao botao-wa" href="https://wa.me/{WHATSAPP}?text={urllib.parse.quote('Olá! Li o artigo "' + a['titulo'] + '" no blog da Groover e tenho uma dúvida: ')}">Chamar no WhatsApp</a></div>
<div class="loja-cta"><h2>Instrumento pronto para tocar</h2><p>Na Groover, cada violão, guitarra e baixo é inspecionado e regulado antes de sair.</p><a class="botao" href="{LOJA}">Conhecer a loja</a></div>
{fontes_html}
</main>"""

    org = {"@type": "Organization", "name": EMPRESA, "url": LOJA,
           "logo": f"{BASE}/assets/img/logo-groover.png"}
    grafo = [
        {"@type": "Article", "headline": a["titulo"], "description": a["descricao"],
         "inLanguage": "pt-BR", "mainEntityOfPage": url,
         "dateModified": str(a["atualizado"]), "datePublished": str(a.get("publicado_em", a["atualizado"])),
         "author": {"@type": "Person", "name": AUTOR, "worksFor": org},
         "publisher": org,
         **({"image": f"{BASE}/assets/img/{capa['arquivo']}"} if capa.get("arquivo") else {})},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": NOME, "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": a["titulo"], "item": url}]},
    ]
    if faq:
        grafo.append({"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q["p"],
             "acceptedAnswer": {"@type": "Answer", "text": q["r"]}} for q in faq]})
    return pagina(f"{a['titulo']} | {NOME}", a["descricao"], url, corpo,
                  {"@context": "https://schema.org", "@graph": grafo}, capa.get("arquivo"), noindex=a["status"] != "publicado")


def html_indice(arts):
    if arts:
        por = {}
        for a in sorted(arts, key=lambda x: str(x["atualizado"]), reverse=True):
            por.setdefault(a["assunto"], []).append(a)
        blocos = ""
        for assunto, lista in por.items():
            lis = "".join(f'<li><a href="/{a["slug"]}/">{e(a["titulo"])}</a>{'<span class="rev"> em revisão</span>' if a["status"] != "publicado" else ""}<p>{e(a["descricao"])}</p></li>'
                          for a in lista)
            blocos += f'<h2 class="assunto">{e(assunto)}</h2><ul class="lista">{lis}</ul>'
    else:
        blocos = "<p>Os primeiros artigos estão sendo preparados. Enquanto isso, visite a loja.</p>"
    corpo = f"""<section class="heroi"><div class="dentro">
<h1>Blog da Groover</h1>
<p>Guia prático de violão, guitarra e baixo, escrito por quem inspeciona e regula instrumentos todos os dias.</p>
</div></section>
<main>{blocos}</main>"""
    ld = {"@context": "https://schema.org", "@type": "Blog", "name": NOME, "url": BASE + "/",
          "inLanguage": "pt-BR", "publisher": {"@type": "Organization", "name": EMPRESA, "url": LOJA}}
    return pagina(f"{NOME} | Violão, guitarra e baixo",
                  "Guia prático de violão, guitarra e baixo, da Groover Instrumentos Musicais.",
                  BASE + "/", corpo, ld, tipo="website")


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

    for a in arts:
        d = destino / a["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(html_artigo(a, arts), encoding="utf-8")
    (destino / "index.html").write_text(html_indice(arts), encoding="utf-8")
    (destino / "busca.json").write_text(json.dumps([indice_busca(a) for a in arts], ensure_ascii=False), encoding="utf-8")

    urls = [BASE + "/"] + [f"{BASE}/{a['slug']}/" for a in arts if a["status"] == "publicado"]
    mapa = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    (destino / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{mapa}</urlset>',
        encoding="utf-8")
    (destino / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    if not preview:
        (destino / "CNAME").write_text("blog.groover.com.br\n", encoding="utf-8")
        (destino / ".nojekyll").write_text("", encoding="utf-8")
    print(f"{destino.name}: {len(arts)} artigo(s)")


if __name__ == "__main__":
    main()
