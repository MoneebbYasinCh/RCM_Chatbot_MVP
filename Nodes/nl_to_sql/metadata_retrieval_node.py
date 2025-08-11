import os
from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv
from .state import NLToSQLState

# Load environment variables
load_dotenv()

class MetadataRetrievalNode:
    """Node for iterative LLM-driven metadata retrieval"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)
        
        # Initialize OpenAI client for embeddings
        self.openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        # Initialize Pinecone for metadata with new API
        self.pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
        self.index_name = os.getenv("PINECONE_INDEX_NAME_2", "metadata-activityfact")
        self.index = self.pc.Index(self.index_name)
    
    def _create_embedding(self, text: str) -> List[float]:
        """Create embedding for text using OpenAI"""
        response = self.openai_client.embeddings.create(
            input=text,
            model="text-embedding-3-small"
        )
        return response.data[0].embedding
    
    def _retrieve_metadata(self, query: str, top_k: int = 2) -> List[Dict[str, Any]]:
        """Retrieve top K metadata entries from Pinecone"""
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
            metadata_results = []
            for match in results.matches:
                metadata_result = {
                    "id": match.id,
                    "score": match.score,
                    "metadata": match.metadata,
                    "column_name": match.metadata.get("column_name", ""),
                    "description": match.metadata.get("description", ""),
                    "data_type": match.metadata.get("data_type", ""),
                    "table_name": match.metadata.get("table_name", ""),
                    "primary_key": match.metadata.get("primary_key", ""),
                    "foreign_key": match.metadata.get("foreign_key", "")
                }
                metadata_results.append(metadata_result)
            
            return metadata_results
            
        except Exception as e:
            print(f"Error retrieving metadata: {e}")
            return []
    
    def _create_search_descriptions(self, task: str, current_columns: List[str]) -> List[str]:
        """LLM creates atomic, non-overlapping column descriptions"""
        
        column_names = [col.get('column_name', '') for col in current_columns]
        
        prompt = f"""
        Task: {task}
        Current columns: {column_names}
        
        Create 2-3 atomic, non-overlapping column descriptions. Each description should represent exactly ONE specific column needed.
        
        RULES:
        - Each description = ONE column
        - No overlapping or redundant descriptions
        - Be specific about the column type needed
        - Focus on the exact data element required
        
        EXAMPLES:
        
        For "How many closed claims in 2025?":
        ✅ GOOD (atomic, specific):
        - "column for claim status (open/closed)"
        - "column for claim closure date"
        - "column for claim ID (for counting)"
        
        ❌ BAD (overlapping, vague):
        - "claim status and closure date columns"
        - "columns for filtering closed claims"
        - "claim identification columns"
        
        For "Show payments for procedure 99442":
        ✅ GOOD:
        - "column for procedure code"
        - "column for payment amount"
        - "column for claim ID"
        
        For "Claims by department in March":
        ✅ GOOD:
        - "column for department ID"
        - "column for claim creation date"
        - "column for claim ID"
        
        For "Patients with pending claims":
        ✅ GOOD:
        - "column for patient ID"
        - "column for claim status"
        - "column for claim ID"
        
        Return only the descriptions, one per line:
        """
        
        response = self.llm.invoke(prompt)
        descriptions = [line.strip() for line in response.content.split('\n') if line.strip()]
        return descriptions[:3]  # Limit to top 3
    
    def _check_completeness(self, task: str, columns: List[Dict]) -> bool:
        """LLM checks if we have all columns needed for the task"""
        
        column_names = [col.get('column_name', '') for col in columns]
        column_descriptions = [f"{col.get('column_name', '')}: {col.get('description', '')}" for col in columns]
        
        prompt = f"""
        Task: {task}
        Available columns: {column_names}
        Column details: {column_descriptions}
        
        Check if we have ALL the specific columns needed to answer this exact question.
        
        REQUIRED COLUMNS CHECKLIST:
        1. **MEASUREMENT COLUMN**: Do we have a column to count/measure what they're asking for?
           - For counting claims: need claim ID column
           - For summing payments: need payment amount column
           - For counting patients: need patient ID column
        
        2. **FILTER COLUMNS**: Do we have columns to filter by their criteria?
           - For "closed claims": need status column that indicates open/closed
           - For "2025": need date column (creation, closure, service date)
           - For "procedure 99442": need procedure code column
           - For "department X": need department column
        
        3. **SPECIFIC VALUE COLUMNS**: Do we have columns for any specific values mentioned?
           - Procedure codes, department IDs, status values, etc.
        
        EXAMPLES:
        - "How many closed claims in 2025?" needs: claim ID (count) + status (filter closed) + date (filter 2025)
        - "Payments for procedure 99442" needs: payment amount (sum) + procedure code (filter) + claim ID (group)
        - "Patients with pending claims" needs: patient ID (count) + status (filter pending) + claim ID (link)
        
        Do we have ALL the required columns to answer this specific question?
        
        Respond with only: YES or NO
        """
        
        response = self.llm.invoke(prompt)
        return response.content.strip().upper() == "YES"
    
    def _deduplicate_columns(self, columns: List[Dict]) -> List[Dict]:
        """Remove duplicate columns, keeping the one with highest score"""
        unique_columns = {}
        for col in columns:
            col_name = col.get('column_name', '')
            if col_name not in unique_columns or col.get('score', 0) > unique_columns[col_name].get('score', 0):
                unique_columns[col_name] = col
        
        return list(unique_columns.values())
    
    def _iterative_metadata_retrieval(self, task: str) -> List[Dict]:
        """Iteratively retrieve metadata until LLM thinks it's complete"""
        
        all_columns = []
        search_iterations = 0
        max_iterations = 5  # Prevent infinite loops
        
        print(f"Starting iterative metadata retrieval for: {task}")
        
        while search_iterations < max_iterations:
            print(f"\n--- Iteration {search_iterations + 1} ---")
            
            # Step 1: Create search descriptions
            search_descriptions = self._create_search_descriptions(task, all_columns)
            print(f"Search descriptions: {search_descriptions}")
            
            # Step 2: Retrieve top 4 columns for each description
            new_columns = []
            for description in search_descriptions:
                columns = self._retrieve_metadata(description, top_k=4)
                new_columns.extend(columns)
                col_names = [col.get('column_name', '') for col in columns]
                print(f"Retrieved {len(columns)} columns for '{description}': {col_names}")
            
            # Step 3: Add new columns to collection
            all_columns.extend(new_columns)
            all_columns = self._deduplicate_columns(all_columns)
            all_col_names = [col.get('column_name', '') for col in all_columns]
            print(f"Total columns so far: {len(all_columns)} | Names: {all_col_names}")
            
            # Step 4: Ask LLM if we have enough
            is_complete = self._check_completeness(task, all_columns)
            print(f"Completeness check: {'YES' if is_complete else 'NO'}")
            
            if is_complete:
                print("✅ Metadata retrieval complete!")
                break
            
            search_iterations += 1
        
        if search_iterations >= max_iterations:
            print("⚠️ Reached maximum iterations, stopping metadata retrieval")
        
        return all_columns
    
    def __call__(self, state: NLToSQLState) -> NLToSQLState:
        """Iterative metadata retrieval node"""
        task = state.get("task", "")
        
        if not task:
            print("No task provided for metadata retrieval")
            state["metadata_rag_results"] = []
            return state
        
        # Get columns iteratively
        retrieved_columns = self._iterative_metadata_retrieval(task)
        
        print(f"\nFinal metadata retrieval results:")
        print(f"Retrieved {len(retrieved_columns)} columns")
        for col in retrieved_columns:
            print(f"  - {col.get('column_name', '')}: {col.get('description', '')} (score: {col.get('score', 0):.3f})")
        
        state["metadata_rag_results"] = retrieved_columns
        return state 