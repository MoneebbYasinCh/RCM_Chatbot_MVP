import sys
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add the parent directory to the path so we can import from Nodes
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

if __name__ == "__main__":
    from Nodes.nl_to_sql.subgraph import create_nl_to_sql_subgraph
    
    subgraph = create_nl_to_sql_subgraph()
    with open("subgraph.png", "wb") as f:
        f.write(subgraph.get_graph().draw_mermaid_png())
    print("Subgraph saved as subgraph.png") 