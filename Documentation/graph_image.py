import sys
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add the parent directory to the path so we can import from WorkFlow
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

if __name__ == "__main__":
    try:
        from WorkFlow.graph import create_rcm_graph
        
        # Create the compiled graph
        compiled_graph = create_rcm_graph()
        
        # Validate that we have a compiled graph
        if compiled_graph and hasattr(compiled_graph, 'get_graph'):
            # Generate the image
            with open("graph.png", "wb") as f:
                f.write(compiled_graph.get_graph().draw_mermaid_png())
            print("✅ Graph saved as graph.png")
        else:
            print("❌ Invalid compiled graph object")
            
    except Exception as e:
        print(f"❌ Error generating graph image: {e}")
        import traceback
        traceback.print_exc() 