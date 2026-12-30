
## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/products` | List all products |
| POST | `/products` | Create a new product |
| GET | `/products/{id}` | Get a product by ID |
| PUT | `/products/{id}` | Update a product |
| DELETE | `/products/{id}` | Delete a product |
| POST | `/products/{id}/adjust` | Adjust stock quantity (delta + reason) |
| POST | `/vision/scan` | Receive a vision detection and deduct stock |

## Vision Model

- **Model**: YOLOv8n fine-tuned on 8 grocery product classes.
- **Classes**: `100_milk`, `71_drink`, `54_dessert`, `174_tissue`, `1_puffed_food`, `42_instant_noodles`, `122_chocolate`, `134_gum`.
- **Dataset**: Roboflow Grocery Goods (filtered to 8 classes).
- **Metrics**: mAP50 = 0.999, Precision = 0.971, Recall = 0.995.

## How to Run Locally

1. Clone the repository:
   ```bash
   git clone https://github.com/mariamosama-dev/Smart-Inventory-Vision.git
   cd Smart-Inventory-Vision
2. Create a virtual environment:

bash
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
.venv\Scripts\activate     # Windows
3. Install dependencies:

bash
pip install -r requirements.txt
4. Create a .env file:

env
DATABASE_URL=sqlite:///./inventory.db
5. Run the API:

bash
uvicorn main:app --reload
6. Open Swagger UI:

text
http://127.0.0.1:8000/docs
7. (Optional) Seed initial products:

bash
python seed_products.py
How to Run Tests
bash
pytest -v
- How to Run with Docker
bash
docker build -t smart-inventory-api .
docker run -d -p 8000:8000 --name inventory-container smart-inventory-api
- How to Run the Vision Pipeline
bash
cd vision
python vision_pipeline.py --source path/to/image.jpg --no-api --no-show --save
- For real-time camera stream:

bash
python vision_pipeline.py --source http://<phone-ip>:8080/video