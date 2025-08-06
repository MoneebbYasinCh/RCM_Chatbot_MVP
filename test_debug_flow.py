import os
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from WorkFlow.graph import create_rcm_graph

# Load environment variables
load_dotenv()

def test_flow():
    """Test the RCM flow with a data query"""
    
    # Create the graph
    graph = create_rcm_graph()
    
    # Test input
    test_input = "what is the charges by DOS, retrieve and tell"
    
    print(f"Testing with input: {test_input}")
    print("=" * 50)
    
    # Invoke the graph
    config = {"configurable": {"thread_id": "test_session"}}
    inputs = {"messages": [HumanMessage(content=test_input)]}
    
    try:
        result = graph.invoke(inputs, config)
        
        print("Graph execution completed!")
        print("=" * 50)
        
        # Check what we got back
        print("Result keys:", list(result.keys()))
        
        # Check for Snowflake results
        snowflake_results = result.get("snowflake_results", {})
        if snowflake_results:
            print("Snowflake results found!")
            print("Status:", snowflake_results.get("status"))
            print("Row count:", snowflake_results.get("row_count", 0))
            if "data" in snowflake_results:
                data = snowflake_results["data"]
                print("Data type:", type(data))
                if hasattr(data, 'shape'):
                    print("Data shape:", data.shape)
                    print("Columns:", list(data.columns))
        
        # Check messages
        messages = result.get("messages", [])
        print(f"Number of messages: {len(messages)}")
        for i, msg in enumerate(messages):
            print(f"Message {i}: {type(msg)} - {msg.content[:100]}...")
        
        # Check orchestration
        orchestration = result.get("orchestration", {})
        if orchestration:
            print("Orchestration found:")
            print("  Original input:", orchestration.get("original_input"))
            print("  Task category:", orchestration.get("task_category"))
            print("  Decomposed tasks:", len(orchestration.get("decomposed_tasks", [])))
        
        # Check NL-to-SQL state
        nl_to_sql_state = result.get("nl_to_sql_state", {})
        if nl_to_sql_state:
            print("NL-to-SQL state found:")
            print("  Task:", nl_to_sql_state.get("task"))
            print("  SQL Query:", nl_to_sql_state.get("sql_query"))
            print("  LLM Check Result:", nl_to_sql_state.get("llm_check_result"))
        
    except Exception as e:
        print(f"Error during graph execution: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_flow() 