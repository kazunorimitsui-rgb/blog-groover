/* Busca do Blog da Groover: roda no navegador e registra (sem dados pessoais) o que foi buscado. */
(function () {
  var SB_URL = "https://zrvzhzjanddcdzqjvffz.supabase.co/rest/v1/blog_busca";
  var SB_KEY = "sb_publishable_y89fGLYhqwzML1alroRGfw_fsw1OVrV";
  var PARADAS = "a o e as os de da do das dos para pra pro com um uma uns umas que qual quais como no na nos nas em meu minha meus minhas e ou se por sobre ao aos mais muito".split(" ");
  var SINONIMOS = [
    ["cavaco", "cavaquinho", "cavaquinhos"],
    ["tarraxa", "tarracha", "tarraxas", "tarrachas", "mecanica", "mecanicas"],
    ["trastejando", "trastejar", "trasteja", "trastejamento", "trastejo"],
    ["captador", "captadores", "captacao"],
    ["regulagem", "regular", "regulado", "regulada", "ajuste"],
    ["corda", "cordas", "encordoamento", "encordoamentos"],
    ["nylon", "nailon", "nilon", "classico"],
    ["aco", "folk"],
    ["baixo", "contrabaixo", "baixos"],
    ["amplificador", "amplificadores", "ampli", "amp", "cubo"],
    ["pedaleira", "multiefeitos", "pedal"],
    ["palheta", "palhetas", "paleta"],
    ["tensor", "alma", "tirante", "truss"],
    ["rastilho", "selete", "saddle"],
    ["microfone", "microfones", "mic", "microfone"],
    ["semfio", "wireless", "sem-fio"],
    ["canhoto", "canhota", "canhotos"],
    ["iniciante", "iniciantes", "comecar", "comecando", "aprender", "primeiro", "primeira"],
    ["cutaway", "cutway", "recorte"],
    ["viola", "violas", "caipira"],
    ["guitarra", "guitarras"],
    ["violao", "violoes"]
  ];
  var MAPA = {};
  SINONIMOS.forEach(function (g) { g.forEach(function (w) { MAPA[w] = g; }); });

  function norm(t) {
    return (t || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/sem fio/g, "semfio").replace(/[^a-z0-9]+/g, " ").trim();
  }
  function tokens(t) {
    return norm(t).split(" ").filter(function (w) { return w && PARADAS.indexOf(w) < 0; });
  }
  function dist(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return max + 1;
    var prev = [], cur, i, j;
    for (j = 0; j <= b.length; j++) prev[j] = j;
    for (i = 1; i <= a.length; i++) {
      cur = [i];
      var menor = i;
      for (j = 1; j <= b.length; j++) {
        cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (cur[j] < menor) menor = cur[j];
      }
      if (menor > max) return max + 1;
      prev = cur;
    }
    return prev[b.length];
  }
  function casa(q, palavras) {
    // 1 = exata (ou sinônimo), 0.7 = prefixo, 0.5 = erro de digitação, 0 = não achou
    var variantes = MAPA[q] || [q], melhor = 0;
    for (var v = 0; v < variantes.length; v++) {
      var w = variantes[v];
      if (palavras[w]) return 1;
    }
    if (MAPA[q]) return 0; // palavra conhecida: só vale a palavra exata ou o sinônimo
    for (var p in palavras) {
      if (q.length >= 3 && p.indexOf(q) === 0) { melhor = Math.max(melhor, 0.7); continue; }
      if (q.length >= 4) {
        var lim = q.length >= 7 ? 2 : 1;
        if (dist(q, p, lim) <= lim) melhor = Math.max(melhor, 0.5);
      }
    }
    return melhor;
  }

  var indice = null, carregando = null;
  function carregar() {
    if (indice) return Promise.resolve(indice);
    if (!carregando) {
      carregando = fetch("/busca.json").then(function (r) { return r.json(); }).then(function (docs) {
        indice = docs.map(function (d) {
          var campos = { t: d.t, h: d.h, d: d.d + " " + d.r, x: d.x };
          var sets = {};
          Object.keys(campos).forEach(function (k) {
            var s = {};
            tokens(campos[k]).forEach(function (w) { s[w] = 1; });
            sets[k] = s;
          });
          d.sets = sets;
          return d;
        });
        return indice;
      });
    }
    return carregando;
  }
  var PESO = { t: 6, h: 3, d: 2, x: 1 };
  function buscar(q) {
    var qs = tokens(q);
    if (!qs.length) return [];
    return indice.map(function (d) {
      var total = 0, achou = 0;
      qs.forEach(function (w) {
        var melhor = 0;
        for (var k in PESO) {
          var m = casa(w, d.sets[k]);
          if (m) melhor = Math.max(melhor, m * PESO[k]);
        }
        if (melhor) { achou++; total += melhor; }
      });
      var score = achou === qs.length ? total : total * 0.3 * (achou / qs.length);
      return { d: d, score: score, todos: achou === qs.length };
    }).filter(function (r) { return r.score >= 1; })
      .sort(function (a, b) { return b.score - a.score; }).slice(0, 8);
  }

  // registro anônimo: termo, nº de resultados, artigo clicado. Sem IP, sem cookie.
  var sessao = Math.random().toString(36).slice(2, 12);
  var registrados = {};
  function registrar(dados, keepalive) {
    try {
      dados.pagina = location.pathname.slice(0, 200);
      dados.sessao = sessao;
      fetch(SB_URL, {
        method: "POST", keepalive: !!keepalive,
        headers: { apikey: SB_KEY, Authorization: "Bearer " + SB_KEY, "Content-Type": "application/json", Prefer: "return=minimal" },
        body: JSON.stringify(dados)
      }).catch(function () {});
    } catch (e) {}
  }
  function registrarBusca(termo, n) {
    var chave = norm(termo);
    if (chave.length < 3 || registrados[chave]) return;
    registrados[chave] = 1;
    registrar({ tipo: "busca", termo: termo.trim().slice(0, 120), resultados: n });
    if (window.gtag) gtag("event", "search", { search_term: termo.trim().slice(0, 100) });
  }

  function esc(t) { var d = document.createElement("div"); d.textContent = t || ""; return d.innerHTML; }

  function iniciar() {
    var campo = document.getElementById("busca-campo"), caixa = document.getElementById("busca-resultados");
    if (!campo || !caixa) return;
    var timer = null, ultimo = "", ultimoN = 0;
    function mostrar() {
      var q = campo.value;
      if (norm(q).length < 2) { caixa.hidden = true; caixa.innerHTML = ""; return; }
      carregar().then(function () {
        var rs = buscar(q);
        ultimo = q; ultimoN = rs.length;
        if (!rs.length) {
          caixa.innerHTML = '<p class="busca-vazio">Ainda não temos um artigo sobre isso. Anotamos a sua busca para escrever sobre o assunto. Enquanto isso, fale com a gente no <a href="https://wa.me/5511983210189">WhatsApp</a>.</p>';
        } else {
          caixa.innerHTML = rs.map(function (r) {
            return '<a class="busca-item" href="/' + r.d.s + '/" data-slug="' + esc(r.d.s) + '"><strong>' + esc(r.d.t) +
              '</strong><span>' + esc(r.d.a) + " · " + esc(r.d.d) + "</span></a>";
          }).join("");
        }
        caixa.hidden = false;
        clearTimeout(timer);
        timer = setTimeout(function () { registrarBusca(ultimo, ultimoN); }, 1500);
      });
    }
    campo.addEventListener("input", function () { clearTimeout(timer); mostrar(); });
    campo.addEventListener("focus", function () { carregar(); if (campo.value) mostrar(); });
    campo.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") {
        ev.preventDefault();
        clearTimeout(timer);
        if (ultimo) registrarBusca(ultimo, ultimoN);
        var primeiro = caixa.querySelector(".busca-item");
        if (primeiro) primeiro.click();
      } else if (ev.key === "Escape") { caixa.hidden = true; campo.blur(); }
    });
    caixa.addEventListener("click", function (ev) {
      var a = ev.target.closest && ev.target.closest(".busca-item");
      if (!a) return;
      clearTimeout(timer);
      registrarBusca(ultimo, ultimoN);
      registrar({ tipo: "clique", termo: ultimo.trim().slice(0, 120), artigo: a.getAttribute("data-slug") }, true);
    });
    document.addEventListener("click", function (ev) {
      if (!ev.target.closest || !ev.target.closest(".busca")) caixa.hidden = true;
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar); else iniciar();
})();
