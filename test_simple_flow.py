import os
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from Nodes.orchestrator import create_orchestrator

# Load environment variables
load_dotenv()

def test_orchestrator():
    """Test just the orchestrator logic without the full graph"""
    
    # Create the orchestrator
    orchestrator = create_orchestrator()
    
    # Test input
    test_input = "what is the charges by DOS, retrieve and tell"
    
    print(f"Testing orchestrator with input: {test_input}")
    print("=" * 50)
    
    # Create initial state
    state = {
        "messages": [HumanMessage(content=test_input)],
        "nl_to_sql_queue": [],
        "nl_to_sql_state": {},
        "orchestration": {},
        "main_task_queue": [],
        "completed_tasks": [],
        "workflow_status": "",
        "snowflake_results": {},
        "final_response": ""
    }
    
    try:
        # Run the orchestrator
        result = orchestrator(state)
        
        print("Orchestrator execution completed!")
        print("=" * 50)
        
        # Check what we got back
        print("Result keys:", list(result.keys()))
        
        # Check orchestration
        orchestration = result.get("orchestration", {})
        if orchestration:
            print("Orchestration found:")
            print("  Original input:", orchestration.get("original_input"))
            print("  Task category:", orchestration.get("task_category"))
            print("  Decomposed tasks:", len(orchestration.get("decomposed_tasks", [])))
            for i, task in enumerate(orchestration.get("decomposed_tasks", [])):
                print(f"    Task {i+1}: {task.get('description', '')}")
                print(f"      Tools: {task.get('tools', [])}")
        
        # Check NL-to-SQL queue
        nl_to_sql_queue = result.get("nl_to_sql_queue", [])
        print(f"NL-to-SQL Queue length: {len(nl_to_sql_queue)}")
        for i, task in enumerate(nl_to_sql_queue):
            print(f"  Queue Task {i+1}: {task.get('description', '')}")
            print(f"    Tools: {task.get('tools', [])}")
        
        # Check messages
        messages = result.get("messages", [])
        print(f"Number of messages: {len(messages)}")
        for i, msg in enumerate(messages):
            print(f"Message {i}: {type(msg)} - {msg.content[:100]}...")
        
    except Exception as e:
        print(f"Error during orchestrator execution: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_orchestrator() 