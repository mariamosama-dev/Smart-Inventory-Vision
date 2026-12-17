from datetime import datetime

class Product:
    def __init__(self, product_id: int, name: str, price: float, quantity: int):
        self.product_id = product_id
        self.name = name
        self.price = price
        self.quantity = quantity
        self.created_at = datetime.now()

    def get_total_value(self) -> float:
        return self.price * self.quantity

if __name__ == "__main__":
    item = Product(1, "Laptop", 1200.50, 5)
    print(f"Product: {item.name} | Total: ${item.get_total_value()}")