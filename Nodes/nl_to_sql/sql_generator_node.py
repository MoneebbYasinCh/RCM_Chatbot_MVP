from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class SQLGeneratorNode:
    """Node for generating SQL queries using retrieved metadata and KPI context"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)
    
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
            
            # Format column info
            col_info = f"- {col_name} ({data_type})"
            if description:
                col_info += f": {description}"
            if primary_key:
                col_info += " [Primary Key]"
            if foreign_key:
                col_info += f" [Foreign Key: {foreign_key}]"
            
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
        """Generate SQL query using task, KPI, and metadata"""
        task = state.get("task", "")
        kpi_results = state.get("kpi_rag_results", [])
        metadata_results = state.get("metadata_rag_results", [])
        
        # Format metadata for SQL generation
        metadata_content = self._format_metadata_for_sql(metadata_results)
        
        # Get KPI SQL context
        kpi_context = self._get_kpi_sql_context(kpi_results)
        
        # Create comprehensive prompt for SQL generation
        prompt = f"""
        You are a SQL expert for Snowflake. Generate a SQL query for the following task.

        TASK: {task}

        USER'S SPECIFIC TERMS: Analyze what the user explicitly mentioned:
        - Did they mention "transactionstatus"? If yes, you MUST use TRANSACTIONSTATUS column AND ONLY TRANSACTIONSTATUS
        - Did they mention "claims"? If yes, you MUST use CLAIMID for counting AND ONLY CLAIMID
        - Did they mention "procedurecode"? If yes, you MUST use PROCEDURECODE column AND ONLY PROCEDURECODE
        - Did they mention "2025"? If yes, you MUST use proper date filtering
        
        CRITICAL RULE: If the user mentions a specific column term, use ONLY that column. Do NOT add additional columns of the same type.
        For example: If user says "transactionstatus", use ONLY TRANSACTIONSTATUS, NOT STATUS1.
        
        **MANDATORY COLUMN CHOICES:**
        - For counting "claims": Use COUNT(DISTINCT CLAIMID) - NEVER use ORIGINALCLAIMID
        - For "transactionstatus" filtering: Use TRANSACTIONSTATUS column - NEVER use STATUS1
        - For "procedurecode" filtering: Use PROCEDURECODE column
        - For date filtering with "closed" status: Use LASTACTIONDATE - NEVER use CLOSEDPOSTDATE unless specifically about closure posting
        
        **CRITICAL COUNTING RULES:**
        - When counting "claims": ALWAYS use COUNT(DISTINCT CLAIMID)
        - When counting "distinct claims": ALWAYS use COUNT(DISTINCT CLAIMID)
        - NEVER use COUNT(ORIGINALCLAIMID) for claim counting
        - NEVER use COUNT(CLAIMID) without DISTINCT for claim counting

        AVAILABLE COLUMNS (from edwelt_trn.activityfact):
        {metadata_content}

        KPI CONTEXT (for reference):
        {kpi_context}

        CRITICAL REQUIREMENTS:
        1. **ONLY USE COLUMNS FROM THE METADATA ABOVE** - Do not guess or assume column names
        2. Use Snowflake syntax
        3. Always use the full table name: edwelt_trn.activityfact
        4. Include proper WHERE clauses for filtering
        5. Use appropriate aggregation functions (SUM, COUNT, AVG, etc.)
        6. Add GROUP BY if aggregating
        7. Add ORDER BY for meaningful results (usually DESC for amounts, DESC for counts)
        8. Use proper date functions for time-based queries
        9. Handle NULL values appropriately with COALESCE
        10. Use meaningful column aliases
        11. **INCLUDE ALL USER REQUIREMENTS** - If user mentions procedure codes, dates, status, etc., include ALL of them in WHERE clause
        12. **NO REDUNDANT CONDITIONS** - Don't use both IS NOT NULL and = 'VALUE' for the same column

        COLUMN SELECTION PROCESS:
        
        Step 1: Analyze the user's task to understand what they need:
        - What are they counting/measuring? (claims, payments, patients, etc.)
        - What are they filtering by? (status, date, procedure, department, etc.)
        - What time period are they asking about? (2025, last month, etc.)
        
        Step 2: For each requirement, find the BEST matching column by reading the descriptions:
        - Look for columns whose descriptions match the user's intent
        - Prefer columns with clear, specific descriptions over vague ones
        - Choose columns that directly answer what the user is asking for
        - If the user mentions a specific term (like "transactionstatus"), prioritize columns with that term
        - If the user mentions "claims", look for columns with "claim" in the description
        - If the user mentions "procedurecode", look for columns with "procedure" or "CPT" in the description
    
        Step 3: Verify your column choices:
        - Does the column description clearly match what the user needs?
        - Is this the most specific/relevant column for this purpose?
        - Would this column give the user the exact data they're asking for?
        - Did the user mention any specific terms that should guide your choice?
        
        CRITICAL: If the user mentions "transactionstatus", use the TRANSACTIONSTATUS column, not STATUS1.
        CRITICAL: If the user mentions "claims", use the CLAIMID column for counting, not ORIGINALCLAIMID.
        CRITICAL: If the user mentions "procedurecode", use the PROCEDURECODE column.
        
        IMPORTANT: Read the full descriptions carefully - they tell you exactly what each column is for.

        DATE COLUMN SELECTION:
        When filtering by date/time periods, choose the most appropriate date column:
        
        For "closed" claims or status-based queries:
        - Use LASTACTIONDATE (last action date for the claim) - most relevant for status changes
        - Use CLOSEDPOSTDATE (date when claim was closed and posted) - if specifically about closure
        
        For general time-based filtering:
        - Use LASTACTIONDATE (most recent activity)
        - Use SERVICEDATE (when service was provided) - if about service timing
        
        For record tracking:
        - Use CREATEDATE (when record was created) - for creation-based queries
        - Use MODIFIEDDATE (when record was last modified) - for modification-based queries
        
        DATE HANDLING:
        - For year queries (e.g., "2025"), use proper date range comparisons
        - For month queries, use proper date range comparisons
        - For date ranges, use proper date literals: 'YYYY-MM-DD'
        - Do NOT use string matching like MONTH LIKE '2025%' - use proper date comparisons

        STATUS HANDLING:
        - Use the correct status column from the metadata for filtering
        - Common status values: 'CLOSED', 'OPEN', 'PENDING'

        PROCEDURE CODE HANDLING:
        - Use the correct procedure code column from the metadata
        - For exact matches, use = operator
        - For partial matches or modifiers, use LIKE operator
        - Only use LIKE when specifically asked for modifiers or partial matches

        SNOWFLAKE-SPECIFIC CONSIDERATIONS:
        - Use TIMESTAMP_NTZ for date comparisons
        - Use proper date functions like DATE_TRUNC, DATEADD
        - Use CASE statements for conditional logic
        - Use COALESCE for NULL handling
        - Use proper string functions like UPPER, LOWER, TRIM
        - For amounts, use ORDER BY DESC to show highest values first
        - For counts, use ORDER BY DESC to show most frequent first

        BUSINESS CONTEXT:
        - For "how are things going" queries, focus on recent performance and top performers
        - For general analysis, show departments with highest activity/amounts
        - For trends, compare current vs previous periods
        - For health checks, look at revenue, charges, and collection rates

        Generate a complete, executable SQL query that will run on Snowflake.
        Return only the SQL query, no explanations:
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
        
        # Post-generation validation: Check if SQL uses correct columns
        available_columns = [col.get('column_name', '').upper() for col in metadata_results]
        print(f"[SQL_GENERATOR] Available column names: {available_columns}")
        
        # Extract column names from SQL (simple regex)
        import re
        sql_columns = re.findall(r'\b[A-Z][A-Z0-9_]*\b', sql_query.upper())
        print(f"[SQL_GENERATOR] Columns used in SQL: {sql_columns}")
        
        # Check for invalid columns
        invalid_columns = [col for col in sql_columns if col not in available_columns and col not in ['SELECT', 'FROM', 'WHERE', 'AND', 'OR', 'GROUP', 'BY', 'ORDER', 'COUNT', 'DISTINCT', 'AS', 'DESC', 'ASC']]
        if invalid_columns:
            print(f"⚠️ [SQL_GENERATOR] WARNING: SQL uses columns not in metadata: {invalid_columns}")
        
        # Check for suboptimal column choices
        print(f"[SQL_GENERATOR] Analyzing column choices for task: {task}")
        print(f"[SQL_GENERATOR] User mentioned 'transactionstatus' - checking if TRANSACTIONSTATUS was used")
        print(f"[SQL_GENERATOR] User mentioned 'claims' - checking if CLAIMID was used")
        
        if 'STATUS1' in sql_columns and 'TRANSACTIONSTATUS' in available_columns:
            print(f"❌ [SQL_GENERATOR] PROBLEM: Used STATUS1 instead of TRANSACTIONSTATUS despite user mentioning 'transactionstatus'")
        
        if 'ORIGINALCLAIMID' in sql_columns and 'CLAIMID' in available_columns:
            print(f"❌ [SQL_GENERATOR] PROBLEM: Used ORIGINALCLAIMID instead of CLAIMID for counting claims")
        
        # Check for redundant column usage
        if 'STATUS1' in sql_columns and 'TRANSACTIONSTATUS' in sql_columns:
            print(f"❌ [SQL_GENERATOR] PROBLEM: Used BOTH STATUS1 and TRANSACTIONSTATUS - should use only TRANSACTIONSTATUS when user mentions 'transactionstatus'")
        
        if 'ORIGINALCLAIMID' in sql_columns and 'CLAIMID' in sql_columns:
            print(f"❌ [SQL_GENERATOR] PROBLEM: Used BOTH ORIGINALCLAIMID and CLAIMID - should use only CLAIMID for counting claims")
        
        # Check for wrong date column usage
        if 'CLOSEDPOSTDATE' in sql_columns and 'closed' in task.lower():
            print(f"❌ [SQL_GENERATOR] PROBLEM: Used CLOSEDPOSTDATE instead of LASTACTIONDATE for closed status queries")
        
        # Check for missing DISTINCT in claim counting
        if 'CLAIMID' in sql_columns and 'claims' in task.lower() and 'DISTINCT' not in sql_query:
            print(f"❌ [SQL_GENERATOR] PROBLEM: Counting claims without DISTINCT - should use COUNT(DISTINCT CLAIMID)")
        
        # Check for wrong claim ID column
        if 'ORIGINALCLAIMID' in sql_columns and 'claims' in task.lower():
            print(f"❌ [SQL_GENERATOR] PROBLEM: Used ORIGINALCLAIMID instead of CLAIMID for counting claims")
        
        # Check if all user requirements are included
        print(f"[SQL_GENERATOR] Checking if all user requirements are included:")
        if 'procedurecode' in task.lower() and 'PROCEDURECODE' not in sql_columns:
            print(f"❌ [SQL_GENERATOR] PROBLEM: User mentioned 'procedurecode' but PROCEDURECODE not in SQL")
        
        if '2025' in task and not any('DATE' in col for col in sql_columns):
            print(f"❌ [SQL_GENERATOR] PROBLEM: User mentioned '2025' but no date filtering in SQL")
        
        if 'closed' in task.lower() and 'TRANSACTIONSTATUS' not in sql_columns and 'STATUS1' not in sql_columns:
            print(f"❌ [SQL_GENERATOR] PROBLEM: User mentioned 'closed' but no status filtering in SQL")
        
        # Check for redundant conditions
        if 'IS NOT NULL' in sql_query and '=' in sql_query:
            print(f"⚠️ [SQL_GENERATOR] WARNING: SQL has both IS NOT NULL and = conditions - check for redundancy")
        
        state["sql_query"] = sql_query
        return state 