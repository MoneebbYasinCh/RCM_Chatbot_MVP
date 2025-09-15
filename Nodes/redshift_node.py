import os
import pandas as pd
from typing import Dict, Any
from dotenv import load_dotenv
from pathlib import Path
import redshift_connector

class RedshiftNode:
    def __init__(self):
        # Find the project root directory (where .env file is located)
        current_dir = Path(__file__).parent
        project_root = current_dir.parent
        env_path = project_root / '.env'
        
        # Load environment variables from .env file
        load_dotenv(env_path)
        self.connection_params = {
            'host': os.getenv('REDSHIFT_HOST'),
            'port': int(os.getenv('REDSHIFT_PORT', 5439)),
            'database': os.getenv('REDSHIFT_DATABASE'),
            'user': os.getenv('REDSHIFT_USER'),
            'password': os.getenv('REDSHIFT_PASSWORD')
        }
    
    def execute_query(self, sql_query: str) -> pd.DataFrame:
        """Execute SQL query and return results as DataFrame using redshift_connector"""
        try:
            with redshift_connector.connect(**self.connection_params) as conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql_query)
                    columns = [desc[0] for desc in cursor.description]
                    rows = cursor.fetchall()
                    return pd.DataFrame(rows, columns=columns)
        except Exception as e:
            print(f"Redshift query error: {e}")
            return pd.DataFrame()
    
    def __call__(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute SQL query from state and return results"""
        print(f"[REDSHIFT] Starting Redshift node execution")

        
        # Get SQL from NL-to-SQL subgraph state
        nl_to_sql_state = state.get("nl_to_sql_state", {})

        
        sql_query = nl_to_sql_state.get("sql_query")
        print(f"[REDSHIFT] SQL query from subgraph: {sql_query}")
        
        # If no SQL from subgraph, check other sources in order of preference
        if not sql_query:
            # Check for edited SQL from KPI editor first (only if validation passed)
            kpi_editor_result = nl_to_sql_state.get("kpi_editor_result", {})
            edited_sql = kpi_editor_result.get("edited_sql", "")
            editor_success = kpi_editor_result.get("success", False)
            
            if edited_sql and editor_success:
                sql_query = edited_sql
                print(f"[REDSHIFT] Using edited KPI SQL from editor (validation passed): {sql_query}")
            elif edited_sql and not editor_success:
                print(f"[REDSHIFT] KPI editor failed validation - not using edited SQL")
                print(f"[REDSHIFT] Editor errors: {kpi_editor_result.get('validation_errors', [])}")
            else:
                print(f"[REDSHIFT] No valid edited SQL from KPI editor")
            
            # If no valid edited SQL, check for original KPI SQL from perfect match
            if not sql_query:
                llm_check_result = nl_to_sql_state.get("llm_check_result", {})
                print(f"[REDSHIFT] LLM check result: {llm_check_result}")
                kpi_sql = llm_check_result.get("kpi_sql", "")
                
                if kpi_sql:
                    sql_query = kpi_sql
                    print(f"[REDSHIFT] Using original KPI SQL from perfect match: {sql_query}")
                else:
                    print(f"[REDSHIFT] No SQL query found in any location")
                    state["redshift_results"] = {
                        "error": "No SQL query provided from NL-to-SQL subgraph, KPI editor, or perfect match",
                        "status": "failed"
                    }
                    return state
        
        print(f"[REDSHIFT] Executing SQL query: {sql_query}")
        
        # Execute query
        results_df = self.execute_query(sql_query)
        
        # Store results in state
        state["redshift_results"] = {
            "data": results_df,  # Store DataFrame directly
            "row_count": len(results_df),
            "columns": list(results_df.columns),
            "sql_query": sql_query,
            "status": "success",  # Add status field
            "source": self._determine_sql_source(nl_to_sql_state)
        }
        
        row_count = len(results_df)
        columns_list = list(results_df.columns)
        print(f"[REDSHIFT] Query executed successfully. Rows: {row_count}, Columns: {columns_list}")

        
        return state
    
    def _determine_sql_source(self, nl_to_sql_state: Dict[str, Any]) -> str:
        """
        Determine the source of the SQL query for tracking purposes
        """
        # Check if SQL came from KPI editor
        kpi_editor_result = nl_to_sql_state.get("kpi_editor_result", {})
        if kpi_editor_result.get("edited_sql"):
            return "kpi_editor"
        
        # Check if SQL came from perfect match
        llm_check_result = nl_to_sql_state.get("llm_check_result", {})
        if llm_check_result.get("kpi_sql"):
            return "kpi_perfect_match"
        
        # Default to SQL generation path
        return "nl_to_sql_subgraph"

def create_redshift_node():
    """Factory function to create a Redshift node for the workflow graph."""
    return RedshiftNode()