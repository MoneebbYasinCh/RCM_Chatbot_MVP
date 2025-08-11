import sys
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add the parent directory to the path so we can import from Nodes
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

if __name__ == "__main__":
    from Nodes.nl_to_sql.subgraph import create_nl_to_sql_subgraph
    
    # Get the wrapper function
    wrapper = create_nl_to_sql_subgraph()
    
    # Access the compiled graph from the wrapper's closure
    # The compiled_graph is stored in the wrapper's closure
    compiled_graph = wrapper.__closure__[0].cell_contents
    
    # Generate the image
    with open("subgraph.png", "wb") as f:
        f.write(compiled_graph.get_graph().draw_mermaid_png())
    print("Subgraph saved as subgraph.png") 