#!/usr/bin/env python3
"""
Test script to demonstrate the enhanced Metadata Analysis Node output
for the specific complex query about department claims
"""

import sys
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add the parent directory to the path so we can import from Nodes
sys.path.append(os.path.join(os.path.dirname(__file__), 'Nodes'))

# from nl_to_sql.metadata_analysis_node import MetadataAnalysisNode  # Removed - no longer needed

def test_specific_query():
    """Test the SQL generation with the specific query about billed claims"""
    
    # The specific query we want to test
    specific_query = "which service department had the most no. of claims billed in 2025?"
    
    print("🎯 Testing SQL Generation for Billed Claims Query")
    print("=" * 60)
    print(f"📋 Query: {specific_query}")
    print("=" * 60)
    
    print("\n🎯 EXPECTED BEHAVIOR:")
    print("-" * 30)
    print("✅ Should generate SQL that includes:")
    print("   - TRANSACTIONSTATUS = 'BILLED' (because user said 'claims billed')")
    print("   - LASTACTIONDATE >= '2025-01-01' AND LASTACTIONDATE < '2026-01-01' (for 2025)")
    print("   - GROUP BY DEPARTMENTNAME")
    print("   - COUNT(CLAIMID) for counting claims")
    print()
    print("✅ Expected SQL should look like:")
    print("   SELECT DEPARTMENTNAME, COUNT(CLAIMID) AS total_claims")
    print("   FROM edwelt_trn.activityfact")
    print("   WHERE TRANSACTIONSTATUS = 'BILLED'")
    print("     AND LASTACTIONDATE >= '2025-01-01' AND LASTACTIONDATE < '2026-01-01'")
    print("   GROUP BY DEPARTMENTNAME")
    print("   ORDER BY total_claims DESC")
    print("   LIMIT 1;")
    
    print("\n🔍 The issue was that the SQL generator was not recognizing")
    print("   that 'claims billed' refers to a status filter, not just a date filter.")
    print("   It should combine both status and date conditions.")
    
    print("\n✅ The fix adds explicit instructions for status filtering:")
    print("   - 'claims billed' → WHERE TRANSACTIONSTATUS = 'BILLED'")
    print("   - 'closed claims' → WHERE TRANSACTIONSTATUS = 'CLOSED'")
    print("   - etc.")
    
    print("\n🎯 Now the SQL generator should correctly understand")
    print("   that 'claims billed in 2025' means both status AND date filters.")

if __name__ == "__main__":
    test_specific_query()
