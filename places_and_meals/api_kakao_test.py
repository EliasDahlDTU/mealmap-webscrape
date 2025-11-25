import requests

API_KEY = "0091225e93ea483926348bf3abc0a942"

url = "https://dapi.kakao.com/v2/local/search/keyword.json"
params = {
    "query": "맛집",
    "x": 127.363,
    "y": 36.372,
    "radius": 2000
}

headers = {
    "Authorization": f"KakaoAK {API_KEY}"
}

res = requests.get(url, params=params, headers=headers)
print(res.json())

