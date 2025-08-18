from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class MetadataAnalysisNode:
    """Node for filtering metadata to only relevant columns for SQL generation"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    
    def _filter_metadata_simple(self, metadata_results: List[Dict], task: str) -> List[Dict]:
        """Simple filtering: remove unwanted columns from metadata"""
        
        if not metadata_results:
            return []
        
        prompt = f"""
        You are a metadata expert. Decide which columns should be REMOVED because they are not needed to answer the user's request.
        
        USER REQUEST:
        "{task}"
        
        AVAILABLE COLUMNS (name, type, description, distinct_count, top_3_values, unique_values, key info):
        {self._format_metadata_for_analysis(metadata_results)}
        
        INSTRUCTIONS:
        - Base your decision solely on the USER REQUEST and the provided column metadata (descriptions, data types, distinct counts, top values, keys).
        - Keep only the minimal set of columns needed to filter, aggregate, or return the requested information.
        - Consider typical needs: identifiers for counting, time fields for date filters, and categorical attributes explicitly implied by the request.
        - If the request explicitly names a column, prefer keeping it.
        - Do not assume domain rules beyond what is stated in the metadata descriptions.
        
        OUTPUT FORMAT:
        Return ONLY the column names to REMOVE, one per line. No explanations, no bullets, no extra text.
        """
        
        response = self.llm.invoke(prompt)
        columns_to_remove = [line.strip() for line in response.content.split('\n') if line.strip()]
        
        print(f"[METADATA_ANALYSIS] LLM wants to remove these columns: {columns_to_remove}")
        
        # Remove unwanted columns from metadata
        filtered_metadata = []
        for col in metadata_results:
            if col.get('column_name', '') not in columns_to_remove:
                filtered_metadata.append(col)
            else:
                print(f"[METADATA_ANALYSIS] Removing column: {col.get('column_name', '')}")
        
        return filtered_metadata
    
    def _format_metadata_for_analysis(self, metadata_results: List[Dict]) -> str:
        """Format metadata for analysis prompt"""
        if not metadata_results:
            return "No metadata available"
        
        formatted = []
        for col in metadata_results:
            col_name = col.get('column_name', '')
            description = col.get('description', '')
            data_type = col.get('data_type', '')
            primary_key = col.get('primary_key', '')
            foreign_key = col.get('foreign_key', '')
            meta_extra = col.get('metadata', {}) or {}
            distinct_count = (
                col.get('distinct_count')
                or meta_extra.get('distinct_count')
                or ''
            )
            top_3_values = (
                col.get('top_3_values')
                or meta_extra.get('top_3_values')
                or ''
            )
            unique_values = (
                col.get('unique_values')
                or meta_extra.get('unique_values')
                or ''
            )
            extras = []
            if distinct_count:
                extras.append(f"distinct_count={distinct_count}")
            if top_3_values:
                extras.append(f"top_3_values={top_3_values}")
            if unique_values:
                extras.append(f"unique_values={unique_values}")
            if primary_key:
                extras.append(f"primary_key={primary_key}")
            if foreign_key:
                extras.append(f"foreign_key={foreign_key}")
            extras_str = f" | {'; '.join(extras)}" if extras else ""
            col_info = f"- {col_name} ({data_type}): {description}{extras_str}"
            formatted.append(col_info)
        
        return "\n".join(formatted)
    
    def __call__(self, state: NLToSQLState) -> NLToSQLState:
        """Filter metadata to only relevant columns for SQL generation"""
        task = state.get("task", "")
        metadata_results = state.get("metadata_rag_results", [])
        
        print(f"[METADATA_ANALYSIS] Filtering metadata for: {task}")
        print(f"[METADATA_ANALYSIS] Available columns: {len(metadata_results)}")
        
        # Simple filtering: remove unwanted columns from metadata
        filtered_metadata = self._filter_metadata_simple(metadata_results, task)
        
        print(f"[METADATA_ANALYSIS] Removed unwanted columns, kept {len(filtered_metadata)} relevant columns")
        
        # Update state with filtered metadata
        state["metadata_analysis"] = {
            "filtered_metadata": filtered_metadata,
            "original_metadata_count": len(metadata_results),
            "filtered_metadata_count": len(filtered_metadata)
        }
        
        return state
