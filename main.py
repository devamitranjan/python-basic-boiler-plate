import asyncio

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

# Import your thread-safe resource manager singleton from your config module
from src.config import get_rag_resources
from src.ingestion import execute_ingestion

# -------------------------------------------------------------------------
# 1. FastAPI Lifecycle Management (Lifespan)
# -------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("=== Starting Up FastAPI Retrieval Service ===")
    try:
        resources = get_rag_resources()

        print("Running initial document ingestion before serving traffic...")
        await asyncio.to_thread(execute_ingestion)

        # Warm up the resource cache (lazy loading triggered on thread-safe singleton)
        print("Pre-loading Vector Store and Embeddings model...")
        _ = resources.get_vectorstore()

        print("Pre-loading Local Language Model (LLM) onto device...")
        _ = resources.get_llm()

        print("=== Retrieval Service Successfully Warmed Up and Ready ===")
    except Exception as e:
        print(f"CRITICAL: Failed to initialize RAG resources during startup: {e}")
        raise e

    yield

    print("=== Shutting Down FastAPI Retrieval Service ===")

# Initialize FastAPI app with the lifespan context manager
app = FastAPI(
    title="Independent RAG Retrieval API",
    description="A decoupled inference pipeline using LangChain, ChromaDB, and local HuggingFace LLMs.",
    version="1.0.0",
    lifespan=lifespan
)

# -------------------------------------------------------------------------
# 2. Pydantic Schemas for Requests and Responses
# -------------------------------------------------------------------------
class QueryRequest(BaseModel):
   question: str = Field(
        ..., 
        description="The prompt or question you want the RAG chain to answer based on the knowledge base.",
        json_schema_extra={
            "example": "What is the Singleton Pattern for Resource Initialization?"
        }
    )

class QueryResponse(BaseModel):
    question: str
    context: str
    answer: str

# -------------------------------------------------------------------------
# 3. Prompt Template (Strict Guardrails for Interview Prep)
# -------------------------------------------------------------------------
def get_qa_prompt() -> ChatPromptTemplate:
    """Returns a highly constrained prompt ensuring zero external hallucination."""
    return ChatPromptTemplate.from_template(
        """You are a helpful assistant. Answer the question using ONLY the provided context. 
If the answer is not contained in the context, say exactly 'I do not know'. 
Do not make up facts or use your internal knowledge beyond the context.

Context:
{context}

Question: {question}

Answer:"""
    )

# -------------------------------------------------------------------------
# 4. API Endpoints
# -------------------------------------------------------------------------
@app.get("/health", tags=["System"])
async def health_check():
    """Simple status check endpoint to confirm API availability."""
    return {"status": "healthy", "service": "rag-retrieval-app"}

@app.post("/query", response_model=QueryResponse, tags=["Retrieval"])
async def query_rag(request: QueryRequest):
    try:
        # Retrieve singleton resources instantly (already fully cached in memory)
        resources = get_rag_resources()
        vectorstore = resources.get_vectorstore()
        llm = resources.get_llm()
        
        # 1. Convert vector store into a reading retriever (fetching top 4 chunks)
        retriever = vectorstore.as_retriever(search_kwargs={"k": 4})
        
        # Helper function to stringify retrieved documents for context insertion
        def format_docs(docs):
            return "\n\n".join(doc.page_content for doc in docs)
        
        # 2. Extract context chunks explicitly so we can return them in the JSON payload
        retrieved_docs = retriever.invoke(request.question)
        formatted_context = format_docs(retrieved_docs)
       
        # 3. Construct the clean declarative LangChain Runnable pipeline (LCEL)
        prompt = get_qa_prompt()
        rag_chain = (
            {
                "context": lambda x: formatted_context, 
                "question": RunnablePassthrough()
            }
            | prompt 
            | llm 
            | StrOutputParser()
        )
        
        # 4. Execute inference synchronously over the API thread
        print(f"Executing retrieval query for request: '{request.question[:40]}...'")
        generated_answer = rag_chain.invoke(request.question)

      
        return QueryResponse(
            question=request.question,
            context=formatted_context if formatted_context else "No matching chunks found.",
            answer=generated_answer
        )
        
    except Exception as e:
        print(f"Error processing RAG query pipeline: {e}")
        raise HTTPException(
            status_code=500, 
            detail=f"An error occurred while generating the response: {str(e)}"
        )

@app.post("/refresh-ingestion", tags=["Ingestion"])
async def refresh_ingestion():
    """
    Refreshes the ingestion pipeline on demand. This will re-scan the data directory,
    chunk documents, and update the vector store / record manager.
    """
    try:
        await asyncio.to_thread(execute_ingestion)
        return {"status": "success", "message": "Ingestion refresh completed."}
    except Exception as e:
        print(f"Error refreshing ingestion: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to refresh ingestion: {str(e)}"
        )

# -------------------------------------------------------------------------
# 5. Direct Script Execution (For Testing)
# -------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    # Runs the FastAPI server on port 8000
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)