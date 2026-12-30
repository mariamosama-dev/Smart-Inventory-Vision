import requests

API_URL = "http://localhost:8000/products"

# المنتجات الـ 8 اللي الموديل بيكتشفها
products = [
    {"name": "100_milk", "price": 10.0, "quantity": 100},
    {"name": "71_drink", "price": 5.0, "quantity": 100},
    {"name": "54_dessert", "price": 8.0, "quantity": 100},
    {"name": "174_tissue", "price": 3.0, "quantity": 100},
    {"name": "1_puffed_food", "price": 4.0, "quantity": 100},
    {"name": "42_instant_noodles", "price": 6.0, "quantity": 100},
    {"name": "122_chocolate", "price": 7.0, "quantity": 100},
    {"name": "134_gum", "price": 2.0, "quantity": 100},
]

for p in products:
    r = requests.post(API_URL, json=p)
    if r.status_code == 201:
        print(f"✅ Added: {p['name']}")
    elif r.status_code == 400:
        print(f"⚠️ Already exists: {p['name']}")
    else:
        print(f"❌ Failed: {p['name']} -> {r.status_code} {r.text}")
