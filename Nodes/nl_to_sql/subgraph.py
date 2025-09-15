from langgraph.graph import StateGraph, START, END
from .state import NLToSQLState
from .connector_node import ConnectorNode
from .kpi_retrieval_node import KPIRetrievalNode
from .llm_checker_node import LLMCheckerNode
from .kpi_editor_node import KPIEditorNode
from .metadata_retrieval_node import MetadataRetrievalNode
from .metadata_join_node import create_metadata_join_node

from .sql_generator_node import SQLGeneratorNode
from .sql_checker_node import SQLCheckerNode

def create_nl_to_sql_subgraph():
    """
    Create the NL-to-SQL subgraph with intelligent KPI decision making
    
    New Flow:
    1. connector → (kpi_retrieval || metadata_retrieval) in parallel
    2. kpi_retrieval → llm_checker (intelligent decision maker)
    3. llm_checker →
       - perfect_match → END (use KPI SQL directly)
       - needs_minor_edit → metadata_join → kpi_editor → END (use edited KPI SQL)
       - not_relevant → metadata_join → sql_generator → sql_checker → END
    4. metadata_join processes and adds metadata to state before KPI editor runs
    5. kpi_editor uses processed metadata to make intelligent adjustments to KPI SQL
    """
    
    # Initialize nodes
    connector = ConnectorNode()
    kpi_retrieval = KPIRetrievalNode()
    llm_checker = LLMCheckerNode()
    kpi_editor = KPIEditorNode()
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
    workflow.add_node("kpi_editor", kpi_editor)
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
    
    # Conditional routing based on LLM checker intelligent decision
    # - perfect_match: end subgraph using KPI SQL directly
    # - needs_minor_edit: go to metadata join first, then KPI editor
    # - not_relevant: proceed to metadata join, then SQL generation
    workflow.add_conditional_edges(
        "llm_checker",
        route_based_on_llm_decision,
        {
            "perfect_match": END,
            "needs_minor_edit": "metadata_join",
            "not_relevant": "metadata_join"
        }
    )
    
    # From metadata_join, route based on the original LLM decision
    workflow.add_conditional_edges(
        "metadata_join",
        route_after_metadata_join,
        {
            "needs_minor_edit": "kpi_editor",
            "not_relevant": "sql_generator"
        }
    )
    
    # KPI editor goes directly to END after editing
    workflow.add_edge("kpi_editor", END)
    
    # SQL generation path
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
            "kpi_editor_result": nl_to_sql_state.get("kpi_editor_result", {}),
            "sql_query": nl_to_sql_state.get("sql_query", ""),
            "sql_check_result": nl_to_sql_state.get("sql_check_result", {}),
            "final_response": nl_to_sql_state.get("final_response", "")
        }
        

        
        # Run the subgraph
        result = compiled_graph.invoke(subgraph_state)
        
        # Update the main state with subgraph results
        if "nl_to_sql_state" not in state:
            state["nl_to_sql_state"] = {}
        
        state["nl_to_sql_state"].update({
            "task": result.get("task", nl_to_sql_state.get("task", "")),  # Preserve task
            "kpi_rag_results": result.get("kpi_rag_results", []),
            "metadata_rag_results": result.get("metadata_rag_results", []),
            "metadata_analysis": result.get("metadata_analysis", {}),
            "llm_check_result": result.get("llm_check_result", {}),
            "kpi_editor_result": result.get("kpi_editor_result", {}),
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
            if k not in ("task", "kpi_rag_results", "metadata_rag_results", "metadata_analysis", "llm_check_result", "kpi_editor_result", "sql_query", "sql_check_result", "final_response", "messages"):
                state[k] = v
        
        return state
    
    return nl_to_sql_wrapper

def route_based_on_llm_decision(state: NLToSQLState) -> str:
    """
    Route based on the intelligent decision made by the LLM checker
    
    Args:
        state: Current state containing llm_check_result
        
    Returns:
        Next node name based on decision_type
    """
    llm_check_result = state.get("llm_check_result", {})
    decision_type = llm_check_result.get("decision_type", "not_relevant")
    
    # Route based on the intelligent decision
    if decision_type == "perfect_match":
        return "perfect_match"
    elif decision_type == "needs_minor_edit":
        return "needs_minor_edit"
    else:  # not_relevant or any other case
        return "not_relevant"

def route_after_metadata_join(state: NLToSQLState) -> str:
    """
    Route after metadata join based on the original LLM decision
    
    Args:
        state: Current state containing llm_check_result
        
    Returns:
        Next node name based on the original decision_type
    """
    llm_check_result = state.get("llm_check_result", {})
    decision_type = llm_check_result.get("decision_type", "not_relevant")
    
    # Now that metadata is ready, route to the appropriate path
    if decision_type == "needs_minor_edit":
        return "needs_minor_edit"
    else:  # not_relevant or any other case
        return "not_relevant" 