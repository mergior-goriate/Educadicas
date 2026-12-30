"""Render the Flask app to static files in dist/ so Netlify can serve it.

Netlify does not run Python servers, so each route is rendered once at build
time with the app's own views and templates.
"""
import json
import shutil
from pathlib import Path

from app import ARTICLES, app

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"

# Values for routes that take parameters, keyed by endpoint name.
ROUTE_PARAMS = {"article": [{"slug": a["slug"]} for a in ARTICLES]}

# /artigos?q=... is filtered on the server by Flask. A static page cannot do
# that, so this repeats the same filter (see articles() in app.py) in the browser.
SEARCH_SCRIPT = """<script>
(() => {
  const query = (new URLSearchParams(location.search).get('q') || '').trim().toLowerCase();
  if (!query) return;
  const texts = __TEXTS__;
  const main = document.getElementById('conteudo');
  const heading = main.querySelector('h1');
  const cards = [...main.querySelectorAll('a[href^="/artigo/"]')];
  const list = cards[0].parentElement;
  let count = 0;
  for (const card of cards) {
    if (texts[card.getAttribute('href')].includes(query)) count++;
    else card.remove();
  }
  heading.textContent = 'Resultados';
  const info = document.createElement('p');
  info.className = 'text-slate-600';
  info.textContent = `Pesquisa: “${query}” · ${count} resultado(s)`;
  heading.after(info);
  if (!count) list.innerHTML = '<div class="py-20 text-center"><p class="font-serif text-3xl">Nenhum artigo encontrado.</p><a href="/artigos" class="inline-block mt-4 font-bold underline">Limpar pesquisa</a></div>';
})();
</script>
"""


def page_urls():
    """List the URL of every page the app serves."""
    urls = []
    with app.test_request_context():
        for rule in app.url_map.iter_rules():
            if rule.endpoint == "static" or "GET" not in rule.methods:
                continue
            if rule.arguments and rule.endpoint not in ROUTE_PARAMS:
                raise SystemExit(f"Add values for {rule.rule} to ROUTE_PARAMS in build_static.py")
            for params in ROUTE_PARAMS.get(rule.endpoint, [{}]):
                urls.append(app.url_for(rule.endpoint, **params))
    return urls


def render_pages():
    """Return {output file: HTML} for every page, failing on any error."""
    client = app.test_client()
    pages = {}
    for url in page_urls():
        response = client.get(url)
        if response.status_code != 200:
            raise SystemExit(f"{url} returned {response.status_code}")
        html = response.get_data(as_text=True)
        if url == "/artigos":
            texts = {
                f"/artigo/{a['slug']}": f"{a['title']} {a['summary']} {a['category']}".lower()
                for a in ARTICLES
            }
            data = json.dumps(texts, ensure_ascii=False).replace("<", "\\u003c")
            html = html.replace("</body>", SEARCH_SCRIPT.replace("__TEXTS__", data) + "</body>")
        pages["index.html" if url == "/" else f"{url.strip('/')}.html"] = html
    return pages


def main():
    pages = render_pages()
    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(ROOT / "static", DIST / "static")
    for name, html in pages.items():
        target = DIST / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
    print(f"Rendered {len(pages)} pages to {DIST}")


if __name__ == "__main__":
    main()
