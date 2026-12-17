# Smart Inventory Vision - Backend

This is the backend API for the Smart Inventory Vision project.

## Tech Stack
- Python 3.x
- FastAPI
- Uvicorn

## How to run locally
1. Create a virtual environment: `python -m venv .venv`
2. Activate it: `.venv\Scripts\activate` (Windows)
3. Install requirements: `pip install -r requirements.txt`
4. Run the server: `uvicorn main:app --reload`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Welcome message |
| GET | `/health` | Health check |
| POST | `/products` | Create a new product |
| GET | `/products` | Get all products |
| GET | `/products/{id}` | Get a specific product by ID |
| PUT | `/products/{id}` | Update a product |
| DELETE | `/products/{id}` | Delete a product |