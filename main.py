from fastapi import FastAPI
from models import Product  # ضفنا الاستيراد ده

app = FastAPI(title="Smart Inventory Vision API")

@app.get("/")
def read_root():
    return {"message": "Welcome to Smart Inventory Vision API!", "status": "Running"}

@app.get("/health")
def health_check():
    return {"status": "healthy"}

# Endpoint جديد بيستخدم الكلاس
@app.get("/sample-product")
def get_sample_product():
    sample = Product(product_id=1, name="Laptop", price=1200.50, quantity=5)
    return {
        "id": sample.product_id,
        "name": sample.name,
        "total_value": sample.get_total_value()
    }