from fastapi import FastAPI

app = FastAPI(title="LiveQ&A API")

@app.get("/health")
def health_check():
    return {"status": "ok"} 

@app.get("/questions")
def get_questions():
    return []
