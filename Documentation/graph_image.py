import sys
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add the parent directory to the path so we can import from WorkFlow
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

if __name__ == "__main__":
    from WorkFlow.graph import create_rcm_graph
    
    graph = create_rcm_graph()
    with open("graph.png", "wb") as f:
        f.write(graph.get_graph().draw_mermaid_png())
    print("Graph saved as graph.png") 