from typing import Dict, Any, List, TypedDict, Annotated
from langchain_core.messages import BaseMessage
import operator

class RCMState(TypedDict):
    """State for RCM chatbot workflow with queue-based subgraph system"""
    messages: Annotated[List[BaseMessage], operator.add]
    
    # Main orchestration
    orchestration: Dict[str, Any]
    
    # Main task queue from orchestrator
    main_task_queue: List[Dict[str, Any]]
    
    # Subgraph-specific queues
    nl_to_sql_queue: List[Dict[str, Any]]
    
    # Subgraph internal states
    nl_to_sql_state: Dict[str, Any]  # Internal state for NL-to-SQL subgraph
    
    # Completed tasks
    completed_tasks: List[Dict[str, Any]]
    
    # Database results
    snowflake_results: Dict[str, Any]
    redshift_results: Dict[str, Any]  # Redshift query results
    
    # Dual query results
    dual_query_results: Dict[str, Any]
    dual_query_analysis: str
    
    # Error handling
    error_message: str
    
    # Multi-task data aggregation
    aggregated_data: List[Dict[str, Any]]  # Store data from multiple tasks
    task_results: Dict[str, Any]  # Store results from each completed task
    
    # Insights
    insights: Dict[str, Any]
    
    # Final response
    final_response: str
    
    # Workflow status
    workflow_status: str  # "active", "complete", "error"