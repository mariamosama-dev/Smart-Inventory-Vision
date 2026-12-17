import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

# --- Fixture: نستخدمه عشان ننضف الداتابيز قبل كل اختبار ---
@pytest.fixture(autouse=True)
def setup_and_teardown():
    # هنسيب الداتابيز تتفضى قبل كل اختبار عشان ميبقاش فيه تعارض
    from main import Base, engine
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield

# --- Tests ---

def test_create_product():
    response = client.post("/products", json={"name": "Test Item", "price": 10.5, "quantity": 3})
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Item"
    assert data["price"] == 10.5
    assert data["quantity"] == 3
    assert "id" in data

def test_get_products():
    # نضيف منتج أولاً عشان نتأكد إن الـ GET هيرجعه
    client.post("/products", json={"name": "Apple", "price": 2.0, "quantity": 10})
    response = client.get("/products")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Apple"

def test_get_product_not_found():
    response = client.get("/products/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Product not found"