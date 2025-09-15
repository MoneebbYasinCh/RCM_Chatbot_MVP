from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class SQLGeneratorNode:
    """Node for generating SQL queries using retrieved metadata and KPI context"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0)
    
    def _format_metadata_for_sql(self, metadata_results: List[Dict]) -> str:
        """Format metadata results for SQL generation"""
        if not metadata_results:
            return "No metadata available"
        
        formatted_columns = []
        for col in metadata_results:
            col_name = col.get('column_name', '')
            description = col.get('description', '')
            data_type = col.get('data_type', '')
            primary_key = col.get('primary_key', '')
            foreign_key = col.get('foreign_key', '')
            unique_values = col.get('unique_values', '')
            top_3_values = col.get('top_3_values', '')
            
            # Format column info
            col_info = f"- {col_name} ({data_type})"
            if description:
                col_info += f": {description}"
            if primary_key:
                col_info += " [Primary Key]"
            if foreign_key:
                col_info += f" [Foreign Key: {foreign_key}]"
            if unique_values:
                col_info += f" | Unique values: {unique_values}"
            if top_3_values:
                col_info += f" | Top 3 values: {top_3_values}"
            
            formatted_columns.append(col_info)
        
        return "\n".join(formatted_columns)
    
    def _get_kpi_sql_context(self, kpi_results: List[Dict]) -> str:
        """Extract KPI SQL for context"""
        if not kpi_results:
            return "No KPI SQL available"
        
        # Get the top KPI result
        top_kpi = kpi_results[0]
        kpi_sql = top_kpi.get('sql_query', '')
        kpi_metric = top_kpi.get('metric', '')
        kpi_description = top_kpi.get('description', '')
        
        context = f"""
        KPI: {kpi_metric}
        Description: {kpi_description}
        KPI SQL: {kpi_sql}
        """
        return context
    
    def __call__(self, state: NLToSQLState) -> NLToSQLState:
        """Generate SQL query using task, KPI, and analyzed metadata"""
        task = state.get("task", "")
        kpi_results = state.get("kpi_rag_results", [])
        metadata_analysis = state.get("metadata_analysis", {})
        
        # Use metadata directly from retrieval (no analysis filtering)
        metadata_results = state.get("metadata_rag_results", [])
        
        print(f"[SQL_GENERATOR] Metadata results count: {len(metadata_results)}")
        
        # Format metadata for SQL generation
        metadata_content = self._format_metadata_for_sql(metadata_results)
        
        # Get KPI SQL context
        kpi_context = self._get_kpi_sql_context(kpi_results)
        
        # Create comprehensive prompt for SQL generation
        prompt = f"""
        You are an expert SQL generator for Amazon Redshift.
        
        CRITICAL PRIORITY: ALWAYS FOLLOW THE USER'S EXPLICIT INSTRUCTIONS FIRST.
        If the user specifies specific columns or conditions, USE THOSE EXACTLY as specified.
        
        CRITICAL: FOLLOW METADATA DESCRIPTIONS - they contain business rules and column relationships.
        
        CRITICAL: You are generating SQL for Amazon Redshift. 
        - Use Redshift-compatible syntax only.
        - try to retrieve department name from column "DEPARTMENTNAME" when department id is also used.
        - Prefer real DATE/TIMESTAMP columns (e.g., POSTDATE, FROMDATE, CLOSEDPOSTDATE, LASTACTIONDATE) for time filtering and extraction.
        - CRITICAL MONTH COLUMN HANDLING: The MONTH column is VARCHAR with format 'MM/YYYY' (e.g., '12/2024', '05/2025')
          - To filter by year 2025: WHERE SPLIT_PART(MONTH, '/', 2) = '2025'
          - To extract year: CAST(SPLIT_PART(MONTH, '/', 2) AS INT)
          - NEVER use EXTRACT(YEAR FROM MONTH) - this will cause an error!
          - NEVER use TO_DATE or CAST(MONTH AS DATE) - this will cause an error!
        - For handling NULLs, use NVL or COALESCE as supported by Redshift.
        - Do NOT use TO_NUMBER, TO_CHAR, or TO_DATE as in Snowflake.
        
        CRITICAL: For every query you make, you MUST use:
        from edwelt_trn.activityfact
        as the FROM clause. Do NOT use any other table name or a placeholder.
        
        USER REQUEST: "{task}"
        
        RELEVANT COLUMNS (Pre-filtered for this specific query):
        {metadata_content}
        
        KPI ANALYSIS (Use only if no explicit user instructions):
        {kpi_context}
        
        CRITICAL INSTRUCTION FOLLOWING RULES:
        1. **EXPLICIT COLUMN USAGE (HIGHEST PRIORITY)**: If user says "use [column_name]", ALWAYS use that exact column
           - Example: "use lastaction" → WHERE lastaction = 'CREATE' (or appropriate value)
           - Example: "use year(postdate)" → WHERE EXTRACT(YEAR FROM postdate) = 2025
           - Example: "use postdate" → WHERE postdate >= '2025-01-01' AND postdate < '2026-01-01'
           - Example: "use status1" → WHERE status1 = 'CREATED'
           - CRITICAL: When user explicitly mentions a column, NEVER substitute it with another column!
           - CRITICAL: If user says "use postdate", use POSTDATE column, NOT CLOSEDPOSTDATE or CHARGEPOSTDATE!
        
        2. **NATURAL LANGUAGE COLUMN REFERENCES**: Map user's natural language to actual column names (ONLY when no explicit column is mentioned)
           - Example: "department name" → DEPARTMENTNAME
           - Example: "claim id" → CLAIMID
           - Example: "posted in 2025" → POSTDATE
           - Example: "last action" → LASTACTION
           - Example: "yet to be worked on" → LASTACTION = 'CREATED'
        
        3. **EXPLICIT CONDITIONS**: If user specifies conditions, implement them exactly
           - Example: "only created" → WHERE status = 'CREATED' or lastaction = 'CREATED'
           - Example: "yet to be worked on" → WHERE status IN ('CREATED', 'PENDING') or similar
           - Example: "claims billed" → WHERE TRANSACTIONSTATUS = 'BILLED'
           - Example: "closed claims" → WHERE TRANSACTIONSTATUS = 'CLOSED'
           - Example: "open claims" → WHERE TRANSACTIONSTATUS = 'OPEN'
           - Example: "pending claims" → WHERE TRANSACTIONSTATUS = 'PENDING'
           - CRITICAL: When user mentions status terms like "billed", "closed", "open", "pending", 
             ALWAYS add the appropriate TRANSACTIONSTATUS filter
           - CRITICAL: DO NOT add status filters unless the user explicitly mentions them
        
        4. **BUSINESS LOGIC**: Read metadata descriptions for business rules and column relationships
           - Use appropriate status values based on metadata descriptions
           - LASTACTION values: 'CREATE', 'NOTE', etc. (VARCHAR column for status)
           - LASTACTIONDATE: DATE column for actual dates
           - When TRANSACTIONSTATUS is used, ALWAYS use LASTACTIONDATE for date filtering
        
        5. **DATE COLUMN SELECTION**: 
           - POSTDATE: Use for "claims posted", "transactions posted", or general date filtering (per metadata description)
           - LASTACTIONDATE: Use ONLY when TRANSACTIONSTATUS is explicitly mentioned (per metadata description)
           - FROMDATE: Use for service-level date filtering (when services occurred)
           - **CRITICAL**: ADJUSTMENT, CHARGE, PAYMENT are all TYPEs → use FROMDATE (service date), not POSTDATE
           - CLOSEDPOSTDATE: Only for closed date queries
           - CHARGEPOSTDATE: Only for charge post date queries
        
        6. **STATUS FILTERING**: 
           - "billed" → WHERE TRANSACTIONSTATUS = 'BILLED'
           - "closed" → WHERE TRANSACTIONSTATUS = 'CLOSED'  
           - "open" → WHERE TRANSACTIONSTATUS = 'OPEN'
           - "pending" → WHERE TRANSACTIONSTATUS = 'PENDING'
        
        7. **KPI ADAPTATION**: Only use KPI SQL if it doesn't conflict with explicit user instructions
        
        EXAMPLES:
        - "claims billed in 2025" → WHERE TRANSACTIONSTATUS = 'BILLED' AND LASTACTIONDATE >= '2025-01-01' AND LASTACTIONDATE < '2026-01-01'
        - "closed claims in 2025" → WHERE TRANSACTIONSTATUS = 'CLOSED' AND LASTACTIONDATE >= '2025-01-01' AND LASTACTIONDATE < '2026-01-01'
        - "claims posted in 2025" → WHERE EXTRACT(YEAR FROM POSTDATE) = 2025
        - "adjustments in 2025" → WHERE EXTRACT(YEAR FROM FROMDATE) = 2025
        - "charges in 2025" → WHERE EXTRACT(YEAR FROM FROMDATE) = 2025
        - "payments in 2025" → WHERE EXTRACT(YEAR FROM FROMDATE) = 2025
        - "use postdate" → WHERE postdate >= '2025-01-01' AND postdate < '2026-01-01'
        
        DON'T DO:
        - Use LASTACTION for date filtering (it's VARCHAR, not DATE) ❌
        - Use FIRSTBILLEDDATE when TRANSACTIONSTATUS is involved (use LASTACTIONDATE) ❌
        - Ignore user's explicit column preferences ❌
        - Use POSTDATE for service dates when TYPE is involved (use FROMDATE instead) ❌
        - Use POSTDATE for adjustments, charges, or payments (use FROMDATE for service dates) ❌
        - NEVER use lastaction = "CREATED" ❌ instead you may use lastaction = "CREATE"
        
        ANALYSIS STEPS:
        1. Check for explicit user instructions
        2. Implement those instructions exactly
        3. Read metadata descriptions for business rules
        4. Use business logic to choose appropriate columns
        5. Consider KPI adaptation if no conflicts
        
        CRITICAL: DO NOT make assumptions or add conditions that the user didn't specify.
        If you're unsure about a business logic interpretation, use the most straightforward approach.
        
        DEFAULT FILTERING TEMPLATES (Use ONLY if user doesn't specify filtering method):
        When the user asks about aging, time periods, or date ranges WITHOUT specifying exact columns or methods:
        
        1. **AGING FILTERS (Default: FROMDATE-based)**:
           - ">30d aging" → DATEDIFF(day, FROMDATE, GETDATE()) > 30
           - "60+ days overdue" → DATEDIFF(day, FROMDATE, GETDATE()) > 60
           - "90 day aging" → DATEDIFF(day, FROMDATE, GETDATE()) > 90
           - Use FROMDATE as the base date column for aging calculations
           - FROMDATE represents when services/transactions occurred
        
        2. **DATE RANGE FILTERS (Default: FROMDATE-based)**:
           - "from January 2025" → FROMDATE BETWEEN '2025-01-01' AND '2025-01-31'
           - "Q1 2025" → FROMDATE BETWEEN '2025-01-01' AND '2025-03-31'
           - "this year" → EXTRACT(YEAR FROM FROMDATE) = EXTRACT(YEAR FROM GETDATE())
        
        3. **RECENT ACTIVITY FILTERS (Default: FROMDATE-based)**:
           - "last 7 days" → FROMDATE >= DATEADD(day, -7, GETDATE())
           - "this month" → FROMDATE >= DATEADD(month, DATEDIFF(month, 0, GETDATE()), 0)
        
        IMPORTANT: 
        - ONLY use these defaults if user doesn't specify exact filtering method
        - If user says "use POSTDATE" or "use LASTACTIONDATE", use their preference instead
        - FROMDATE is the standard service date column for consistent aging calculations
        - These templates ensure consistent results for common business questions
        
        """
        
        response = self.llm.invoke(prompt)
        sql_query = response.content.strip()
        
        # Clean up the SQL query
        if sql_query.startswith('```sql'):
            sql_query = sql_query[6:]
        if sql_query.endswith('```'):
            sql_query = sql_query[:-3]
        sql_query = sql_query.strip()
        
        print(f"[SQL_GENERATOR] Generated SQL Query:")
        print(f"[SQL_GENERATOR] Task: {task}")
        print(f"[SQL_GENERATOR] Available columns: {len(metadata_results)}")
        print(f"[SQL_GENERATOR] KPI results: {len(kpi_results)}")
        print(f"[SQL_GENERATOR] SQL: {sql_query}")
        
        # Debug: Show what columns are available
        column_names = [col.get('column_name', '') for col in metadata_results]
        print(f"[SQL_GENERATOR] Column names: {column_names}")
    
        
        state["sql_query"] = sql_query
        return state 