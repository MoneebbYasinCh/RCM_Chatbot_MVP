from typing import Dict, Any, List, TypedDict, Annotated
from langchain_core.messages import BaseMessage
import operator

class NLToSQLState(TypedDict):
    """State for NL-to-SQL subgraph workflow"""
    messages: Annotated[List[BaseMessage], operator.add]
    task: str  # The original task/query
    kpi_rag_results: List[Dict[str, Any]]  # Results from KPI RAG retrieval
    metadata_rag_results: List[Dict[str, Any]]  # Results from metadata RAG retrieval
    metadata_analysis: Dict[str, Any]  # Results from metadata analysis (filtered metadata, intent analysis)
    llm_check_result: Dict[str, Any]  # Result from LLM checker (decision_type: str)
    kpi_editor_result: Dict[str, Any]  # Result from KPI editor (edited_sql: str)
    sql_query: str  # Generated SQL query
    sql_check_result: Dict[str, Any]  # Result from SQL checker/corrector
    final_response: str  # Final response to return 