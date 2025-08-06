from typing import Dict, Any, List, TypedDict, Annotated
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.graph import START
from Nodes.orchestrator import create_orchestrator
from Nodes.nl_to_sql import create_nl_to_sql_subgraph
from Nodes.redshift_node import create_redshift_node
from Nodes.insight_gen import create_insight_gen_node
from Nodes.dual_query_executor import create_dual_query_executor
import operator
from State.rcm_state import RCMState

def create_rcm_graph():
    """
    Create the RCM workflow graph using default model and temperature.
    """
    
    # Initialize components
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)
    orchestrator = create_orchestrator()
    nl_to_sql_subgraph = create_nl_to_sql_subgraph()
    dual_query_executor = create_dual_query_executor()
    redshift_node = create_redshift_node()
    insight_gen_node = create_insight_gen_node()
    
    # Create the workflow graph
    workflow = StateGraph(RCMState)
    
    # Add nodes
    workflow.add_node("orchestrator", orchestrator)
    workflow.add_node("nl_to_sql", nl_to_sql_subgraph)
    workflow.add_node("dual_query", dual_query_executor)
    workflow.add_node("redshift", redshift_node)
    workflow.add_node("insight_gen", insight_gen_node)
    
    # Add edges
    workflow.add_edge(START, "orchestrator")
    workflow.add_conditional_edges(
        "orchestrator",
        should_route_to_subgraph,
        {
            "nl_to_sql": "nl_to_sql",
            "complete": END
        }
    )
    workflow.add_edge("nl_to_sql", "dual_query")
    workflow.add_edge("dual_query", "redshift")
    workflow.add_edge("redshift", "insight_gen")
    workflow.add_edge("insight_gen", END)
    
    # Set entry point
    workflow.set_entry_point("orchestrator")
    
    return workflow.compile()

def should_route_to_subgraph(state: RCMState) -> str:
    """
    Determine which subgraph to route to based on queue status
    """
    nl_to_sql_queue = state.get("nl_to_sql_queue", [])
    print(f"[GRAPH ROUTING] NL-to-SQL Queue: {nl_to_sql_queue}")
    
    if nl_to_sql_queue:
        # Initialize NL-to-SQL internal state if not already done
        if not state.get("nl_to_sql_state"):
            current_task = nl_to_sql_queue[0]
            task_description = current_task.get("description", "")
            
            state["nl_to_sql_state"] = {
                "status": "active",
                "current_task": current_task,
                "internal_queue": ["kpi_retrieval", "llm_checker", "metadata_retrieval", "sql_generator", "sql_checker"],
                "current_step": 0,
                "step_results": {},
                "task": task_description,  # Pass task description to NL-to-SQL subgraph
                "kpi_rag_results": [],
                "metadata_rag_results": [],
                "llm_check_result": {},
                "sql_query": "",
                "sql_check_result": {},
                "final_response": ""
            }
            print(f"[GRAPH ROUTING] Initialized NL-to-SQL state with task: {task_description}")
            print(f"[GRAPH ROUTING] Full nl_to_sql_state: {state['nl_to_sql_state']}")
        return "nl_to_sql"
    else:
        # No tasks in any queue, workflow is complete
        state["workflow_status"] = "complete"
        print(f"[GRAPH ROUTING] No tasks in queue, workflow complete")
        return "complete" 