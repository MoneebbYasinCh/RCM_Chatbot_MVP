#!/usr/bin/env python3
"""Test script to verify SQL checker handles ambiguous column aliases correctly."""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from Nodes.nl_to_sql.sql_checker_node import SQLCheckerNode
from Nodes.nl_to_sql.state import NLToSQLState

def test_ambiguous_aliases():
    """Test the ambiguous alias detection and fixing."""
    
    # Create test metadata
    test_metadata = [
        {
            "column_name": "POSTDATE",
            "description": "Date when payment was posted",
            "data_type": "DATE",
            "table_name": "ACTIVITYFACT"
        },
        {
            "column_name": "PAYMENT",
            "description": "Payment amount",
            "data_type": "DECIMAL",
            "table_name": "ACTIVITYFACT"
        }
    ]
    
    # Test SQL with ambiguous aliases (both columns aliased as PAYMENT)
    problematic_sql = """
    SELECT
    EXTRACT(YEAR FROM POSTDATE) AS PAYMENT,
    SUM(NVL(PAYMENT, 0)) AS PAYMENT
    FROM
    edwelt_trn.activityfact
    WHERE
    EXTRACT(YEAR FROM POSTDATE) IN (2024, 2025)
    AND PAYMENT IS NOT NULL
    GROUP BY
    PAYMENT
    ORDER BY
    PAYMENT;
    """
    
    print("=== Testing Ambiguous Alias Detection and Fixing ===")
    print(f"Original SQL:\n{problematic_sql}")
    
    # Create checker and test
    checker = SQLCheckerNode()
    
    # Test detection
    alias_issues = checker._detect_ambiguous_aliases(problematic_sql)
    print(f"\nDetected issues: {alias_issues}")
    
    # Test fixing
    fixed_sql = checker._fix_ambiguous_aliases(problematic_sql)
    print(f"\nFixed SQL:\n{fixed_sql}")
    
    # Test full validation
    result = checker._validate_sql_query(problematic_sql, test_metadata, "comparative analysis of payments in 2025 vs 2024")
    print(f"\nValidation result:")
    print(f"Corrected SQL:\n{result['corrected_sql']}")
    print(f"Issues found: {result['issues']}")
    print(f"Is valid: {result['is_valid']}")
    
    # Verify the fix worked
    if "PAYMENT_2" in fixed_sql:
        print("\n✅ SUCCESS: Ambiguous aliases were correctly fixed!")
    else:
        print("\n❌ FAILURE: Ambiguous aliases were not fixed properly")
    
    return result

if __name__ == "__main__":
    test_ambiguous_aliases()
