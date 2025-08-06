#!/usr/bin/env python3
"""
Test script for SQL generator with metadata and KPI context
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from Nodes.nl_to_sql.sql_generator_node import SQLGeneratorNode
from Nodes.nl_to_sql.state import NLToSQLState

def test_sql_generator():
    """Test the SQL generator node with mock metadata and KPI data"""
    
    # Create mock state with task, metadata, and KPI results
    mock_state = {
        "task": "Get patient revenue by department for last month",
        "kpi_rag_results": [
            {
                "metric": "Revenue by Department",
                "description": "Monthly revenue analysis by department",
                "sql_query": "SELECT DEPARTMENTID, SUM(AMOUNT) as total_revenue FROM ATHENAHEALTH.FINANCIALS.ACTIVITYFACT WHERE TYPE = 'CHARGE' GROUP BY DEPARTMENTID"
            }
        ],
        "metadata_rag_results": [
            {
                "column_name": "PATIENTID",
                "description": "The patient ID associated with the transaction",
                "data_type": "NUMBER(12,0)",
                "primary_key": "",
                "foreign_key": ""
            },
            {
                "column_name": "AMOUNT",
                "description": "The dollar amount of the transaction",
                "data_type": "NUMBER(22,2)",
                "primary_key": "",
                "foreign_key": ""
            },
            {
                "column_name": "DEPARTMENTID",
                "description": "The department ID associated with this transaction",
                "data_type": "NUMBER(12,0)",
                "primary_key": "",
                "foreign_key": ""
            },
            {
                "column_name": "DEPARTMENTNAME",
                "description": "The name of the department associated with this transaction",
                "data_type": "VARCHAR(50)",
                "primary_key": "",
                "foreign_key": ""
            },
            {
                "column_name": "POSTDATE",
                "description": "The date the transaction was posted",
                "data_type": "TIMESTAMP_NTZ(9)",
                "primary_key": "",
                "foreign_key": ""
            },
            {
                "column_name": "TYPE",
                "description": "The type of transaction (CHARGE, PAYMENT, ADJUSTMENT, etc.)",
                "data_type": "VARCHAR(20)",
                "primary_key": "",
                "foreign_key": ""
            }
        ],
        "llm_check_result": {},
        "sql_query": "",
        "sql_check_result": {},
        "final_response": "",
        "messages": []
    }
    
    # Create SQL generator node
    sql_generator = SQLGeneratorNode()
    
    print("Testing SQL generator with metadata and KPI context...")
    print(f"Task: {mock_state['task']}")
    print(f"Available columns: {len(mock_state['metadata_rag_results'])}")
    print(f"KPI context: {mock_state['kpi_rag_results'][0]['metric']}")
    
    try:
        # Execute the node
        result_state = sql_generator(mock_state)
        
        if result_state["sql_query"]:
            print("\n✅ SQL generation successful!")
            print(f"📊 Generated SQL:")
            print("=" * 50)
            print(result_state["sql_query"])
            print("=" * 50)
            
            # Basic validation
            sql = result_state["sql_query"].upper()
            if "ATHENAHEALTH.FINANCIALS.ACTIVITYFACT" in sql:
                print("✅ Uses correct table name")
            else:
                print("⚠️ Missing correct table name")
                
            if "DEPARTMENT" in sql:
                print("✅ Includes department columns")
            else:
                print("⚠️ Missing department columns")
                
            if "AMOUNT" in sql:
                print("✅ Includes amount columns")
            else:
                print("⚠️ Missing amount columns")
                
            if "WHERE" in sql or "GROUP BY" in sql:
                print("✅ Has proper filtering/grouping")
            else:
                print("⚠️ Missing filtering/grouping")
        else:
            print("⚠️ No SQL generated")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_sql_generator() 