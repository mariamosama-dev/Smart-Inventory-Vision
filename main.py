from fastapi import FastAPI, HTTPException, status, Depends
from fastapi.middleware.cors import CORSMiddleware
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

# --- 3. FastAPI App with Documentation ---
app = FastAPI(
    title="Smart Inventory Vision API",
    description="Backend API for managing inventory with Computer Vision integration.",
    version="1.0.0",
)

# --- CORS Middleware ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 4. Pydantic Models ---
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

class StockAdjustment(BaseModel):
    delta: int
    reason: str

# --- Dependency: Database Session ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- 5. CRUD Endpoints with DB ---

@app.post(
    "/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Products"],
    summary="Create a new product",
    description="Creates a new product in the inventory and returns the created product with its ID.",
)
async def create_product(product: ProductCreate, db: Session = Depends(get_db)):
    logger.info(f"Creating new product: {product.name}")
    db_product = DBProduct(name=product.name, price=product.price, quantity=product.quantity)
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product

@app.get(
    "/products",
    response_model=List[ProductResponse],
    tags=["Products"],
    summary="List all products",
    description="Returns a list of all products in the inventory.",
)
async def get_products(db: Session = Depends(get_db)):
    logger.info("Fetching all products")
    return db.query(DBProduct).all()

@app.get(
    "/products/{product_id}",
    response_model=ProductResponse,
    tags=["Products"],
    summary="Get a product by ID",
    description="Returns a single product by its ID. Returns 404 if not found.",
)
async def get_product(product_id: int, db: Session = Depends(get_db)):
    logger.info(f"Fetching product with id: {product_id}")
    product = db.query(DBProduct).filter(DBProduct.id == product_id).first()
    if not product:
        logger.warning(f"Product {product_id} not found")
        raise HTTPException(status_code=404, detail="Product not found")
    return product

@app.put(
    "/products/{product_id}",
    response_model=ProductResponse,
    tags=["Products"],
    summary="Update a product",
    description="Updates a product's name, price, and quantity. Returns 404 if not found.",
)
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

@app.delete(
    "/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Products"],
    summary="Delete a product",
    description="Deletes a product by its ID. Returns 204 on success, 404 if not found.",
)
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

@app.post(
    "/products/{product_id}/adjust",
    response_model=ProductResponse,
    tags=["Products"],
    summary="Adjust stock quantity",
    description="Adjusts the stock quantity of a product by a positive or negative delta and logs the reason.",
)
async def adjust_stock(product_id: int, adjustment: StockAdjustment, db: Session = Depends(get_db)):
    logger.info(f"Adjusting stock for product {product_id} by {adjustment.delta} (reason: {adjustment.reason})")
    product = db.query(DBProduct).filter(DBProduct.id == product_id).first()
    if not product:
        logger.warning(f"Product {product_id} not found for adjustment")
        raise HTTPException(status_code=404, detail="Product not found")
    new_quantity = product.quantity + adjustment.delta
    if new_quantity < 0:
        logger.warning(f"Adjustment would result in negative stock for {product_id}")
        raise HTTPException(status_code=400, detail="Stock cannot be negative")
    product.quantity = new_quantity
    db.commit()
    db.refresh(product)
    logger.info(f"Stock adjusted for product {product_id}. New quantity: {product.quantity}")
    return product

@app.post(
    "/vision/scan",
    status_code=status.HTTP_201_CREATED,
    tags=["Vision"],
    summary="Process a vision scan event",
    description="Receives a detected product from the Vision pipeline and deducts the quantity from inventory.",
)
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