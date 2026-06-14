import torch 
from pathlib import Path 
from threading import Lock 
from langchain_huggingface import HuggingFaceEmbeddings, HuggingFacePipeline
from langchain_chroma import Chroma
from langchain_classic.indexes import SQLRecordManager
from transformers import pipeline

class RAGResourceManager:
    def __init__(self, db_directory: str = "./chroma_db", record_db_url: str = "sqlite:///record_manager_cache.sql",
    model: str="Qwen/Qwen2.5-1.5B-Instruct"):

        self.db_directory = db_directory
        self.record_db_url = record_db_url
        self.model = model

        self._embeddings = None
        self._vectorstore = None
        self._record_manager = None 
        self._llm = None

        self._embeddings_lock = Lock()
        self._vectorstore_lock = Lock()
        self._record_manager_lock = Lock()
        self._llm_lock = Lock()

    def get_embeddings(self, model_name: str= "intfloat/e5-large-v2", encode_kwargs={"prompt": "passage: "}, query_encode_kwargs ={"prompt": "query: "}) -> HuggingFaceEmbeddings: 
        if self._embeddings is None:
            with self._embeddings_lock:
                if self._embeddings is None:
                    print("Initializing HuggingFace E5 Embeddings..")
                    self._embeddings = HuggingFaceEmbeddings(
                        model_name=model_name,
                        encode_kwargs=encode_kwargs, query_encode_kwargs=query_encode_kwargs
                    )
        
        return self._embeddings
    
    def get_vectorstore(self) -> Chroma:
        if self._vectorstore is None:
            with self._vectorstore_lock:
                if self._vectorstore is None:
                    print(f"Connecting to Chroma Vector Store at {self.db_directory}...")
                    self._vectorstore = Chroma(
                        persist_directory=self.db_directory,
                        embedding_function=self.get_embeddings() 
                    )
        return self._vectorstore

    def get_record_manager(self) -> SQLRecordManager:
        if self._record_manager is None:
            with self._record_manager_lock:
                if self._record_manager is None:
                    print("Setting up SQL Record Manager Schema...")
                    record_manager = SQLRecordManager(
                        db_url=self.record_db_url, 
                        namespace="record_manager"
                    )
                    record_manager.create_schema()
                    self._record_manager = record_manager
        return self._record_manager

    def get_llm(self) -> HuggingFacePipeline:
        if self._llm is None:
            with self._llm_lock:
                if self._llm is None:
                    print(f"Loading local LLM ({self.model}) onto target device...")
                    pipe = pipeline(
                        "text-generation", 
                        model=self.model,
                        max_new_tokens=512, 
                        device_map="auto", 
                        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                        return_full_text=False
                    )
                    self._llm = HuggingFacePipeline(pipeline=pipe)
        return self._llm
    
rag_resources = RAGResourceManager()
def get_rag_resources() -> RAGResourceManager:
    return rag_resources

