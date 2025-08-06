from typing import Dict, Any
from .state import NLToSQLState
from langchain_core.messages import HumanMessage

class ConnectorNode:
    """Node that transfers task from main state to subgraph internal state"""
    
    def __call__(self, state: NLToSQLState) -> NLToSQLState:
        """
        Transfer task from main state to subgraph state
        
        Args:
            state: Current subgraph state
            
        Returns:
            Updated state with task properly set
        """
        # Get the task from the main state (if available)
        messages = state.get("messages", [])
        
        # Extract task from the latest message if no task is set
        if not state.get("task") and messages:
            latest_message = messages[-1]
            if hasattr(latest_message, 'content'):
                task = latest_message.content
                print(f"[CONNECTOR] Setting task from message: {task}")
                state["task"] = task
        
        # If we still don't have a task, try to get it from the main state
        if not state.get("task"):
            # Look for the original user query in messages
            for msg in messages:
                if isinstance(msg, HumanMessage):
                    task = msg.content
                    print(f"[CONNECTOR] Setting task from HumanMessage: {task}")
                    state["task"] = task
                    break
        
        print(f"[CONNECTOR] Final task in state: {state.get('task', 'NO TASK')}")
        return state 