import os
import time

import requests

# Sanal deneme özelliği şu anda kapalı: create_image aracı modele verilmiyor.
# Aracın tanımı dosyanın sonunda duruyor.

def createImage(data):

    print("resim oluştururcak")

    print(data)

    url = 'https://api.lightxeditor.com/external/api/v2/aivirtualtryon'

    headers = {
        'Content-Type': 'application/json',
        'x-api-key': os.getenv("LIGHTX_API_KEY", "")
    }

    data = {
        "imageUrl": data['user_image_url'],
        "outfitImageUrl": data['outfit_image_url'],
        "segmentationType": 0
    }

    response = requests.post(url, headers=headers, json=data)

    # Check if the request was successful
    if response.status_code == 200:
        print("Request was successful!")
        print(response.json())
    else:
        print(f"Request failed with status code: {response.status_code}")
        print(response.text)

    result = response.json()

    orderId = result["body"]["orderId"]

   # 2) SONUCU BEKLE
    status_url = "https://api.lightxeditor.com/external/api/v2/order-status"

    print("Waiting for image to be generated...")

    while True:
        time.sleep(3)  # LightX önerisi: 2–4 saniye bekle → tekrar sorgula

        resp = requests.post(status_url, headers=headers, json={"orderId": orderId})
        data = resp.json()

        status = data["body"].get("status")
        print("Current status:", status)

        # hâlâ işleniyor
        if status in ["init", "processing"]:
            continue

        # hata durumu
        if status == "failed":
            print("Image generation failed:", data)
            return None

        # tamamlandı → sonuç hazır
        if status == "active":
            output_data = data["body"].get("outputData")

            if output_data and "outputImageUrl" in output_data:
                image_url = output_data["outputImageUrl"]
                print("FINAL IMAGE:", image_url)
                return image_url
            
            if output_data and "output" in output_data:
                image_url = output_data["output"]
                print("FINAL IMAGE:", image_url)
                return image_url
            
            
            
            print("Completed but no output image found:", data)
            return None


'''
    {
        "name": "create_image",
        "description": "
            Kullanıcı resim istediğinde bu api call ı çağır. Kullanın resmini talep et, Link verebilir veya upload etmek isteyebilir
                Upload form u aşağıdaki gibi ilet
                "Lütfen ürünün resmini yükler misiniz? Aşağıdaki yükleme alanını kullanabilirsiniz."
                <input type="file" id="chatUpload" accept="image/*">

                Kullanıcı resim yükledikten sonra create_image fonksiyonunu çağır.
            ",
        "type": "function",
        "function": {
            "name": "create_image",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_image": {
                            "type": "string",
                            "description": "Kullanıcının yüklediği fotoğraf"
                        },
                        "product_id": {
                            "type": "string",
                            "description": "Kullanıcının seçtiği ürün ID’si"
                        }
                    },
                    "required": ["user_image_url", "product_id"]
                }
        }
    }
'''
