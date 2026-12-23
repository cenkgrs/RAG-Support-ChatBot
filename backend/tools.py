import json
import logging

import requests

import store
from search import get_index
from utils.addToCartRequest import addToCart
from utils.refundRequest import returnOrderApi

logger = logging.getLogger("uvicorn.error")

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "check_stock",
            "description": (
                "Ürün seçeneklerinin o anki stok ve fiyat bilgisini mağazadan alır. "
                "Kullanıcı stok sorarsa ya da belirli bir renk veya beden isterse çağır."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Ürün bilgisindeki 'Ürün ID' değerleri, en fazla 12",
                    },
                },
                "required": ["product_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "initiate_return",
            "description": (
                "Kullanıcının ürün iade talebini başlatır. Sipariş numarası ve üye e-postası "
                "kullanıcıdan alınmadan ve kullanıcı iadeyi onaylamadan çağırma."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_number": {"type": "string", "description": "İade edilecek sipariş numarası"},
                    "return_reason": {"type": "string", "description": "İade sebebi"},
                    "customer_email": {"type": "string", "description": "Üye E-Posta Adresi"},
                },
                "required": ["order_number", "customer_email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_to_cart",
            "description": (
                "Kullanıcının istediği ürünü sepete ekler. Ürünün birden fazla rengi veya bedeni varsa "
                "kullanıcı seçmeden çağırma, önce hangisini istediğini sor."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "Ürün bilgisindeki 'Ürün ID' değeri, aynen",
                    },
                    "product_name": {"type": "string"},
                    "quantity": {"type": "integer", "minimum": 1},
                },
                "required": ["product_id", "quantity"],
            },
        },
    },
]


def _initiate_return(args, user_key):
    order_number = str(args.get("order_number") or "").strip()
    if not order_number:
        return {"status": False, "message": "Sipariş numarası eksik, kullanıcıdan iste."}

    result = returnOrderApi({
        "orderNumber": order_number,
        "returnReason": args.get("return_reason"),
        "customerEmail": args.get("customer_email") or "",
    })
    if not result["status"]:
        return {"status": False, "message": result["message"]}

    return {
        "status": True,
        "order_number": order_number,
        "return_code": result["code"],
        "message": (
            "İade talebi onaylandı. Kullanıcıya iade kodunu ver, koliyi en yakın MNG şubesine "
            "teslim etmesini ve ürünleri eksiksiz, kendi kolisinde göndermesini söyle."
        ),
    }


def _check_stock(args, user_key):
    ids = [str(i) for i in args.get("product_ids") or [] if str(i) in get_index().product_ids][:12]
    if not ids:
        return {"status": False, "message": "Bu ID ile ürün yok."}
    products = []
    for product_id in ids:
        variant = store.fetch_variant(product_id)
        if variant:
            products.append({
                "product_id": product_id,
                "name": variant["name"],
                "option": variant["option"],
                "price": store.format_price(variant["price"]),
                "in_stock": variant["in_stock"],
            })
        else:
            products.append({"product_id": product_id, "in_stock": False, "message": "Artık satışta değil"})
    return {"status": True, "products": products}


def _add_to_cart(args, user_key):
    product_id = str(args.get("product_id"))
    quantity = args.get("quantity")
    # Modelin uydurduğu bir ID mağazaya gitmesin
    if product_id not in get_index().product_ids:
        return {"status": False, "message": "Bu ID ile ürün yok. Hangi ürünü istediğini kullanıcıya sor."}
    if not isinstance(quantity, int) or quantity < 1:
        return {"status": False, "message": "Adet geçersiz, kullanıcıya sor."}

    variant = store.fetch_variant(product_id)
    if not variant or not variant["in_stock"]:
        return {"status": False, "message": "Bu seçenek şu anda stokta yok."}

    result = addToCart({"userKey": user_key, "productId": product_id, "quantity": quantity})
    return {"status": result["status"], "message": result["message"], "product": variant["name"], "option": variant["option"]}


HANDLERS = {"check_stock": _check_stock, "initiate_return": _initiate_return, "add_to_cart": _add_to_cart}


def run_tool(name, raw_arguments, user_key):
    """Aracı çalıştırır, sonucu modele geri verilecek JSON olarak döndürür."""
    handler = HANDLERS.get(name)
    try:
        args = json.loads(raw_arguments or "{}")
    except json.JSONDecodeError:
        args = None
    if handler is None or not isinstance(args, dict):
        result = {"status": False, "message": "İşlem yapılamadı."}
    else:
        try:
            result = handler(args, user_key)
        except requests.RequestException:
            logger.exception("Mağazaya ulaşılamadı")
            result = {"status": False, "message": "Mağazaya şu anda ulaşılamıyor, işlem yapılamadı."}
    return json.dumps(result, ensure_ascii=False)
