from dotenv import load_dotenv
from pathlib import Path
import os
from Nodes.redshift_node import RedshiftNode

# Load .env from project root or parent
env_path = Path(__file__).parent / ".env"
if not env_path.exists():
    env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

# Sample test SQL (change to a real table/query for your Redshift instance)
TEST_SQL = os.getenv('REDSHIFT_TEST_SQL', 'SELECT 1 as test_col')

def main():
    # Check for required environment variables
    required_env = [
        'REDSHIFT_HOST', 'REDSHIFT_PORT', 'REDSHIFT_DATABASE', 'REDSHIFT_USER', 'REDSHIFT_PASSWORD'
    ]
    missing = [var for var in required_env if not os.getenv(var)]
    if missing:
        print(f"Missing required environment variables: {missing}")
        return

    node = RedshiftNode()
    
    # Create state with the new structure that Redshift node expects
    state = {
        "nl_to_sql_state": {
            "sql_query": TEST_SQL
        }
    }
    
    print(f"Running test query: {TEST_SQL}")
    result_state = node(state)
    print("\n--- Redshift Node Output ---")
    if "redshift_results" in result_state:
        results = result_state["redshift_results"]
        if "error" in results:
            print(f"Error: {results['error']}")
        else:
            print(f"Row count: {results['row_count']}")
            print(f"Columns: {results['columns']}")
            print(f"Data: {results['data']}")
    else:
        print("No results returned in state.")

if __name__ == "__main__":
    main()