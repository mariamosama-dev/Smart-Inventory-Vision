from fastapi import FastAPI

app = FastAPI(title="Smart Inventory Vision API")

@app.get("/")
def read_root():
    return {"message": "Welcome to Smart Inventory Vision API!", "status": "Running"}

@app.get("/health")
def health_check():
    return {"status": "healthy"}