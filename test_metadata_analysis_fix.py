#!/usr/bin/env python3
"""
Test script to verify the metadata analysis fix works correctly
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

def test_metadata_analysis_fix():
    """Test the metadata analysis node with the specific complex query"""
    
    # The specific query we want to test
    specific_query = "Which department name has the most distinct claims posted in 2025? provided they are only created and yet to be worked on, use lastaction and year(postdate)"
    
    # Sample metadata results that would come from metadata retrieval
    # These are the actual columns from the ACTIVITYFACT table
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
            "column_name": "DEPARTMENTNAME",
            "description": "The name of the department associated with this transaction",
            "data_type": "VARCHAR(50)",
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
            "column_name": "LASTACTION",
            "description": "The last action taken on the claim associated with this transaction",
            "data_type": "VARCHAR(20)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.85
        },
        {
            "column_name": "LASTACTIONDATE",
            "description": "The date the last action was taken",
            "data_type": "DATE",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.82
        },
        {
            "column_name": "STATUS1",
            "description": "Only the current primary claim status of the claim",
            "data_type": "VARCHAR(10)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.78
        },
        {
            "column_name": "AMOUNT",
            "description": "The dollar amount of the transaction",
            "data_type": "NUMBER(22,2)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.75
        },
        {
            "column_name": "TYPE",
            "description": "The type of the transaction (ADJUSTMENT, CHARGE, PAYMENT, etc.)",
            "data_type": "VARCHAR(20)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.72
        },
        {
            "column_name": "PATIENTID",
            "description": "The patient ID associated with the transaction",
            "data_type": "NUMBER(12,0)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.70
        },
        {
            "column_name": "PROVIDERID",
            "description": "The rendering provider's id associated with the claim",
            "data_type": "NUMBER(12,0)",
            "primary_key": "",
            "foreign_key": "",
            "score": 0.68
        }
    ]
    
    # Initialize the metadata analysis node
    metadata_analysis = MetadataAnalysisNode()
    
    print("🎯 Testing Metadata Analysis Fix")
    print("=" * 60)
    print(f"📋 Query: {specific_query}")
    print("=" * 60)
    
    # Create test state
    test_state = NLToSQLState(
        messages=[],
        task=specific_query,
        metadata_rag_results=sample_metadata,
        kpi_rag_results=[],
        metadata_analysis={},
        llm_check_result={},
        sql_query="",
        sql_check_result={},
        final_response=""
    )
    
    try:
        # Run metadata analysis
        result = metadata_analysis(test_state)
        
        print("\n🔍 INTENT ANALYSIS:")
        print("-" * 30)
        intent = result.get('metadata_analysis', {}).get('intent_analysis', {})
        print(f"Measurement Type: {intent.get('measurement_type', 'unknown')}")
        print(f"Measurement Target: {intent.get('measurement_target', 'unknown')}")
        print(f"Filters: {intent.get('filters', [])}")
        print(f"Grouping: {intent.get('grouping', [])}")
        print(f"Entities: {intent.get('entities', [])}")
        print(f"Aggregation Intent: {intent.get('aggregation_intent', 'unknown')}")
        
        print("\n📊 FILTERING RESULTS:")
        print("-" * 30)
        metadata_analysis_result = result.get('metadata_analysis', {})
        print(f"Original Columns: {metadata_analysis_result.get('original_metadata_count', 0)}")
        print(f"Filtered Columns: {metadata_analysis_result.get('filtered_metadata_count', 0)}")
        
        print("\n✅ SELECTED COLUMNS:")
        print("-" * 30)
        filtered_cols = metadata_analysis_result.get('filtered_metadata', [])
        for i, col in enumerate(filtered_cols, 1):
            print(f"{i}. {col.get('column_name', '')} ({col.get('data_type', '')})")
            print(f"   Description: {col.get('description', '')}")
            print(f"   Score: {col.get('score', 0):.3f}")
            print()
        
        print("\n📝 SQL CONTEXT SUMMARY:")
        print("-" * 30)
        sql_context = metadata_analysis_result.get('sql_context_summary', '')
        print(sql_context)
        
        print("\n🎯 EXPECTED BEHAVIOR:")
        print("-" * 30)
        print("✅ Should intelligently select columns needed to BEST answer the question:")
        print("   - DEPARTMENTNAME (for grouping by department)")
        print("   - CLAIMID (for counting distinct claims)")
        print("   - POSTDATE (for year filtering)")
        print("   - LASTACTION (for status filtering)")
        print("   - LASTACTIONDATE (for date-based status logic)")
        print("   - STATUS1 (for claim status filtering)")
        print("   - TYPE (for transaction type context)")
        print()
        print("✅ Should include business context columns for accuracy")
        print("✅ Should be comprehensive but not excessive")
        print("✅ Should consider implied requirements, not just explicit mentions")
        
        # Test the state structure
        print("\n🔧 STATE STRUCTURE TEST:")
        print("-" * 30)
        print(f"State type: {type(result)}")
        print(f"Metadata analysis in state: {type(result.get('metadata_analysis', {}))}")
        print(f"Filtered metadata in state: {type(result.get('metadata_analysis', {}).get('filtered_metadata', []))}")
        print(f"Filtered metadata count: {len(result.get('metadata_analysis', {}).get('filtered_metadata', []))}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_metadata_analysis_fix()
