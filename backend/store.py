"""E-ticaret mağazasının herkese açık sayfalarını okur."""
import json
import os
import re
from collections import deque
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

import llm  # noqa: F401  .env dosyasını yükler

STORE_URL = os.getenv("STORE_URL", "").rstrip("/")
# Mağaza, adında "bot" geçen ziyaretleri kendi istatistiklerine katmaz
HEADERS = {"User-Agent": "MagazaChatbot/1.0"}


def get_page(url, timeout=10, parser="html.parser"):
    response = requests.get(url, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return BeautifulSoup(response.text, parser), response.url


def text_of(node):
    return " ".join(node.get_text(" ").split()) if node else ""


def product_id_of(url):
    match = re.search(r"/products/(\d+)$", url or "")
    return match.group(1) if match else None


def parse_variant(soup):
    """Ürün sayfasındaki seçili renk ve bedenin güncel bilgisi."""
    schema = next(
        data for data in (json.loads(tag.string) for tag in soup.find_all("script", type="application/ld+json"))
        if data.get("@type") == "Product"
    )
    offer = schema["offers"]
    options = [text_of(node) for node in soup.select(".product-main .product-option h2 span")]
    return {
        "id": product_id_of(offer["url"]),
        "name": schema["name"],
        "option": " / ".join(option for option in options if option not in ("", "-")),
        "price": float(offer["price"]),
        "in_stock": offer["availability"].endswith("/InStock"),
        "url": offer["url"],
        "image": next(iter(schema.get("image") or []), ""),
    }


def fetch_variant(product_id):
    """Ürünün o anki fiyat ve stok bilgisi. Ürün satışta değilse None döner."""
    soup, final_url = get_page(f"{STORE_URL}/products/{product_id}", timeout=5)
    # Satıştan kalkan ürün, ürün listesine yönlenir
    return parse_variant(soup) if product_id_of(final_url) == str(product_id) else None


def format_price(price):
    return f"{price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " ₺"


def crawl_product(url):
    """Ana ürünü ve bütün renk/beden seçeneklerini tek kayıtta toplar."""
    queue, seen, variants, main = deque([url]), {product_id_of(url)}, [], None
    while queue:
        soup, _ = get_page(queue.popleft())
        main = main or soup
        variants.append(parse_variant(soup))
        for link in soup.select(".product-colors a[href], .size-options a[href]"):
            if not link.find_parent(class_="product-main"):
                continue
            href = urljoin(url, link["href"])
            if product_id_of(href) and product_id_of(href) not in seen:
                seen.add(product_id_of(href))
                queue.append(href)

    variants[1:] = sorted(variants[1:], key=lambda v: int(v["id"]))
    lines = [variants[0]["name"], f"Kategori: {text_of(main.select_one('.product-head small'))}"]
    old_price = text_of(main.select_one(".product-main .product-price del"))
    lines.append(f"Fiyat: {format_price(variants[0]['price'])}" + (f" (indirimden önce {old_price})" if old_price else ""))
    # Seçenek adı olarak zaten yazılanlar (ör. Beden) tekrarlanmaz
    listed = {text_of(h2).split(":")[0] for h2 in main.select(".product-main .product-option h2")} | {"Ürün Kodu"}
    for spec in main.select(".product-main .product-specs div"):
        name = text_of(spec.dt)
        if name not in listed:
            lines.append(f"{name}: {text_of(spec.dd)}")
    lines += [text_of(main.select_one(".product-main .col-lg-6:last-child > p")), text_of(main.select_one(".product-index .rich-text"))]
    lines.append(f"Ürün Linki: {url}")
    lines.append("Seçenekler:")
    for v in variants:
        lines.append(f"- Ürün ID: {v['id']} | {v['option'] or 'Tek seçenek'} | {format_price(v['price'])} | Resim: {v['image']}")

    return {
        "id": f"product_{variants[0]['id']}",
        "text": "\n".join(line for line in lines if line),
        "metadata": {"type": "product", "url": url, "variants": [v["id"] for v in variants]},
    }, main


def crawl_info_page(url):
    """SSS, iade koşulları, iletişim gibi sayfalar."""
    soup, _ = get_page(url)
    title = text_of(soup.title)
    body = soup.select_one(".info-doc, .split-side")
    if not body or not text_of(body):
        return None
    content = "\n".join(line.strip() for line in body.get_text("\n").splitlines() if line.strip())
    return {
        "id": "page_" + url.rstrip("/").rsplit("/", 1)[-1],
        "text": f"{title}\n{content}\nSayfa: {url}",
        "metadata": {"type": "page", "url": url},
    }


def crawl_store():
    soup, _ = get_page(f"{STORE_URL}/sitemap.xml", parser="xml")
    records, delivery = [], None
    for url in [text_of(loc) for loc in soup.find_all("loc")]:
        path = url.split("://", 1)[-1].partition("/")[2]
        if product_id_of(url):
            record, page = crawl_product(url)
            records.append(record)
            delivery = delivery or text_of(page.select_one(".product-notes"))
        elif path in ("sss", "iletisim", "vizyon", "misyon") or path.startswith("seo/"):
            record = crawl_info_page(url)
            if record:
                records.append(record)
        else:
            continue
        print(f"✅ {records[-1]['id']}")
    if delivery:
        records.append({
            "id": "delivery",
            "text": f"Kargo, teslimat süresi ve iade süresi\n{delivery}",
            "metadata": {"type": "page"},
        })
    return records
