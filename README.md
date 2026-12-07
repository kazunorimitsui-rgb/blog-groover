# Blog da Groover

Blog da Groover Instrumentos Musicais, publicado em https://blog.groover.com.br (GitHub Pages, pasta `docs/`).

- `conteudo/`: um arquivo `.md` por artigo **aprovado pelo Kazu**. Rascunhos não entram neste repositório, porque ele é público.
- `build.py`: gera o site em `docs/` (só artigos com `status: publicado`). `python3 build.py --preview` gera uma prévia local em `preview/`.
- `docs/assets/`: estilo e imagens, seguindo o Manual de Identidade Visual da Groover (azul #0085CA, Montserrat nos títulos, Open Sans no texto).

Cada artigo traz dados estruturados (Article, FAQPage, BreadcrumbList) para o Google e as IAs.
