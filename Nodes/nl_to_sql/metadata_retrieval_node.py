import os
from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from openai import OpenAI
from pinecone import Pinecone
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError
import time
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
        
        # Local storage for metadata results to avoid concurrent state writes
        self._local_metadata_results = None
        self._local_metadata_ready = False
        self._local_task = None
        
        # Determine optimal worker counts for parallel execution
        self.max_llm_workers = min(5, os.cpu_count() or 4)  # Limit LLM workers
        self.max_search_workers = min(10, (os.cpu_count() or 4) * 2)  # More workers for I/O bound operations
    
    def _create_embedding(self, text: str) -> List[float]:
        """Create embedding for text using OpenAI"""
        response = self.openai_client.embeddings.create(
            input=text,
            model="text-embedding-3-small"
        )
        return response.data[0].embedding
    
    def _retrieve_metadata(self, query: str, top_k: int = 2, max_retries: int = 3) -> List[Dict[str, Any]]:
        """Retrieve top K metadata entries from Pinecone with retry logic"""
        for attempt in range(max_retries):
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
                if attempt < max_retries - 1:
                    print(f"Attempt {attempt + 1} failed for query '{query}': {e}. Retrying...")
                    time.sleep(0.5 * (attempt + 1))  # Exponential backoff
                    continue
                else:
                    print(f"All {max_retries} attempts failed for query '{query}': {e}")
                    return []
        
        return []
    
    def _extract_user_specified_columns(self, task: str) -> List[str]:
        """Extract column names that the user explicitly mentions in the task"""
        task_lower = task.lower()
        specified_columns = []
        
        # Check for explicit column mentions
        if 'lastactiondate' in task_lower or 'last action date' in task_lower:
            specified_columns.append('LASTACTIONDATE')
        if 'closedpostdate' in task_lower or 'closed post date' in task_lower:
            specified_columns.append('CLOSEDPOSTDATE')
        if 'postdate' in task_lower or 'post date' in task_lower:
            specified_columns.append('POSTDATE')
        if 'fromdate' in task_lower or 'from date' in task_lower:
            specified_columns.append('FROMDATE')
        if 'procedurecode' in task_lower or 'procedure code' in task_lower:
            specified_columns.append('PROCEDURECODE')
        if 'claimid' in task_lower or 'claim id' in task_lower:
            specified_columns.append('CLAIMID')
        
        return specified_columns

    def _ensure_user_specified_columns(self, task: str, all_columns: List[Dict]) -> List[Dict]:
        """Ensure that user-specified columns are included in the results"""
        specified_columns = self._extract_user_specified_columns(task)
        if not specified_columns:
            return all_columns
        
        # Get existing column names
        existing_names = {col.get('column_name', '').upper() for col in all_columns}
        
        # Load full metadata to get missing columns
        full_metadata = self._load_full_metadata_from_csv()
        
        # Add missing user-specified columns
        for col_name in specified_columns:
            if col_name not in existing_names:
                # Find the column in full metadata
                for col in full_metadata:
                    if col.get('column_name', '').upper() == col_name:
                        # Add with a high score to indicate it's user-specified
                        col_copy = col.copy()
                        col_copy['score'] = 0.9  # High score for user-specified
                        col_copy['id'] = f'user_specified_{col_name.lower()}'
                        all_columns.append(col_copy)
                        print(f"Added user-specified column: {col_name}")
                        break
        
        return all_columns

    def _load_full_metadata_from_csv(self) -> List[Dict[str, Any]]:
        """Load full metadata from Data/MetaData_ACTIVITYFACT.csv"""
        try:
            repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
            csv_path = os.path.join(repo_root, "Data", "MetaData_ACTIVITYFACT.csv")
            if not os.path.exists(csv_path):
                return []
            
            import csv
            results = []
            with open(csv_path, newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    results.append({
                        "column_name": (row.get("COLUMNNAME", "") or "").strip(),
                        "description": (row.get("DESCRIPTION", "") or "").strip(),
                        "data_type": (row.get("DATATYPE", "") or "").strip(),
                        "table_name": (row.get("TABLE NAME", "") or "").strip(),
                        "primary_key": (row.get("PRIMARYKEY", "") or "").strip(),
                        "foreign_key": (row.get("FOREIGNKEY", "") or "").strip(),
                    })
            return [col for col in results if col.get("column_name")]
        except Exception as e:
            print(f"Error loading full metadata: {e}")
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
        - CRITICAL: When user mentions status terms like "billed", "closed", "open", "pending", 
          ALWAYS include a description for status/transaction status columns
        - CRITICAL: When status is involved → include "last action date" (for status actions)
        - CRITICAL: When service/charge dates are involved → include "service date" (for when services occurred)
        - CRITICAL: When transaction posting is involved → include "transaction posting date" (for when transactions were posted)
        - **CRITICAL: Read Metadata Descriptions**: The metadata descriptions contain business rules and usage guidelines
        - Column descriptions explain WHEN and HOW to use each column
        - They specify relationships between columns (e.g., "use LASTACTIONDATE when TRANSACTIONSTATUS is involved")
        - ALWAYS consider the metadata descriptions when creating search descriptions
        
        EXAMPLES:
        
        For "How many closed claims in 2025?":
        ✅ GOOD (atomic, specific):
        - "column for claim status (open/closed)"
        - "column for claim closure date"
        - "column for claim ID (for counting)"
        
        For "claims billed in 2025":
        ✅ GOOD (atomic, specific):
        - "column for transaction status (billed/closed/pending)"
        - "column for last action date (when status actions occur)"
        - "column for claim ID (for counting)"
        
        For "adjustments in 2025":
        ✅ GOOD (atomic, specific):
        - "column for adjustment amounts"
        - "column for service date (when services occurred)"
        - "column for department (for grouping)"
        
        For "claims posted in 2025":
        ✅ GOOD (atomic, specific):
        - "column for transaction posting date (when transactions were posted)"
        - "column for claim ID (for counting)"
        - "column for department (for grouping)"
        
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
        
        For "claims billed in 2025":
        ✅ GOOD:
        - "column for transaction status (billed/closed/pending)"
        - "column for claim billing date"
        - "column for claim ID (for counting)"
        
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
        
        CRITICAL: READ METADATA DESCRIPTIONS.
        The metadata descriptions contain important business rules and usage guidelines:
        - Column descriptions explain WHEN and HOW to use each column
        - They specify relationships between columns (e.g., "use LASTACTIONDATE when TRANSACTIONSTATUS is involved")
        - They indicate the business purpose and context for each column
        - ALWAYS check the metadata descriptions when determining if we have the right columns
        
        REQUIRED COLUMNS CHECKLIST:
        1. **MEASUREMENT COLUMN**: Do we have a column to count/measure what they're asking for?
           - For counting claims: need claim ID column
           - For summing payments: need payment amount column
           - For counting patients: need patient ID column
        
        2. **FILTER COLUMNS**: Do we have columns to filter by their criteria?
           - For "closed claims": need status column that indicates open/closed
           - For "billed claims": need transaction status column (TRANSACTIONSTATUS)
           - For "2025": need date column (creation, closure, service date)
           - For "procedure 99442": need procedure code column
           - For "department X": need department column
        
        3. **SPECIFIC VALUE COLUMNS**: Do we have columns for any specific values mentioned?
           - Procedure codes, department IDs, status values, etc.
        
        EXAMPLES:
        - "How many closed claims in 2025?" needs: claim ID (count) + status (filter closed) + date (filter 2025)
        - "claims billed in 2025" needs: claim ID (count) + transaction status (filter billed) + date (filter 2025)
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
        """Iteratively retrieve metadata until LLM thinks it's complete - runs all iterations in parallel"""
        
        print(f"Starting parallel iterative metadata retrieval for: {task}")
        start_time = time.time()
        
        # Create all 5 iterations worth of search descriptions upfront
        all_search_descriptions = []
        current_columns = []
        
        # Generate search descriptions for all iterations in parallel
        print("Generating search descriptions for all iterations in parallel...")
        with ThreadPoolExecutor(max_workers=self.max_llm_workers) as executor:
            # Submit all 5 iterations worth of search description generation
            future_to_iteration = {
                executor.submit(self._create_search_descriptions, task, current_columns): i 
                for i in range(5)
            }
            
            # Collect all search descriptions with timeout
            for future in as_completed(future_to_iteration):
                iteration = future_to_iteration[future]
                try:
                    descriptions = future.result(timeout=30)  # 30 second timeout per iteration
                    all_search_descriptions.extend(descriptions)
                    print(f"Iteration {iteration + 1} generated {len(descriptions)} search descriptions")
                except TimeoutError:
                    print(f"Timeout generating search descriptions for iteration {iteration + 1}")
                except Exception as e:
                    print(f"Error generating search descriptions for iteration {iteration + 1}: {e}")
        
        print(f"Generated {len(all_search_descriptions)} total search descriptions across all iterations")
        
        if not all_search_descriptions:
            print("⚠️ No search descriptions generated, falling back to basic metadata retrieval")
            # Fallback: get some basic columns
            basic_columns = self._retrieve_metadata(task, 10)
            return self._ensure_user_specified_columns(task, basic_columns)
        
        # Run all vector searches in parallel using ThreadPoolExecutor
        all_columns = []
        print(f"Executing {len(all_search_descriptions)} vector searches in parallel...")
        
        with ThreadPoolExecutor(max_workers=self.max_search_workers) as executor:
            # Submit all search tasks for all descriptions
            future_to_description = {
                executor.submit(self._retrieve_metadata, description, 4): description 
                for description in all_search_descriptions
            }
            
            # Collect results as they complete with timeout
            completed_searches = 0
            for future in as_completed(future_to_description):
                description = future_to_description[future]
                try:
                    columns = future.result(timeout=45)  # 45 second timeout per search
                    all_columns.extend(columns)
                    col_names = [col.get('column_name', '') for col in columns]
                    completed_searches += 1
                    print(f"Completed search {completed_searches}/{len(all_search_descriptions)} for '{description}': {len(columns)} columns")
                except TimeoutError:
                    print(f"Timeout retrieving metadata for '{description}'")
                except Exception as e:
                    print(f"Error retrieving metadata for '{description}': {e}")
                    # Continue with other results even if one fails
        
        print(f"Completed {completed_searches}/{len(all_search_descriptions)} searches successfully")
        
        # Deduplicate columns, keeping the one with highest score
        all_columns = self._deduplicate_columns(all_columns)
        
        # Ensure user-specified columns are included
        all_columns = self._ensure_user_specified_columns(task, all_columns)
        
        all_col_names = [col.get('column_name', '') for col in all_columns]
        print(f"Total columns retrieved: {len(all_columns)} | Names: {all_col_names}")
        
        # Final completeness check
        is_complete = self._check_completeness(task, all_columns)
        print(f"Final completeness check: {'YES' if is_complete else 'NO'}")
        
        # Generate and display performance summary
        performance_summary = self._get_performance_summary(start_time, len(all_search_descriptions), completed_searches, len(all_columns))
        print(performance_summary)
        
        if is_complete:
            print("✅ Parallel metadata retrieval complete!")
        else:
            print("⚠️ Parallel metadata retrieval completed, but LLM indicates more columns may be needed")
        
        return all_columns
    
    def _get_performance_summary(self, start_time: float, total_descriptions: int, completed_searches: int, total_columns: int) -> str:
        """Generate a performance summary for the parallel execution"""
        elapsed_time = time.time() - start_time
        success_rate = (completed_searches / total_descriptions * 100) if total_descriptions > 0 else 0
        columns_per_second = total_columns / elapsed_time if elapsed_time > 0 else 0
        
        summary = f"""
        🚀 PARALLEL METADATA RETRIEVAL PERFORMANCE SUMMARY:
        ⏱️  Total Time: {elapsed_time:.2f} seconds
        📊 Success Rate: {success_rate:.1f}% ({completed_searches}/{total_descriptions} searches)
        🔍 Total Columns Retrieved: {total_columns}
        ⚡ Performance: {columns_per_second:.1f} columns/second
        🧵 Workers Used: LLM={self.max_llm_workers}, Search={self.max_search_workers}
        """
        return summary
    
    def __call__(self, state: NLToSQLState) -> Dict[str, Any]:
        """Iterative metadata retrieval node - stores results locally until KPI path completes"""
        task = state.get("task", "")

        # If this is a different task, clear local cache
        if self._local_task != task:
            self._local_metadata_results = None
            self._local_metadata_ready = False
            self._local_task = task

        # Fast path: if metadata already computed locally, return empty dict (don't write to state yet)
        if self._local_metadata_ready and self._local_metadata_results is not None:
            return {}

        # If no task, return empty
        if not task:
            print("No task provided for metadata retrieval")
            self._local_metadata_results = []
            self._local_metadata_ready = True
            return {}

        # Get columns iteratively and store locally
        retrieved_columns = self._iterative_metadata_retrieval(task)

        print(f"\nFinal metadata retrieval results:")
        print(f"Retrieved {len(retrieved_columns)} columns")
        for col in retrieved_columns:
            print(f"  - {col.get('column_name', '')}: {col.get('description', '')} (score: {col.get('score', 0):.3f})")

        # Store results locally, don't write to state yet
        self._local_metadata_results = retrieved_columns
        self._local_metadata_ready = True
        
        # Return empty dict - we'll write to state when called from the join point
        return {}

    def get_local_results(self) -> Dict[str, Any]:
        """Get locally stored metadata results - called from join point"""
        if self._local_metadata_ready and self._local_metadata_results is not None:
            return {
                "metadata_rag_results": self._local_metadata_results,
                "metadata_ready": True
            }
        return {"metadata_rag_results": [], "metadata_ready": False}