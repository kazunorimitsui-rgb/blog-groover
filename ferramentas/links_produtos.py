#!/usr/bin/env python3
"""Lista os links de produto da loja (groover.com.br/p<id>) usados nos artigos do blog.

Saída: uma linha JSON por link: {"artigo", "status", "id_produto", "texto"}.
Usado pela verificação semanal: os ids são conferidos no Supabase (site.produto_fc:
estoque > 0 e ocultar = 'N'); link quebrado ou sem estoque vira proposta de troca para o Kazu.
"""
import json, pathlib, re

RAIZ = pathlib.Path(__file__).resolve().parent.parent
for arq in sorted((RAIZ / "conteudo").glob("*.md")):
    txt = arq.read_text(encoding="utf-8")
    status = (re.search(r"^status:\s*(\S+)", txt, re.M) or [None, "?"])[1]
    for texto, pid in re.findall(r"\[([^\]]+)\]\(https://www\.groover\.com\.br/p(\d+)\)", txt):
        print(json.dumps({"artigo": arq.stem, "status": status, "id_produto": int(pid), "texto": texto}, ensure_ascii=False))
