from langgraph.graph import StateGraph, START, END
from .state import NLToSQLState
from .connector_node import ConnectorNode
from .kpi_retrieval_node import KPIRetrievalNode
from .llm_checker_node import LLMCheckerNode
from .metadata_retrieval_node import MetadataRetrievalNode
from .metadata_join_node import create_metadata_join_node

from .sql_generator_node import SQLGeneratorNode
from .sql_checker_node import SQLCheckerNode

def create_nl_to_sql_subgraph():
    """
    Create the NL-to-SQL subgraph with graph-level parallel retrieval and join
    
    New Flow:
    1. connector → (kpi_retrieval || metadata_retrieval) in parallel
    2. kpi_retrieval → llm_checker
    3. llm_checker →
       - exit → END (use KPI SQL directly)
       - continue → sql_generator (JOIN: requires metadata_retrieval to have completed)
    4. sql_generator → sql_checker → END
    """
    
    # Initialize nodes
    connector = ConnectorNode()
    kpi_retrieval = KPIRetrievalNode()
    llm_checker = LLMCheckerNode()
    metadata_retrieval = MetadataRetrievalNode()
    metadata_join = create_metadata_join_node(metadata_retrieval)
    sql_generator = SQLGeneratorNode()
    sql_checker = SQLCheckerNode()
    
    # Create the subgraph
    workflow = StateGraph(NLToSQLState)
    
    # Add nodes
    workflow.add_node("connector", connector)
    workflow.add_node("kpi_retrieval", kpi_retrieval)
    workflow.add_node("llm_checker", llm_checker)
    workflow.add_node("metadata_retrieval", metadata_retrieval)
    workflow.add_node("metadata_join", metadata_join)
    workflow.add_node("sql_generator", sql_generator)
    workflow.add_node("sql_checker", sql_checker)
    
    # Add edges (graph-level parallel: KPI + Metadata start together)
    workflow.add_edge(START, "connector")
    workflow.add_edge("connector", "kpi_retrieval")
    workflow.add_edge("connector", "metadata_retrieval")
    
    # KPI path to checker
    workflow.add_edge("kpi_retrieval", "llm_checker")
    
    # Conditional routing based on LLM checker result
    # - If exit: end subgraph using KPI SQL
    # - If continue: proceed to metadata join, then SQL generation
    workflow.add_conditional_edges(
        "llm_checker",
        should_continue_to_sql,
        {
            "continue": "metadata_join",
            "exit": END
        }
    )
    
    # Metadata join writes results to state, then SQL generation
    workflow.add_edge("metadata_join", "sql_generator")
    workflow.add_edge("sql_generator", "sql_checker")
    workflow.add_edge("sql_checker", END)
    
    compiled_graph = workflow.compile()
    
    # Create a wrapper that handles state conversion
    def nl_to_sql_wrapper(state):
        """
        Wrapper to handle state conversion between RCMState and NLToSQLState
        """
        # Extract NL-to-SQL specific state from RCMState
        nl_to_sql_state = state.get("nl_to_sql_state", {})
        
        # Create NLToSQLState from the main state
        subgraph_state = {
            "messages": state.get("messages", []),
            "task": nl_to_sql_state.get("task", ""),
            "kpi_rag_results": nl_to_sql_state.get("kpi_rag_results", []),
            "metadata_rag_results": nl_to_sql_state.get("metadata_rag_results", []),
            "metadata_analysis": nl_to_sql_state.get("metadata_analysis", {}),
            "llm_check_result": nl_to_sql_state.get("llm_check_result", {}),
            "sql_query": nl_to_sql_state.get("sql_query", ""),
            "sql_check_result": nl_to_sql_state.get("sql_check_result", {}),
            "final_response": nl_to_sql_state.get("final_response", "")
        }
        
        print(f"[NL-TO-SQL WRAPPER] Task from state: {nl_to_sql_state.get('task', '')}")
        print(f"[NL-TO-SQL WRAPPER] Current task: {subgraph_state['task']}")
        print(f"[NL-TO-SQL WRAPPER] Full nl_to_sql_state: {nl_to_sql_state}")
        
        print(f"[NL-TO-SQL WRAPPER] Input state: {subgraph_state}")
        
        # Run the subgraph
        result = compiled_graph.invoke(subgraph_state)
        
        print(f"[NL-TO-SQL WRAPPER] Subgraph result: {result}")
        
        # Update the main state with subgraph results
        if "nl_to_sql_state" not in state:
            state["nl_to_sql_state"] = {}
        
        state["nl_to_sql_state"].update({
            "task": result.get("task", nl_to_sql_state.get("task", "")),  # Preserve task
            "kpi_rag_results": result.get("kpi_rag_results", []),
            "metadata_rag_results": result.get("metadata_rag_results", []),
            "metadata_analysis": result.get("metadata_analysis", {}),
            "llm_check_result": result.get("llm_check_result", {}),
            "sql_query": result.get("sql_query", ""),
            "sql_check_result": result.get("sql_check_result", {}),
            "final_response": result.get("final_response", "")
        })
        
        # Update messages if any were added (but avoid duplicates)
        if "messages" in result and result["messages"]:
            # Only add new messages, not replace all
            current_messages = state.get("messages", [])
            new_messages = result["messages"]
            
            # Only add messages that aren't already in the state
            for msg in new_messages:
                if msg not in current_messages:
                    current_messages.append(msg)
            
            state["messages"] = current_messages
        
        # Merge all other keys from subgraph result into main state
        # This preserves any new keys added by downstream nodes (like redshift_results)
        for k, v in result.items():
            if k not in ("task", "kpi_rag_results", "metadata_rag_results", "metadata_analysis", "llm_check_result", "sql_query", "sql_check_result", "final_response", "messages"):
                state[k] = v
        
        return state
    
    return nl_to_sql_wrapper

def should_continue_to_sql(state: NLToSQLState) -> str:
    """
    Determine if we should continue to SQL generation or exit
    
    Args:
        state: Current state
        
    Returns:
        Next node name
    """
    llm_check_result = state.get("llm_check_result", {})
    should_exit = llm_check_result.get("should_exit", False)
    
    # If should_exit is True, exit subgraph and go to Snowflake
    # If should_exit is False, continue to metadata retrieval and SQL generation
    return "exit" if should_exit else "continue" 