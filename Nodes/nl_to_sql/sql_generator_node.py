from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class SQLGeneratorNode:
    """Node for generating SQL queries using retrieved metadata and KPI context"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)
    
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
        You are an expert SQL generator for Amazon Redshift.
        
        CRITICAL PRIORITY: If a KPI SQL is provided that directly matches the user's request, USE THAT KPI SQL as your primary reference and adapt it to the current task. Only generate new SQL if the KPI SQL cannot be adapted.
        
        CRITICAL: You are generating SQL for Amazon Redshift, NOT Snowflake. 
        - Use Redshift-compatible syntax only.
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
        
        KPI ANALYSIS:
        {kpi_context}
        
        USER REQUEST: "{task}"
        
        AVAILABLE COLUMNS:
        {metadata_content}
        
        ANALYSIS STEPS:
        1. **Check KPI Match**: Does the KPI SQL directly answer what the user is asking for?
        2. **Check Aggregation Need**: Does the user want a TOTAL SUM of all data (not grouped results)?
        3. **If YES to both**: Adapt the KPI SQL by removing GROUP BY and returning a single total
        4. **If KPI matches but no aggregation needed**: Use KPI SQL as-is
        5. **If NO KPI match**: Generate new SQL using the metadata columns
        
        EXAMPLES OF KPI ADAPTATION:
        - User: "net payment by DOS" + KPI: "Payments By DOS" → Use KPI SQL structure with type IN ('PAYMENT', 'ADJUSTMENT')
        - User: "charges by DOS" + KPI: "Charges by DOS" → Use KPI SQL structure with type = 'CHARGE'
        
        EXAMPLES OF AGGREGATION REQUESTS:
        - User: "sum of all rows" → Remove GROUP BY from KPI SQL, return single total
        - User: "total sum" → Remove GROUP BY from KPI SQL, return single total  
        - User: "sum of all [column]"
        - User: "total [metric]"
        - User: "overall total"
        - User: "grand total"
        - User: "sum everything"
        
        When aggregation is requested, modify the KPI SQL by:
        1. Removing the GROUP BY clause
        2. Keeping the same filtering logic (WHERE clause)
        3. Returning a single row with the total sum
        
        CRITICAL COLUMN SELECTION RULES:
        - For payment queries: Use the same filtering logic as the KPI (e.g., type IN ('PAYMENT', 'ADJUSTMENT'))
        - For date grouping: Use FROMDATE for service dates, POSTDATE for transaction dates
        - For amounts: Use PAYMENT column for payments, CURRENTCHARGE + LATECHARGE for charges
        
        AGGREGATION DETECTION:
        Look for these keywords in the user request that indicate they want a TOTAL SUM:
        - "sum of all rows"
        - "total sum" 
        - "sum of all [column]"
        - "total [metric]"
        - "overall total"
        - "grand total"
        - "sum everything"
        
        [The rest of the original prompt can follow here, as needed]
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
    
        
        state["sql_query"] = sql_query
        return state 