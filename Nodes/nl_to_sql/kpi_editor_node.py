from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class KPIEditorNode:
    """
    Node for editing/modifying existing KPIs to better match the user's task.
    Uses metadata information to make intelligent adjustments to the KPI SQL.
    """
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o", temperature=0.1)  # More capable model for SQL editing
    
    def __call__(self, state: NLToSQLState) -> Dict[str, Any]:
        """
        Edit the KPI SQL to better match the user's task using metadata information.
        """
        task = state.get("task", "")
        kpi_results = state.get("kpi_rag_results", [])
        metadata_results = state.get("metadata_rag_results", [])
        llm_check_result = state.get("llm_check_result", {})
        
        if not kpi_results:
            return {
                "kpi_editor_result": {
                    "edited_sql": "",
                    "modifications_made": [],
                    "success": False,
                    "reasoning": "No KPI results available for editing"
                }
            }
        
        # Get the top KPI result
        top_kpi = kpi_results[0]
        original_sql = top_kpi.get("sql_query", "")
        kpi_metric = top_kpi.get("metric", "")
        kpi_description = top_kpi.get("description", "")
        
        # Get relevant metadata columns
        metadata_columns = metadata_results  # metadata_results is already a list of column dictionaries
        
        print(f"🔧 [KPI_EDITOR] Metadata columns received: {len(metadata_columns)} columns")
        if metadata_columns:
            first_columns = [col.get('column_name', '') for col in metadata_columns[:5]]
            print(f"🔧 [KPI_EDITOR] First few columns: {first_columns}")
        
        # Create focused prompt without hardcoded examples
        
        # Create a focused, Redshift-specific prompt for KPI editing
        prompt = f"""
        You are a Redshift SQL expert. Modify the KPI query to match the user's request using only available columns.

        USER REQUEST: "{task}"
        
        ORIGINAL KPI: "{kpi_metric}"
        
        ORIGINAL SQL:
        ```sql
        {original_sql}
        ```
        
        AVAILABLE COLUMNS (raw metadata):
        {metadata_columns}
        
        PROCESS:
        1. Analyze column descriptions to find relevant ones for the user request
        2. Use sample values and data types to implement filters correctly
        3. Preserve useful grouping columns while fixing broken ones
        4. Add user-requested filters using available columns only
        
        CRITICAL: Before using any column for filtering, check the sample values in the metadata! 
        - If sample values are numbers (like 8, 47, 48), it's an ID column - you CANNOT filter by names like "Bedford"
        - If sample values are text (like "Emergency", "Cardiology"), it's a name column - you CAN filter by names
        - For location names like "Bedford", only use columns that have text sample values, not numeric IDs
        
        EXAMPLE: If DEPARTMENTID shows "Sample values: 8, 47, 48", you CANNOT do "WHERE departmentid LIKE '%Bedford%'" because Bedford is not a number!
        
        RULES:
        - Use only columns from the available list above
        - FROM edwelt_trn.activityfact (required)
        - Use Redshift syntax (LIKE '%term%', BETWEEN for dates)
        - No hallucination - only use existing columns
        
        ANALYSIS: [What needs to change and why]
        
        MODIFICATIONS: [Specific changes made]
        
        EDITED_SQL:
        ```sql
        [Modified SQL using only available columns]
        ```
        
        CONFIDENCE: [HIGH/MEDIUM/LOW]
        """
        
        try:
            response = self.llm.invoke(prompt)
            response_text = response.content.strip()
            
            
            # Parse the response
            parsed_result = self._parse_kpi_editor_response(response_text, original_sql, metadata_columns)
            
            if parsed_result.get('success'):
                print(f"✅ [KPI_EDITOR] Successfully modified KPI SQL")
            else:
                print(f"❌ [KPI_EDITOR] Failed to modify KPI SQL")
            
            return {"kpi_editor_result": parsed_result}
            
        except Exception as e:
            error_result = {
                "edited_sql": original_sql,
                "modifications_made": [],
                "success": False,
                "reasoning": f"Error during KPI editing: {str(e)}",
                "confidence": "LOW",
                "validation_errors": [f"Processing error: {str(e)}"]
            }
            
            print(f"❌ [KPI_EDITOR] Error: {str(e)}")
            return {"kpi_editor_result": error_result}
    
    
    def _parse_kpi_editor_response(self, response_text: str, original_sql: str, metadata_columns: List[Dict]) -> Dict[str, Any]:
        """Parse the LLM response to extract the edited SQL and metadata"""
        try:
            lines = response_text.split('\n')
            analysis = ""
            modifications = []
            edited_sql = original_sql
            confidence = "MEDIUM"
            
            current_section = None
            sql_lines = []
            in_sql_block = False
            
            # More flexible parsing - look for various section indicators
            for line in lines:
                line = line.strip()
                
                # Check for section headers (case insensitive, flexible)
                if any(line.upper().startswith(prefix) for prefix in ["ANALYSIS:", "ANALYSIS -", "ANALYSIS"]):
                    current_section = "analysis"
                    analysis = line.split(":", 1)[-1].strip()
                elif any(line.upper().startswith(prefix) for prefix in ["MODIFICATIONS:", "MODIFICATIONS -", "MODIFICATIONS", "CHANGES:", "CHANGES"]):
                    current_section = "modifications"
                elif any(line.upper().startswith(prefix) for prefix in ["EDITED_SQL:", "SQL:", "QUERY:", "RESULT:"]):
                    current_section = "sql"
                    in_sql_block = True
                elif any(line.upper().startswith(prefix) for prefix in ["CONFIDENCE:", "CONFIDENCE -", "CONFIDENCE"]):
                    current_section = "confidence"
                    confidence = line.split(":", 1)[-1].strip().upper()
                elif current_section == "analysis" and line and not any(line.upper().startswith(prefix) for prefix in ["MODIFICATIONS", "EDITED_SQL", "CONFIDENCE"]):
                    analysis += " " + line
                elif current_section == "modifications" and line and not any(line.upper().startswith(prefix) for prefix in ["EDITED_SQL", "CONFIDENCE"]):
                    if line.startswith("- "):
                        modifications.append(line[2:])
                    elif line.startswith("* "):
                        modifications.append(line[2:])
                    elif line and not line.startswith("```"):
                        modifications.append(line)
                elif current_section == "sql" and in_sql_block:
                    if line.startswith("```sql") or line.startswith("```"):
                        continue
                    elif line.startswith("```"):
                        break
                    elif line:
                        sql_lines.append(line)
            
            # If no SQL found in sections, try to extract from entire response
            if not sql_lines:
                import re
                # Look for SQL blocks anywhere in the response
                sql_pattern = r'```sql\s*(.*?)\s*```'
                sql_matches = re.findall(sql_pattern, response_text, re.DOTALL | re.IGNORECASE)
                if sql_matches:
                    edited_sql = sql_matches[0].strip()
                else:
                    # Look for SELECT statements
                    select_pattern = r'(SELECT\s+.*?(?:;|$))'
                    select_matches = re.findall(select_pattern, response_text, re.DOTALL | re.IGNORECASE)
                    if select_matches:
                        edited_sql = select_matches[0].strip().rstrip(';')
            else:
                # Join SQL lines
                edited_sql = "\n".join(sql_lines)
            
            # Determine success based on whether SQL was actually modified
            success = (edited_sql != original_sql and 
                      len(edited_sql.strip()) > 0)
            
            # If no modifications found but SQL changed, add a generic modification
            if not modifications and success:
                modifications = ["Modified SQL query to meet user requirements"]
            
            return {
                "edited_sql": edited_sql,
                "modifications_made": modifications,
                "success": success,
                "reasoning": analysis,
                "confidence": confidence,
                "original_sql": original_sql,
                "validation_errors": []  # No hardcoded validation - let the LLM do its job
            }
            
        except Exception as e:
            return {
                "edited_sql": original_sql,
                "modifications_made": [],
                "success": False,
                "reasoning": f"Error parsing response: {str(e)}",
                "confidence": "LOW",
                "original_sql": original_sql,
                "validation_errors": []
            }
    
