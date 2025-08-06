import os
from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv
from .state import NLToSQLState

# Load environment variables
load_dotenv()

class KPIRetrievalNode:
    """Node for retrieving from KPI RAG using Pinecone"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)
        
        # Initialize OpenAI client for embeddings
        self.openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        # Initialize Pinecone with new API
        self.pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
        self.index_name = os.getenv("PINECONE_INDEX_NAME", "kpis-activityfact")
        self.index = self.pc.Index(self.index_name)
    
    def _create_embedding(self, text: str) -> List[float]:
        """Create embedding for text using OpenAI"""
        response = self.openai_client.embeddings.create(
            input=text,
            model="text-embedding-3-small"
        )
        return response.data[0].embedding
    
    def _retrieve_kpis(self, query: str, top_k: int = 1) -> List[Dict[str, Any]]:
        """Retrieve top K relevant KPIs from Pinecone"""
        try:
            # Create embedding for the query
            query_embedding = self._create_embedding(query)
            
            # Query Pinecone index
            results = self.index.query(
                vector=query_embedding,
                top_k=top_k,
                include_metadata=True
            )
            
            # Process results
            kpi_results = []
            for match in results.matches:
                kpi_result = {
                    "id": match.id,
                    "score": match.score,
                    "metadata": match.metadata,
                    "report": match.metadata.get("report", ""),
                    "metric": match.metadata.get("metric", ""),
                    "description": match.metadata.get("description", ""),
                    "sql_query": match.metadata.get("sql_query", ""),
                    "table_columns": match.metadata.get("table_columns", "")
                }
                kpi_results.append(kpi_result)
            
            return kpi_results
            
        except Exception as e:
            print(f"Error retrieving KPIs: {e}")
            return []
    
    def __call__(self, state: NLToSQLState) -> NLToSQLState:
        """Retrieve relevant KPIs from KPI RAG"""
        task = state.get("task", "")
        
        if not task:
            print("No task provided for KPI retrieval")
            state["kpi_rag_results"] = []
            return state
        
        print(f"Retrieving KPIs for task: {task}")
        
        # Retrieve top 1 KPI from Pinecone
        kpi_results = self._retrieve_kpis(task, top_k=1)
        
        if kpi_results:
            top_kpi = kpi_results[0]
            print(f"Found KPI: {top_kpi['metric']} (score: {top_kpi['score']:.3f})")
            print(f"Report: {top_kpi['report']}")
            print(f"Description: {top_kpi['description']}")
        else:
            print("No KPIs found for the given task")
        
        state["kpi_rag_results"] = kpi_results
        return state 
        