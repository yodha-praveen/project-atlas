from fastapi import FastAPI

app = FastAPI(
    title = "Project Atlas API",
    description = "AI-powered career intelligence platform",
    version = "0.1.0",
)

@app.get("/health")
def health_check():
    return {"status": "healthy"}