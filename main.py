from fastapi import FastAPI, HTTPException, status, Depends
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Float
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from typing import List
import os
import logging
from dotenv import load_dotenv

# تحميل المتغيرات من ملف .env
load_dotenv()

# إعداد الـ Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- 1. Database Setup ---
SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./inventory.db")
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- 2. SQLAlchemy Model (The Table) ---
class DBProduct(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    price = Column(Float)
    quantity = Column(Integer)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Inventory Vision API")

# --- 3. Pydantic Models ---
class ProductCreate(BaseModel):
    name: str
    price: float
    quantity: int

class ProductResponse(ProductCreate):
    id: int

class VisionScan(BaseModel):
    product_name: str
    quantity: int
    confidence: float

# Dependency عشان نفتح ونقفل الداتابيز مع كل Request
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- 4. CRUD Endpoints with DB ---

@app.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(product: ProductCreate, db: Session = Depends(get_db)):
    logger.info(f"Creating new product: {product.name}")
    db_product = DBProduct(name=product.name, price=product.price, quantity=product.quantity)
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product

@app.get("/products", response_model=List[ProductResponse])
async def get_products(db: Session = Depends(get_db)):
    logger.info("Fetching all products")
    return db.query(DBProduct).all()

@app.get("/products/{product_id}", response_model=ProductResponse)
async def get_product(product_id: int, db: Session = Depends(get_db)):
    logger.info(f"Fetching product with id: {product_id}")
    product = db.query(DBProduct).filter(DBProduct.id == product_id).first()
    if not product:
        logger.warning(f"Product {product_id} not found")
        raise HTTPException(status_code=404, detail="Product not found")
    return product

@app.put("/products/{product_id}", response_model=ProductResponse)
async def update_product(product_id: int, updated_product: ProductCreate, db: Session = Depends(get_db)):
    logger.info(f"Updating product with id: {product_id}")
    product = db.query(DBProduct).filter(DBProduct.id == product_id).first()
    if not product:
        logger.warning(f"Product {product_id} not found for update")
        raise HTTPException(status_code=404, detail="Product not found")
    product.name = updated_product.name
    product.price = updated_product.price
    product.quantity = updated_product.quantity
    db.commit()
    db.refresh(product)
    logger.info(f"Product {product_id} updated successfully")
    return product

@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(product_id: int, db: Session = Depends(get_db)):
    logger.info(f"Attempting to delete product with id: {product_id}")
    product = db.query(DBProduct).filter(DBProduct.id == product_id).first()
    if not product:
        logger.warning(f"Product {product_id} not found")
        raise HTTPException(status_code=404, detail="Product not found")
    db.delete(product)
    db.commit()
    logger.info(f"Product {product_id} deleted successfully")
    return

@app.post("/vision/scan", status_code=status.HTTP_201_CREATED)
async def vision_scan(scan: VisionScan, db: Session = Depends(get_db)):
    logger.info(f"Vision scan: {scan.product_name} x{scan.quantity} (conf: {scan.confidence})")
    product = db.query(DBProduct).filter(DBProduct.name == scan.product_name).first()
    if not product:
        logger.warning(f"Product '{scan.product_name}' not found in inventory")
        raise HTTPException(status_code=404, detail=f"Product '{scan.product_name}' not found")
    if product.quantity < scan.quantity:
        logger.warning(f"Not enough stock for {scan.product_name}")
        raise HTTPException(status_code=400, detail="Not enough stock")
    product.quantity -= scan.quantity
    db.commit()
    db.refresh(product)
    logger.info(f"Updated {product.name}, remaining quantity: {product.quantity}")
    return {"message": f"Updated {product.name}", "remaining_quantity": product.quantity}