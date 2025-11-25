import requests

def fetch_menu(place_id: str):
    url = f"https://place-api.map.kakao.com/places/panel3/{place_id}"
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://place.map.kakao.com",
        "Referer": f"https://place.map.kakao.com/{place_id}",
        "pf": "web",
        "appversion": "6.6.0",
    }
    
    r = requests.get(url, headers=headers)
    r.raise_for_status()
    data = r.json()

    # Extract menus
    try:
        items = data["menu"]["menus"]["items"]
    except KeyError:
        return []  # No menu available

    menu_items = []
    for item in items:
        menu_items.append({
            "kakao_place_id": place_id,
            "product_id": item["product_id"],
            "name": item["name"],
            "price": item["price"],
        })

    return menu_items


# TEST
print(fetch_menu("13133977"))
