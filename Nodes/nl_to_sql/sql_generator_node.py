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
        
        CRITICAL: You are generating SQL for Amazon Redshift, NOT Snowflake. 
        - Use Redshift-compatible syntax only.
        - For extracting year from a string column like MONTH ('YYYY-MM'), use:
          EXTRACT(YEAR FROM CAST(MONTH || '-01' AS DATE))
        - For handling NULLs, use NVL or COALESCE as supported by Redshift.
        - Do NOT use TO_NUMBER, TO_CHAR, or TO_DATE as in Snowflake.
        
        CRITICAL: For every query you make, you MUST use:
        from edwelt_trn.activityfact
        as the FROM clause. Do NOT use any other table name or a placeholder.
        
        1. Carefully read and analyze the user's question:
        "{task}"
        
        2. From the following available columns (with names and descriptions):
        {metadata_content}
        
        3. Select ONLY the columns that are strictly necessary to answer the user's question. Do NOT use extra or irrelevant columns. If multiple columns could be used, prefer the one whose description best matches the user's intent.
        
        4. If you are unsure which column to use, use the ones from {metadata_content} that seem most relevant to the user's question.
        
        5. Generate a single, complete, executable SQL query that directly answers the user's question. Use only the selected columns.
        
        6. Do not use columns not listed above. Do not guess or invent column names.
        
        7. If the user mentions a specific column or value, you MUST use the matching column from the list above, and ONLY that column for that purpose.
        
        8. If the user asks for a count, always use COUNT(DISTINCT ...) on the appropriate ID column.
        
        9. Use proper WHERE clauses, GROUP BY, and ORDER BY as needed. Use Redshift SQL syntax.
        
        10. Return only the SQL query (and the reasoning comment if applicable), nothing else.

        11. In case of filtering things like 'Chosen' mentioned in prompt but in metadata there is a column value called 'CHOSEN' in the unique values, use the value 'CHOSEN' instead of what the user mentioned.
        
        12. If the user says soemthing like 'in 2025' try to use the column that represents the relevant purpose of the user's question. For example, if the user asks for 'how many claims were closed in 2025', use the column that represents the date that has the staus 'CLOSED' and represents the things happening in that year, so the correct choice in this case is 'lastactiondate'.

        13. When performing arithmetic operations on columns that may contain NULLs:
            - SUM: Use SUM(NVL(column, 0)) to treat NULLs as zero
            - MINUS/SUBTRACTION: Use NVL(column1, 0) - NVL(column2, 0) to avoid NULL results
            - DIVISION: Use CASE WHEN NVL(denominator, 0) = 0 THEN 0 ELSE NVL(numerator, 0) / NVL(denominator, 0) END to avoid division by zero
            - MULTIPLICATION: Use NVL(column1, 0) * NVL(column2, 0) to treat NULLs as zero
            - AVERAGE: Use AVG(NVL(column, 0)) or handle NULLs explicitly with AVG(CASE WHEN column IS NOT NULL THEN column ELSE 0 END)
            - COUNT: Use COUNT(*) for total rows or COUNT(column) for non-NULL values only
        
        
        USER PROMPT: {task}
        
        AVAILABLE COLUMNS:
        {metadata_content}
        
        KPI CONTEXT (for reference):
        {kpi_context}
        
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