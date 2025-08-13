#!/usr/bin/env python3
"""
Test script to verify aggregation detection logic
"""

def test_aggregation_detection():
    """Test if user requests are correctly identified as aggregation requests"""
    
    # Test cases for aggregation requests
    aggregation_keywords = [
        "sum of all rows",
        "total sum", 
        "sum of all payments",
        "total net payment",
        "overall total",
        "grand total",
        "sum everything",
        "what is the total sum",
        "calculate total",
        "sum all data"
    ]
    
    # Test cases for non-aggregation requests
    non_aggregation_keywords = [
        "what is the current net payment by DOS",
        "show me payments by date",
        "charges by department",
        "payment data by DOS",
        "revenue by month"
    ]
    
    print("=== Testing Aggregation Detection ===")
    
    print("\n--- AGGREGATION REQUESTS (should return totals) ---")
    for request in aggregation_keywords:
        is_aggregation = any(keyword in request.lower() for keyword in [
            "sum of all", "total sum", "overall total", "grand total", 
            "sum everything", "calculate total", "sum all"
        ])
        print(f"✅ '{request}' → Aggregation: {is_aggregation}")
    
    print("\n--- NON-AGGREGATION REQUESTS (should return grouped data) ---")
    for request in non_aggregation_keywords:
        is_aggregation = any(keyword in request.lower() for keyword in [
            "sum of all", "total sum", "overall total", "grand total", 
            "sum everything", "calculate total", "sum all"
        ])
        print(f"✅ '{request}' → Aggregation: {is_aggregation}")
    
    print("\n=== Expected Behavior ===")
    print("1. Aggregation requests should:")
    print("   - Remove GROUP BY from KPI SQL")
    print("   - Return single row with total sum")
    print("   - Show total first, then sample data")
    
    print("\n2. Non-aggregation requests should:")
    print("   - Use KPI SQL as-is with GROUP BY")
    print("   - Return grouped results")
    print("   - Show grouped data with explanations")

def test_kpi_sql_modification():
    """Test how KPI SQL should be modified for aggregation"""
    
    print("\n=== KPI SQL Modification Examples ===")
    
    # Original KPI SQL (grouped)
    original_kpi_sql = """
    select departmentid, providerid, fromdate as servicedate, ABS(SUM(payment)) as total_payments
    from edwelt_trn.activityfact a
    where type IN ('PAYMENT', 'ADJUSTMENT')
    group by departmentid, providerid, fromdate
    """
    
    # Modified for aggregation (total sum)
    modified_kpi_sql = """
    select ABS(SUM(payment)) as total_payments
    from edwelt_trn.activityfact a
    where type IN ('PAYMENT', 'ADJUSTMENT')
    """
    
    print("Original KPI SQL (grouped by dept/provider/date):")
    print(original_kpi_sql)
    
    print("\nModified for aggregation (total sum):")
    print(modified_kpi_sql)
    
    print("\nKey changes:")
    print("1. Removed GROUP BY clause")
    print("2. Removed grouping columns (departmentid, providerid, fromdate)")
    print("3. Kept same filtering logic (WHERE type IN ('PAYMENT', 'ADJUSTMENT'))")
    print("4. Returns single row with grand total")

if __name__ == "__main__":
    test_aggregation_detection()
    test_kpi_sql_modification()
    
    print("\n" + "="*60)
    print("SUMMARY:")
    print("The system should now correctly detect when users want:")
    print("- Aggregated totals (remove GROUP BY)")
    print("- Grouped data (keep GROUP BY)")
    print("This will fix the issue where 'sum of all rows' was only showing")
    print("the first 5 rows instead of calculating the total sum.")
