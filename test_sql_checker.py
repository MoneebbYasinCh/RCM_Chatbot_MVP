#!/usr/bin/env python3
"""
Test script for SQL checker with various test cases
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from Nodes.nl_to_sql.sql_checker_node import SQLCheckerNode
from Nodes.nl_to_sql.state import NLToSQLState

def test_sql_checker():
    """Test the SQL checker node with various test cases"""
    
    # Test cases with different scenarios
    test_cases = [
        {
            "name": "Valid SQL Query",
            "task": "Get patient revenue by department for last month",
            "sql_query": "SELECT DEPARTMENTID, DEPARTMENTNAME, SUM(AMOUNT) as total_revenue FROM ATHENAHEALTH.FINANCIALS.ACTIVITYFACT WHERE TYPE = 'CHARGE' AND POSTDATE >= DATEADD(month, -1, CURRENT_DATE()) GROUP BY DEPARTMENTID, DEPARTMENTNAME ORDER BY total_revenue DESC",
            "expected_valid": True
        },
        {
            "name": "Invalid Column (Hallucination)",
            "task": "Get patient revenue by department",
            "sql_query": "SELECT DEPARTMENTID, NONEXISTENT_COLUMN, SUM(AMOUNT) as total_revenue FROM ATHENAHEALTH.FINANCIALS.ACTIVITYFACT GROUP BY DEPARTMENTID",
            "expected_valid": False
        },
        {
            "name": "Wrong Table Name",
            "task": "Get patient revenue",
            "sql_query": "SELECT DEPARTMENTID, SUM(AMOUNT) as total_revenue FROM WRONG_TABLE GROUP BY DEPARTMENTID",
            "expected_valid": False
        },
        {
            "name": "Missing GROUP BY",
            "task": "Get patient revenue by department",
            "sql_query": "SELECT DEPARTMENTID, SUM(AMOUNT) as total_revenue FROM ATHENAHEALTH.FINANCIALS.ACTIVITYFACT",
            "expected_valid": False
        },
        {
            "name": "Invalid Date Function",
            "task": "Get revenue for last month",
            "sql_query": "SELECT SUM(AMOUNT) as total_revenue FROM ATHENAHEALTH.FINANCIALS.ACTIVITYFACT WHERE POSTDATE >= '2024-01-01'",
            "expected_valid": True  # This should be valid but might need date function improvements
        }
    ]
    
    # Mock metadata for all tests
    mock_metadata = [
        {
            "column_name": "PATIENTID",
            "description": "The patient ID associated with the transaction",
            "data_type": "NUMBER(12,0)"
        },
        {
            "column_name": "AMOUNT",
            "description": "The dollar amount of the transaction",
            "data_type": "NUMBER(22,2)"
        },
        {
            "column_name": "DEPARTMENTID",
            "description": "The department ID associated with this transaction",
            "data_type": "NUMBER(12,0)"
        },
        {
            "column_name": "DEPARTMENTNAME",
            "description": "The name of the department associated with this transaction",
            "data_type": "VARCHAR(50)"
        },
        {
            "column_name": "POSTDATE",
            "description": "The date the transaction was posted",
            "data_type": "TIMESTAMP_NTZ(9)"
        },
        {
            "column_name": "TYPE",
            "description": "The type of transaction (CHARGE, PAYMENT, ADJUSTMENT, etc.)",
            "data_type": "VARCHAR(20)"
        }
    ]
    
    # Create SQL checker node
    sql_checker = SQLCheckerNode()
    
    print("🧪 Testing SQL Checker with various scenarios...")
    print("=" * 60)
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n📋 Test Case {i}: {test_case['name']}")
        print(f"Task: {test_case['task']}")
        print(f"SQL: {test_case['sql_query']}")
        
        # Create mock state
        mock_state = {
            "task": test_case["task"],
            "sql_query": test_case["sql_query"],
            "metadata_rag_results": mock_metadata,
            "kpi_rag_results": [],
            "llm_check_result": {},
            "sql_check_result": {},
            "final_response": "",
            "messages": []
        }
        
        try:
            # Execute the SQL checker
            result_state = sql_checker(mock_state)
            
            # Check results
            check_result = result_state["sql_check_result"]
            is_valid = check_result.get("is_valid", False)
            was_corrected = check_result.get("was_corrected", False)
            
            print(f"✅ Validation Result: {'VALID' if is_valid else 'INVALID'}")
            print(f"📝 Was Corrected: {'YES' if was_corrected else 'NO'}")
            
            if was_corrected:
                print(f"🔧 Corrected SQL: {check_result.get('corrected_sql', '')}")
            
            if check_result.get("issues_found"):
                print("🚨 Issues Found:")
                for issue in check_result["issues_found"]:
                    print(f"  - {issue}")
            
            # Validate expected vs actual
            expected_valid = test_case["expected_valid"]
            if is_valid == expected_valid:
                print("✅ Test PASSED")
            else:
                print(f"❌ Test FAILED - Expected: {expected_valid}, Got: {is_valid}")
            
        except Exception as e:
            print(f"❌ Error in test case {i}: {e}")
        
        print("-" * 60)

if __name__ == "__main__":
    test_sql_checker() 