from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from typing import List, Optional

app = FastAPI(title="Smart Inventory Vision API")

# --- Mock Database ---
inventory_db = []
product_id_counter = 1

# --- Pydantic Models (عشان الـ Validation) ---
class ProductBase(BaseModel):
    name: str
    price: float
    quantity: int

class ProductCreate(ProductBase):
    pass

class ProductResponse(ProductBase):
    product_id: int

# --- 1. Create a Product ---
@app.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(product: ProductCreate):
    global product_id_counter
    new_product = {
        "product_id": product_id_counter,
        "name": product.name,
        "price": product.price,
        "quantity": product.quantity
    }
    inventory_db.append(new_product)
    product_id_counter += 1
    return new_product

# --- 2. Read all products ---
@app.get("/products", response_model=List[ProductResponse])
def get_products():
    return inventory_db

# --- 3. Read a specific product ---
@app.get("/products/{product_id}", response_model=ProductResponse)
def get_product(product_id: int):
    for product in inventory_db:
        if product["product_id"] == product_id:
            return product
    raise HTTPException(status_code=404, detail="Product not found")

# --- 4. Update a product ---
@app.put("/products/{product_id}", response_model=ProductResponse)
def update_product(product_id: int, updated_product: ProductCreate):
    for product in inventory_db:
        if product["product_id"] == product_id:
            product["name"] = updated_product.name
            product["price"] = updated_product.price
            product["quantity"] = updated_product.quantity
            return product
    raise HTTPException(status_code=404, detail="Product not found")

# --- 5. Delete a product ---
@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int):
    for index, product in enumerate(inventory_db):
        if product["product_id"] == product_id:
            inventory_db.pop(index)
            return
    raise HTTPException(status_code=404, detail="Product not found")