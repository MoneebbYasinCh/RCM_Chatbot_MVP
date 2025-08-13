#!/usr/bin/env python3
"""
Test script to verify KPI retrieval and LLM checker fixes
"""

import os
import sys
from dotenv import load_dotenv

# Add the project root to the path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from Nodes.nl_to_sql.kpi_retrieval_node import KPIRetrievalNode
from Nodes.nl_to_sql.llm_checker_node import LLMCheckerNode
from Nodes.nl_to_sql.state import NLToSQLState

def test_kpi_retrieval():
    """Test KPI retrieval for payment by DOS query"""
    print("=== Testing KPI Retrieval ===")
    
    kpi_node = KPIRetrievalNode()
    
    # Test query that should match the KPI
    test_task = "what is the current net payment by DOS?"
    
    # Create test state
    test_state = NLToSQLState(
        task=test_task,
        kpi_rag_results=[],
        metadata_rag_results=[],
        llm_check_result={},
        sql_query="",
        sql_check_result={},
        final_response=""
    )
    
    # Run KPI retrieval
    result_state = kpi_node(test_state)
    
    print(f"Task: {test_task}")
    print(f"KPI Results: {len(result_state.get('kpi_rag_results', []))}")
    
    if result_state.get('kpi_rag_results'):
        kpi = result_state['kpi_rag_results'][0]
        print(f"Top KPI: {kpi.get('metric', 'N/A')}")
        print(f"Score: {kpi.get('score', 'N/A')}")
        print(f"Description: {kpi.get('description', 'N/A')[:100]}...")
        print(f"SQL: {kpi.get('sql_query', 'N/A')[:100]}...")
    
    return result_state

def test_llm_checker(state):
    """Test LLM checker with KPI results"""
    print("\n=== Testing LLM Checker ===")
    
    llm_node = LLMCheckerNode()
    
    # Run LLM checker
    result_state = llm_node(state)
    
    llm_result = result_state.get('llm_check_result', {})
    
    print(f"Can KPI Answer: {llm_result.get('can_kpi_answer', 'N/A')}")
    print(f"Should Exit: {llm_result.get('should_exit', 'N/A')}")
    print(f"Reasoning: {llm_result.get('reasoning', 'N/A')}")
    print(f"KPI Metric: {llm_result.get('kpi_metric', 'N/A')}")
    print(f"KPI Score: {llm_result.get('kpi_score', 'N/A')}")
    print(f"KPI SQL: {llm_result.get('kpi_sql', 'N/A')[:100]}...")
    
    return result_state

def main():
    """Main test function"""
    print("Testing KPI Fix for Payment by DOS Query")
    print("=" * 50)
    
    # Test KPI retrieval
    state = test_kpi_retrieval()
    
    # Test LLM checker
    state = test_llm_checker(state)
    
    # Summary
    print("\n=== Test Summary ===")
    llm_result = state.get('llm_check_result', {})
    
    if llm_result.get('should_exit', False):
        print("✅ SUCCESS: LLM checker correctly identified KPI match - should use KPI SQL")
        print(f"KPI SQL to use: {llm_result.get('kpi_sql', 'N/A')[:100]}...")
    else:
        print("❌ FAILURE: LLM checker did not identify KPI match")
        print(f"Reason: {llm_result.get('reasoning', 'N/A')}")
        print(f"KPI Score: {llm_result.get('kpi_score', 'N/A')}")

if __name__ == "__main__":
    # Load environment variables
    load_dotenv()
    
    # Check if required environment variables are set
    required_vars = ['OPENAI_API_KEY', 'PINECONE_API_KEY', 'PINECONE_INDEX_NAME']
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        print(f"❌ Missing required environment variables: {missing_vars}")
        print("Please set these in your .env file")
        sys.exit(1)
    
    main()
