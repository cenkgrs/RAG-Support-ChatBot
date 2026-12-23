import json

from bs4 import BeautifulSoup

import store


def page(pid, size, available):
    schema = {
        "@type": "Product", "name": "Kloş Elbise", "image": [f"http://magaza.test/{pid}.jpg"],
        "offers": {"price": "1799.90", "url": f"http://magaza.test/products/{pid}",
                   "availability": "https://schema.org/" + ("InStock" if available else "OutOfStock")},
    }
    return f"""<div class="product-index"><div class="product-main"><div class="col-lg-6"></div><div class="col-lg-6">
      <div class="product-head"><small>Elbise</small></div>
      <div class="product-price">1.799,90 ₺ <del>1.999,90 ₺</del></div><p>Yazlık elbise.</p>
      <div class="product-option"><h2>Beden: <span>{size}</span></h2><div class="size-options">
        <a href="http://magaza.test/products/20">S</a><a href="http://magaza.test/products/21">M</a></div></div>
      <dl class="product-specs"><div><dt>Beden</dt><dd>{size}</dd></div><div><dt>Cinsiyet</dt><dd>Kadın</dd></div></dl>
      </div></div><div class="rich-text">Pamuklu kumaş.</div>
      <div class="size-options"><a href="http://magaza.test/products/99">benzer ürün</a></div></div>
      <script type="application/ld+json">{json.dumps(schema)}</script>"""


PAGES = {
    "http://magaza.test/products/20": page(20, "S", True),
    "http://magaza.test/products/21": page(21, "M", False),
}


def fake_get(url, timeout=10, parser="html.parser"):
    final = url if url in PAGES else "http://magaza.test/products"
    return BeautifulSoup(PAGES.get(final, ""), "html.parser"), final


def test_product_and_its_options_become_one_record(monkeypatch):
    monkeypatch.setattr(store, "get_page", fake_get)
    record, _ = store.crawl_product("http://magaza.test/products/20")
    assert record["metadata"]["variants"] == ["20", "21"]
    for part in ("Kategori: Elbise", "1.799,90 ₺ (indirimden önce 1.999,90 ₺)", "Cinsiyet: Kadın",
                 "Yazlık elbise.", "Pamuklu kumaş.", "Ürün ID: 21 | M"):
        assert part in record["text"]


def test_live_stock(monkeypatch):
    monkeypatch.setattr(store, "get_page", fake_get)
    assert store.fetch_variant("20")["in_stock"] is True
    assert store.fetch_variant("21")["in_stock"] is False
    assert store.fetch_variant("77") is None
