from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class SQLCheckerNode:
    """Node for validating and correcting SQL queries"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)  # Lower temperature for validation
    
    def _format_metadata_for_validation(self, metadata_results: List[Dict]) -> str:
        """Format metadata for SQL validation"""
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
            
            # Format column info (same as SQL generator)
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
    
    def _validate_sql_query(self, sql_query: str, metadata_results: List[Dict], task: str) -> Dict[str, Any]:
        """Comprehensive SQL validation"""
        
        metadata_content = self._format_metadata_for_validation(metadata_results)
        
        # Extract actual column names from metadata for dynamic validation
        actual_columns = [col.get('column_name', '').upper() for col in metadata_results if col.get('column_name')]
        
        prompt = f"""
        You are a SQL expert for Snowflake. Validate and correct the following SQL query.

        TASK: {task}

        AVAILABLE COLUMNS (from edwelt_trn.activityfact):
        {metadata_content}

        ACTUAL COLUMN NAMES IN DATABASE:
        {', '.join(actual_columns)}

        SQL QUERY TO VALIDATE:
        {sql_query}

        VALIDATION REQUIREMENTS:
        1. **Syntax Check**: Ensure proper SQL syntax for Snowflake
        2. **Column Validation**: ONLY use columns that exist in the metadata above - this is CRITICAL
        3. **Table Name**: Must use edwelt_trn.activityfact
        4. **Logic Check**: Ensure the query logic makes sense for the task
        5. **Hallucination Check**: Remove any columns/tables that don't exist
        6. **Snowflake Compatibility**: Use proper Snowflake functions and syntax
        7. **Performance**: Ensure efficient query structure
        
        COLUMN VALIDATION PROCESS:
        
        Step 1: For each column in the SQL, analyze what it's being used for:
        - Is it for filtering by status? (CLOSED, OPEN, etc.)
        - Is it for filtering by date? (2025, last month, etc.)
        - Is it for counting/measuring? (claims, payments, etc.)
        - Is it for filtering by specific values? (procedure codes, departments, etc.)
        
        Step 2: Find the BEST matching column in metadata by reading descriptions:
        - Look for columns whose descriptions clearly match the intended purpose
        - Prefer columns with specific, clear descriptions over vague ones
        - Choose columns that would give the most accurate results for the user's intent
        
        Step 3: If the current column doesn't match the best option, replace it:
        - Only replace if you find a clearly better column in the metadata
        - The replacement should have a description that better matches the user's intent
        - Explain why the replacement is better for the user's specific query
        
        Step 4: Check for redundant column usage:
        - If user mentions "transactionstatus" but SQL uses both TRANSACTIONSTATUS and STATUS1, remove STATUS1
        - If user mentions "claims" but SQL uses both CLAIMID and ORIGINALCLAIMID, use only CLAIMID
        - If user mentions "procedurecode" but SQL uses both PROCEDURECODE and PRINTPROCEDURECODE, use only PROCEDURECODE
        - The user's specific terms should guide which column to use exclusively

        SPECIAL CONSIDERATIONS:
        - If the query involves procedure codes, consider both PROCEDURECODE and PRINTPROCEDURECODE
        - PROCEDURECODE: Exact base code (e.g., "99442")
        - PRINTPROCEDURECODE: Full code with modifiers (e.g., "99442,TH")
        - If both interpretations are valid, prefer the more specific one first
        - Use ONLY the actual column names listed above - do not guess or assume column names
        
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

        VALIDATION STEPS:
        1. Check if all columns in SELECT, WHERE, GROUP BY, ORDER BY exist in the actual column list
        2. Verify table name is correct
        3. Check for proper aggregation functions
        4. Validate date functions and comparisons
        5. Ensure proper JOIN syntax if any
        6. Check for logical errors in WHERE clauses
        7. Verify GROUP BY matches SELECT non-aggregated columns

        If the query is valid, return it unchanged.
        If corrections are needed, provide the corrected SQL.
        
        Return your response in this EXACT format:
        VALID: [true/false]
        CORRECTED_SQL: [the corrected SQL query - can be multi-line]
        ISSUES_FOUND: [list of issues found and fixed]
        
        IMPORTANT: 
        - Put the entire SQL query after CORRECTED_SQL:, even if it spans multiple lines
        - Do NOT use code blocks (```) - just put the SQL directly
        - Keep the format exactly as shown above
        - Only use columns that actually exist in the database
        """
        
        response = self.llm.invoke(prompt)
        response_text = response.content.strip()
        
        print(f"🔍 [SQL_CHECKER] LLM Response:")
        print(f"'{response_text}'")
        print(f"🔍 [SQL_CHECKER] Parsing response...")
        
        # Parse the response with proper multi-line handling
        is_valid = False
        corrected_sql = sql_query
        issues_found = []
        
        lines = response_text.split('\n')
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.startswith('VALID:'):
                is_valid = line.replace('VALID:', '').strip().lower() == 'true'
            elif line.startswith('CORRECTED_SQL:'):
                # Handle multi-line SQL - capture everything until next section or end
                sql_parts = []
                # First, get anything on the same line
                first_part = line.replace('CORRECTED_SQL:', '').strip()
                if first_part:
                    sql_parts.append(first_part)
                
                # Then capture subsequent lines until we hit another section or end
                i += 1
                while i < len(lines):
                    next_line = lines[i]
                    if (next_line.startswith('VALID:') or 
                        next_line.startswith('CORRECTED_SQL:') or 
                        next_line.startswith('ISSUES_FOUND:') or
                        next_line.strip() == ''):
                        # Stop if we hit another section or empty line
                        if next_line.strip() == '':
                            i += 1  # Skip empty line but continue
                            continue
                        else:
                            i -= 1  # Step back to process this line in main loop
                            break
                    else:
                        sql_parts.append(next_line.strip())
                    i += 1
                
                if sql_parts:
                    corrected_sql = '\n'.join(sql_parts).strip()
                    print(f"🔍 [SQL_CHECKER] Extracted multi-line SQL: '{corrected_sql}'")
            elif line.startswith('ISSUES_FOUND:'):
                issues_text = line.replace('ISSUES_FOUND:', '').strip()
                if issues_text and issues_text != 'None':
                    issues_found = [issue.strip() for issue in issues_text.split(',')]
            i += 1
        
        # If parsing failed, use the entire response as corrected SQL
        if corrected_sql == sql_query and '```sql' in response_text:
            # Extract SQL from markdown
            start = response_text.find('```sql') + 6
            end = response_text.find('```', start)
            if end != -1:
                corrected_sql = response_text[start:end].strip()
        
        print(f"🔍 [SQL_CHECKER] Final parsed results:")
        print(f"  - is_valid: {is_valid}")
        print(f"  - corrected_sql: '{corrected_sql}'")
        print(f"  - issues_found: {issues_found}")
        print(f"  - was_corrected: {sql_query != corrected_sql}")
        
        return {
            "is_valid": is_valid,
            "corrected_sql": corrected_sql,
            "issues_found": issues_found,
            "was_corrected": sql_query != corrected_sql
        }
    
    def __call__(self, state: NLToSQLState) -> NLToSQLState:
        """Validate and correct SQL query"""
        sql_query = state.get("sql_query", "")
        metadata_results = state.get("metadata_rag_results", [])
        task = state.get("task", "")
        
        if not sql_query:
            print("⚠️ No SQL query to validate")
            state["sql_check_result"] = {
                "is_valid": False,
                "corrected_sql": "",
                "issues_found": ["No SQL query provided"],
                "was_corrected": False
            }
            return state
        
        print(f"🔍 [SQL_CHECKER] Validating SQL query...")
        print(f"🔍 [SQL_CHECKER] Task: {task}")
        print(f"🔍 [SQL_CHECKER] Input SQL: '{sql_query}'")
        print(f"🔍 [SQL_CHECKER] Available columns: {len(metadata_results)}")
        
        try:
            # Validate the SQL query
            validation_result = self._validate_sql_query(sql_query, metadata_results, task)
            
            # Update state with validation results
            state["sql_check_result"] = validation_result
            state["sql_query"] = validation_result["corrected_sql"]
            
            # Log results
            if validation_result["is_valid"]:
                print("✅ SQL validation successful!")
                if validation_result["was_corrected"]:
                    print("📝 SQL was corrected:")
                    print(f"Original: {sql_query}")
                    print(f"Corrected: {validation_result['corrected_sql']}")
                    if validation_result["issues_found"]:
                        print("Issues fixed:")
                        for issue in validation_result["issues_found"]:
                            print(f"  - {issue}")
                else:
                    print("✅ SQL was already valid")
            else:
                print("❌ SQL validation failed!")
                if validation_result["issues_found"]:
                    print("Issues found:")
                    for issue in validation_result["issues_found"]:
                        print(f"  - {issue}")
            
        except Exception as e:
            print(f"❌ Error during SQL validation: {e}")
            state["sql_check_result"] = {
                "is_valid": False,
                "corrected_sql": sql_query,
                "issues_found": [f"Validation error: {str(e)}"],
                "was_corrected": False
            }
        
        return state 