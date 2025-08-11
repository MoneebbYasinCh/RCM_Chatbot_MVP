from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage
import pandas as pd

class DualQueryExecutor:
    """
    Node that can execute multiple interpretations of the same query
    and provide both results with clear explanations
    """
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)
    
    def _detect_dual_interpretations(self, sql_query: str, task: str, metadata_results: List[Dict] = None) -> List[Dict[str, Any]]:
        """
        Detect if there are multiple valid interpretations of the query
        """
        interpretations = []
        
        # Get actual column names from metadata if available
        actual_columns = []
        if metadata_results:
            actual_columns = [col.get('column_name', '').upper() for col in metadata_results if col.get('column_name')]
        
        # Check for procedure code scenarios
        if "PROCEDURECODE" in sql_query and "procedurecode" in task.lower():
            # Original interpretation (exact match)
            original_sql = sql_query
            # Fix column names based on actual metadata
            if actual_columns:
                original_sql = self._fix_column_names(original_sql, actual_columns)
            
            interpretations.append({
                "type": "exact_match",
                "description": "Exact procedure code match (base code only)",
                "sql": original_sql,
                "explanation": "This query looks for claims with the exact procedure code, excluding any modifiers."
            })
            
            # Alternative interpretation (including modifiers)
            alternative_sql = sql_query.replace("PROCEDURECODE =", "PRINTPROCEDURECODE LIKE")
            # Add wildcard for LIKE operator and fix column names
            alternative_sql = alternative_sql.replace("'99442'", "'99442%'")
            if actual_columns:
                alternative_sql = self._fix_column_names(alternative_sql, actual_columns)
            
            interpretations.append({
                "type": "inclusive_match",
                "description": "Inclusive procedure code match (including modifiers)",
                "sql": alternative_sql,
                "explanation": "This query looks for claims with the procedure code including any modifiers (e.g., 99442, 99442,TH, 99442,25)."
            })
        
        return interpretations
    
    def _fix_column_names(self, sql: str, actual_columns: List[str]) -> str:
        """
        Dynamically fix column names based on actual database columns
        """
        # Common column name patterns that might need correction
        common_patterns = {
            'CLAIM_ID': 'CLAIMID',
            'CHARGE_ID': 'CHARGEID', 
            'PATIENT_ID': 'PATIENTID',
            'PROVIDER_ID': 'PROVIDERID',
            'DEPARTMENT_ID': 'DEPARTMENTID',
            'TRANSACTION_ID': 'ID',  # The main transaction ID column
            'AMOUNT': 'AMOUNT',  # Already correct
            'TYPE': 'TYPE',  # Already correct
            'STATUS': 'TRANSACTIONSTATUS'  # Use the actual status column
        }
        
        # Check each pattern and only replace if the target column exists
        for wrong_name, correct_name in common_patterns.items():
            if correct_name in actual_columns and wrong_name in sql:
                sql = sql.replace(wrong_name, correct_name)
        
        return sql
    
    def _execute_queries(self, interpretations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Execute all interpretations and collect results
        """
        results = []
        
        for interpretation in interpretations:
            try:
                # Import here to avoid circular imports
                from Nodes.snowflake import run_snowflake_query
                
                sql = interpretation["sql"]
                data = run_snowflake_query(sql)
                
                result = {
                    **interpretation,
                    "data": data,
                    "row_count": len(data),
                    "status": "success"
                }
                results.append(result)
                
            except Exception as e:
                result = {
                    **interpretation,
                    "error": str(e),
                    "status": "failed"
                }
                results.append(result)
        
        return results
    
    def _generate_comparative_analysis(self, task: str, results: List[Dict[str, Any]]) -> str:
        """
        Generate a comparative analysis of multiple query results
        """
        if len(results) < 2:
            return ""
        
        # Get the successful results
        successful_results = [r for r in results if r["status"] == "success"]
        
        if len(successful_results) < 2:
            return ""
        
        analysis_parts = [
            f"## Multiple Interpretations Analysis",
            "",
            f"Your query: **{task}**",
            "",
            "I found multiple valid interpretations of your request:",
            ""
        ]
        
        for i, result in enumerate(successful_results, 1):
            analysis_parts.extend([
                f"### Interpretation {i}: {result['description']}",
                f"**Explanation:** {result['explanation']}",
                f"**Result:** {result['row_count']:,} claims found",
                ""
            ])
        
        # Add recommendation
        if len(successful_results) == 2:
            result1, result2 = successful_results
            if result1["row_count"] == result2["row_count"]:
                analysis_parts.append("**Note:** Both interpretations returned the same number of results, suggesting the procedure code doesn't have modifiers in this dataset.")
            else:
                analysis_parts.append("**Recommendation:** The first interpretation (exact match) is typically more precise for specific procedure code queries.")
        
        return "\n".join(analysis_parts)
    
    def __call__(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute multiple interpretations of the query if applicable
        """
        # Get SQL query from nl_to_sql_state
        nl_to_sql_state = state.get("nl_to_sql_state", {})
        sql_query = nl_to_sql_state.get("sql_query", "")
        task = nl_to_sql_state.get("task", "")
        metadata_results = nl_to_sql_state.get("metadata_rag_results", [])
        
        print(f"[DUAL_QUERY] SQL query from nl_to_sql_state: {sql_query}")
        print(f"[DUAL_QUERY] Task from nl_to_sql_state: {task}")
        
        if not sql_query:
            print(f"[DUAL_QUERY] No SQL query found, returning state unchanged")
            return state
        
        # Detect dual interpretations with metadata
        interpretations = self._detect_dual_interpretations(sql_query, task, metadata_results)
        
        if len(interpretations) < 2:
            # No dual interpretation needed, proceed normally
            print(f"[DUAL_QUERY] No dual interpretations needed, proceeding normally")
            return state
        
        print(f"[DUAL_QUERY] Detected {len(interpretations)} interpretations for task: {task}")
        
        # Execute all interpretations
        results = self._execute_queries(interpretations)
        
        # Generate comparative analysis
        analysis = self._generate_comparative_analysis(task, results)
        
        # Store results in state
        state["dual_query_results"] = results
        state["dual_query_analysis"] = analysis
        
        # Use the first successful result as the primary result
        successful_results = [r for r in results if r["status"] == "success"]
        if successful_results:
            primary_result = successful_results[0]
            # Update the nl_to_sql_state with the primary result
            if "nl_to_sql_state" not in state:
                state["nl_to_sql_state"] = {}
            state["nl_to_sql_state"]["sql_query"] = primary_result["sql"]
            state["nl_to_sql_state"]["data"] = primary_result["data"]
            state["nl_to_sql_state"]["row_count"] = primary_result["row_count"]
        
        # Add analysis to messages
        if analysis:
            ai_message = AIMessage(content=analysis)
            state["messages"].append(ai_message)
        
        return state

def create_dual_query_executor():
    """
    Factory function to create a Dual Query Executor node
    """
    return DualQueryExecutor() 