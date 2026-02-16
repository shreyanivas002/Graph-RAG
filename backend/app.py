from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from rag import retrieve_graph_context

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Question(BaseModel):
    question: str

@app.post("/ask")
def ask(q: Question):
    try:
        context = retrieve_graph_context(q.question)
        return {
            "question": q.question,
            "answer": context
        }
    except Exception as e:
        print("🔥 BACKEND ERROR:", e)   # <-- IMPORTANT
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
