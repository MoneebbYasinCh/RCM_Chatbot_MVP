import sys
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add the parent directory to the path so we can import from Nodes
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

if __name__ == "__main__":
    try:
        print("🔄 Generating subgraph image...")
        
        # Import required modules
        from langgraph.graph import StateGraph, START, END
        from Nodes.nl_to_sql.state import NLToSQLState
        
        # Create the subgraph structure for visualization
        # This mirrors the actual subgraph structure from subgraph.py
        workflow = StateGraph(NLToSQLState)
        
        # Add all nodes (using placeholder functions for visualization)
        workflow.add_node("connector", lambda x: x)
        workflow.add_node("kpi_retrieval", lambda x: x)
        workflow.add_node("metadata_retrieval", lambda x: x)
        workflow.add_node("llm_checker", lambda x: x)
        workflow.add_node("metadata_join", lambda x: x)
        workflow.add_node("sql_generator", lambda x: x)
        workflow.add_node("sql_checker", lambda x: x)
        
        # Add edges to match the actual subgraph flow
        workflow.add_edge(START, "connector")
        
        # Parallel execution: both KPI and metadata start from connector
        workflow.add_edge("connector", "kpi_retrieval")
        workflow.add_edge("connector", "metadata_retrieval")
        
        # KPI path
        workflow.add_edge("kpi_retrieval", "llm_checker")
        
        # Conditional routing based on LLM checker
        workflow.add_conditional_edges(
            "llm_checker",
            lambda x: "continue",  # Default to continue for visualization
            {
                "continue": "metadata_join",
                "exit": END
            }
        )
        
        # Metadata path and SQL generation
        workflow.add_edge("metadata_retrieval", "metadata_join")
        workflow.add_edge("metadata_join", "sql_generator")
        workflow.add_edge("sql_generator", "sql_checker")
        workflow.add_edge("sql_checker", END)
        
        # Compile the graph
        compiled_graph = workflow.compile()
        
        # Generate the image
        print("📊 Creating subgraph visualization...")
        with open("subgraph.png", "wb") as f:
            f.write(compiled_graph.get_graph().draw_mermaid_png())
        
        print("✅ Subgraph saved as subgraph.png")
        print("📋 Subgraph structure:")
        print("   START → connector")
        print("   connector → kpi_retrieval (parallel)")
        print("   connector → metadata_retrieval (parallel)")
        print("   kpi_retrieval → llm_checker")
        print("   llm_checker → metadata_join (if continue)")
        print("   metadata_retrieval → metadata_join")
        print("   metadata_join → sql_generator")
        print("   sql_generator → sql_checker")
        print("   sql_checker → END")
        
    except Exception as e:
        print(f"❌ Error generating subgraph image: {e}")
        import traceback
        traceback.print_exc() 