#!/usr/bin/env python3
"""
Test script for the new Metadata Analysis Node
"""

import sys
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add the parent directory to the path so we can import from Nodes
sys.path.append(os.path.join(os.path.dirname(__file__), 'Nodes'))

from nl_to_sql.metadata_analysis_node import MetadataAnalysisNode
from nl_to_sql.state import NLToSQLState

def test_metadata_analysis():
    """Test the metadata analysis node with sample data"""
    
    # Sample metadata results (simplified version of what would come from metadata retrieval)
    sample_metadata = [
        {
            "column_name": "CLAIMID",
            "description": "The ID for the claim associated with this charge",
            "data_type": "NUMBER(12,0)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.95
        },
        {
            "column_name": "STATUS1",
            "description": "Only the current primary claim status of the claim",
            "data_type": "VARCHAR(10)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.92
        },
        {
            "column_name": "POSTDATE",
            "description": "The date the transaction was posted on athenanet",
            "data_type": "TIMESTAMP_NTZ(9)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.88
        },
        {
            "column_name": "AMOUNT",
            "description": "The dollar amount of the transaction",
            "data_type": "NUMBER(22,2)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.85
        },
        {
            "column_name": "TYPE",
            "description": "The type of the transaction (ADJUSTMENT, CHARGE, PAYMENT, etc.)",
            "data_type": "VARCHAR(20)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.82
        },
        {
            "column_name": "PATIENTID",
            "description": "The patient ID associated with the transaction",
            "data_type": "NUMBER(12,0)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.78
        }
    ]
    
    # Sample KPI results
    sample_kpi = [
        {
            "metric": "Closed Claims Count",
            "description": "Count of claims with status CLOSED",
            "sql_query": "SELECT COUNT(*) FROM edwelt_trn.activityfact WHERE STATUS1 = 'CLOSED'"
        }
    ]
    
    # Test cases
    test_cases = [
        {
            "task": "Which department name has the most distinct claims posted in 2025? provided they are only created and yet to be worked on, use lastaction and year(postdate)",
            "description": "Test complex query with explicit column mentions and precise filtering"
        },
        {
            "task": "How many closed claims in 2025?",
            "description": "Test filtering for closed claims with date filtering"
        },
        {
            "task": "Show total payments by department",
            "description": "Test aggregation and grouping requirements"
        },
        {
            "task": "What is the sum of all charges?",
            "description": "Test simple aggregation without grouping"
        }
    ]
    
    # Initialize the metadata analysis node
    metadata_analysis = MetadataAnalysisNode()
    
    print("🧪 Testing Metadata Analysis Node")
    print("=" * 50)
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n📋 Test Case {i}: {test_case['description']}")
        print(f"Task: {test_case['task']}")
        
        # Create test state
        test_state = {
            "task": test_case['task'],
            "metadata_rag_results": sample_metadata,
            "kpi_rag_results": sample_kpi
        }
        
        try:
            # Run metadata analysis
            result = metadata_analysis(test_state)
            
            print(f"✅ Intent Analysis: {result.get('intent_analysis', {})}")
            print(f"✅ Filtered Columns: {len(result.get('filtered_metadata', []))}")
            print(f"✅ Original Count: {result.get('original_metadata_count', 0)}")
            print(f"✅ Filtered Count: {result.get('filtered_metadata_count', 0)}")
            
            # Show filtered column names
            filtered_cols = [col.get('column_name', '') for col in result.get('filtered_metadata', [])]
            print(f"✅ Selected Columns: {', '.join(filtered_cols)}")
            
            # Show SQL context summary
            sql_context = result.get('sql_context_summary', '')
            print(f"✅ SQL Context Summary:")
            print(sql_context)
            
        except Exception as e:
            print(f"❌ Error in test case {i}: {e}")
            import traceback
            traceback.print_exc()
        
        print("-" * 50)

if __name__ == "__main__":
    test_metadata_analysis()
