#!/usr/bin/env python3
"""
Test script for iterative metadata retrieval functionality
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from Nodes.nl_to_sql.metadata_retrieval_node import MetadataRetrievalNode
from Nodes.nl_to_sql.state import NLToSQLState

def test_metadata_retrieval():
    """Test the iterative metadata retrieval node"""
    
    # Create mock state with task description
    mock_state = {
        "task": "Get patient revenue by department for last month",
        "kpi_rag_results": [],
        "metadata_rag_results": [],
        "llm_check_result": {},
        "sql_query": "",
        "sql_check_result": {},
        "final_response": "",
        "messages": []
    }
    
    # Create metadata retrieval node
    metadata_node = MetadataRetrievalNode()
    
    print("Testing iterative metadata retrieval...")
    print(f"Task: {mock_state['task']}")
    
    try:
        # Execute the node
        result_state = metadata_node(mock_state)
        
        if result_state["metadata_rag_results"]:
            print("\n✅ Metadata retrieval successful!")
            print(f"📊 Retrieved {len(result_state['metadata_rag_results'])} columns")
            
            for i, col in enumerate(result_state["metadata_rag_results"], 1):
                print(f"  {i}. {col.get('column_name', 'N/A')}")
                print(f"     Description: {col.get('description', 'N/A')}")
                print(f"     Data Type: {col.get('data_type', 'N/A')}")
                print(f"     Score: {col.get('score', 0):.3f}")
                print()
        else:
            print("⚠️ No metadata retrieved")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_metadata_retrieval() 