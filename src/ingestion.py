from pathlib import Path
from pypdf import PdfReader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.indexing import index
from src.config import get_rag_resources

def load_directory(path_to_directory):
    """Loads text, markdown, and PDF files from the directory."""
    docs = []
    path = Path(path_to_directory)
    
    # Ensure directory exists
    path.mkdir(parents=True, exist_ok=True)
    
    # Iterate through files
    for file_path in path.rglob("*"):
        try:
            if file_path.suffix in [".txt", ".md"]:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                doc = Document(page_content=content, metadata={"source": str(file_path)})
                docs.append(doc)
            elif file_path.suffix == ".pdf":
                # Load PDF using pypdf
                reader = PdfReader(str(file_path))
                pdf_content = ""
                for page in reader.pages:
                    pdf_content += page.extract_text() + "\n"
                doc = Document(page_content=pdf_content, metadata={"source": str(file_path)})
                docs.append(doc)
        except Exception as e:
            print(f"Skipping broken or unreadable file {file_path}: {e}")
    return docs

def execute_ingestion():
    # 1. Discover and parse text, markdown, and PDF files from data directory
    print("Scanning data directory for text, markdown, and PDF files...")
    
    raw_docs = load_directory("./data")
        
    if not raw_docs:
        print("No .txt documents discovered in target directory. Exiting ingestion pipeline.")
        return

    print(f"Successfully loaded {len(raw_docs)} source documents.")

    # 2. Chunk text semantically
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000, 
        chunk_overlap=100, 
        add_start_index=True
    )
    chunks = splitter.split_documents(raw_docs)
    
    # Enforce clear source identities for LangChain's incremental record indexing
    for chunk in chunks:
        if "source" not in chunk.metadata:
            # Fallback to file path if metadata mapping fails
            chunk.metadata["source"] = chunk.metadata.get("path", "local_filesystem")

    # 3. Retrieve our thread-safe singleton storage adapters
    resources = get_rag_resources()
    v_store = resources.get_vectorstore()
    rec_mgr = resources.get_record_manager()
    
    # 4. Run the high-efficiency sync coordinator
    print("Initiating incremental indexing sync against database layer...")
    summary = index(
        docs_source=chunks,
        record_manager=rec_mgr,
        vector_store=v_store,
        cleanup="incremental",
        source_id_key="source"
    )
    
    print(f"Ingestion sync sequence completed successfully: {summary}")

if __name__ == "__main__":
    execute_ingestion()