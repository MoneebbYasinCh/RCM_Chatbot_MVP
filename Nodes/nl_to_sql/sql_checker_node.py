from typing import Dict, Any, List, Tuple, Set
import re
import os
import csv
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class SQLCheckerNode:
    """Node for validating and correcting SQL queries"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0.2)  # Lower temperature for validation
    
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

    def _load_full_metadata_from_csv(self) -> List[Dict[str, Any]]:
        """Load full metadata from Data/MetaData_ACTIVITYFACT.csv to augment validation dynamically."""
        try:
            repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
            csv_path = os.path.join(repo_root, "Data", "MetaData_ACTIVITYFACT.csv")
            if not os.path.exists(csv_path):
                return []
            results: List[Dict[str, Any]] = []
            with open(csv_path, newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    results.append({
                        "column_name": (row.get("COLUMNNAME", "") or "").strip(),
                        "description": (row.get("DESCRIPTION", "") or "").strip(),
                        "data_type": (row.get("DATATYPE", "") or "").strip(),
                        "table_name": (row.get("TABLE NAME", "") or "").strip(),
                        "primary_key": (row.get("PRIMARYKEY", "") or "").strip(),
                        "foreign_key": (row.get("FOREIGNKEY", "") or "").strip(),
                        "unique_values": (row.get("unique_values", "") or "").strip(),
                        "top_3_values": (row.get("top_3_values", "") or "").strip(),
                    })
            return [col for col in results if col.get("column_name")]
        except Exception:
            return []

    def _build_actual_columns(self, metadata_results: List[Dict[str, Any]]) -> Tuple[Set[str], List[Dict[str, Any]]]:
        """Combine provided metadata with CSV metadata; return set of column names and the merged metadata list."""
        provided = [col for col in metadata_results if col.get('column_name')]
        augmented = self._load_full_metadata_from_csv()
        if augmented:
            lookup = {col['column_name'].upper(): col for col in augmented if col.get('column_name')}
            # Prefer provided entries for duplicates
            lookup.update({col['column_name'].upper(): col for col in provided if col.get('column_name')})
            all_cols = list(lookup.values())
        else:
            all_cols = provided
        return {col['column_name'].upper() for col in all_cols}, all_cols

    def _strip_sql_strings(self, sql_query: str) -> str:
        """Strip single-quoted strings to reduce false positives during token scan."""
        return re.sub(r"'[^']*'", "''", sql_query)

    def _find_invalid_identifiers(self, sql_query: str, actual_columns: Set[str]) -> List[Tuple[str, str]]:
        """Simple check for unknown columns - let LLM handle complex validation."""
        # Only do basic column existence check, let LLM handle the rest
        cleaned = self._strip_sql_strings(sql_query)
        tokens = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", cleaned))
        
        # Basic filtering - only check if columns exist in database
        sql_keywords = {'SELECT','FROM','WHERE','GROUP','BY','ORDER','AS','SUM','COUNT','AVG','MIN','MAX','AND','OR','IN','ON','JOIN','LEFT','RIGHT','INNER','OUTER','EXTRACT','YEAR','MONTH','DAY','DESC','ASC','DISTINCT','BETWEEN','CAST','DATE','TIMESTAMP','TRUE','FALSE','LIKE','NOT','IS','NULL','HAVING','OVER','PARTITION','ALL'}
        known_non_columns = {'EDWELT_TRN','ACTIVITYFACT','ATHENAHEALTH','FINANCIALS'}
        
        invalid = []
        for tok in tokens:
            up = tok.upper()
            if up in sql_keywords or up in known_non_columns or up in actual_columns:
                continue
            if tok.isdigit():
                continue
            invalid.append((up, "Unknown column"))
        return invalid

    def _rank_date_columns(self, candidates: List[Dict[str, Any]], task: str, sql_query: str) -> List[Dict[str, Any]]:
        """Simple date column ranking - let LLM handle complex logic."""
        # Just return date columns sorted by name - LLM will choose the right one
        return sorted(candidates, key=lambda x: x.get('column_name', ''))

    def _deterministic_validate_and_correct(self, sql_query: str, metadata_results: List[Dict[str, Any]], task: str) -> Tuple[str, List[str]]:
        """Simple column validation - let LLM handle complex corrections."""
        issues = []
        actual_names, _ = self._build_actual_columns(metadata_results)
        invalid = self._find_invalid_identifiers(sql_query, actual_names)
        
        # Only report unknown columns, let LLM fix them
        for ident, _ in invalid:
            issues.append(f"Unknown column {ident} not found in metadata; left as-is")
        
        return sql_query, issues

    def _detect_ambiguous_aliases(self, sql_query: str) -> List[str]:
        """Simple alias check - let LLM handle complex validation."""
        # Basic check only - LLM will handle complex alias issues
        return []

    def _check_data_type_violations(self, sql_query: str, metadata_results: List[Dict]) -> List[str]:
        """Simple data type check - let LLM handle complex validation."""
        # Basic check only - LLM will handle complex data type issues
        return []

    def _fix_ambiguous_aliases(self, sql_query: str) -> str:
        """Simple alias fix - let LLM handle complex validation."""
        # Return SQL unchanged - LLM will handle alias issues
        return sql_query

    def _deterministic_quality_checks(self, sql_query: str, metadata_results: List[Dict] = None) -> List[str]:
        """Simple structural checks - let LLM handle complex validation."""
        issues = []
        
        # Basic table name check
        if "ACTIVITYFACT" not in sql_query.upper():
            issues.append("Table should be edwelt_trn.activityfact")
        
        # Basic GROUP BY check
        if any(agg in sql_query.upper() for agg in ['SUM(', 'COUNT(', 'AVG(', 'MIN(', 'MAX(']):
            if 'GROUP BY' not in sql_query.upper():
                issues.append("Aggregation with non-aggregated columns but missing GROUP BY")
        
        return issues
    
    def _validate_sql_query(self, sql_query: str, metadata_results: List[Dict], task: str) -> Dict[str, Any]:
        """Comprehensive SQL validation combining deterministic checks with LLM validation."""
        
        # Deterministic pre-correction of hallucinated/unknown columns using metadata
        pre_corrected_sql, deterministic_issues = self._deterministic_validate_and_correct(sql_query, metadata_results, task)
        
        metadata_content = self._format_metadata_for_validation(metadata_results)
        # Build most complete column list for context
        actual_names, all_cols = self._build_actual_columns(metadata_results)
        actual_columns = sorted(list(actual_names))
        
        prompt = f"""
        You are a SQL expert for Amazon Redshift. Validate and correct the following SQL query.

        **CRITICAL RULE**: 
        - When TRANSACTIONSTATUS is used → date column MUST be LASTACTIONDATE
        - When TYPE is used (without status) → use FROMDATE for service dates
        - **ADJUSTMENT, CHARGE, PAYMENT are all TYPEs** → use FROMDATE for service dates, not POSTDATE
        - POSTDATE should only be used when explicitly asking about "posted" or "posting" dates
        - NEVER use LASTACTION (VARCHAR) for date filtering
        - NEVER use lastaction = "CREATED" ❌ instead you may use lastaction = "CREATE"
        - **IMPORTANT**: If the input SQL is already correct, DO NOT change it

        TASK: {task}
        AVAILABLE COLUMNS: {metadata_content}
        ACTUAL COLUMN NAMES: {', '.join(actual_columns)}
        SQL TO VALIDATE: {pre_corrected_sql}

        VALIDATION:
        1. Use only columns that exist in the database
        2. Date column selection:
           - TRANSACTIONSTATUS present → use LASTACTIONDATE
           - TYPE present (without status) → use FROMDATE for service dates
           - **ADJUSTMENT/CHARGE/PAYMENT queries** → use FROMDATE (service date), not POSTDATE
           - Only use POSTDATE when explicitly about "posted" dates
        3. Check syntax and logic
        4. Verify table name is edwelt_trn.activityfact
        5. **DO NOT change correct SQL** - only fix actual errors

        Return in this format:
        VALID: [true/false]
        CORRECTED_SQL: [SQL query - NO markdown, NO code blocks, just raw SQL]
        ISSUES_FOUND: [list of issues]
        
        CRITICAL: CORRECTED_SQL must contain ONLY the raw SQL query, no ```sql, no markdown formatting
        """
        
        try:
            response = self.llm.invoke(prompt)
            response_text = response.content.strip()
        except Exception as e:
            # Fallback: return deterministic validation results if LLM not available
            actual_names, _ = self._build_actual_columns(metadata_results)
            remaining_invalid = self._find_invalid_identifiers(pre_corrected_sql, actual_names)
            structural_issues = self._deterministic_quality_checks(pre_corrected_sql)
            is_valid = len(remaining_invalid) == 0 and len(structural_issues) == 0
            issues = deterministic_issues + structural_issues + [
                f"LLM validation unavailable: {str(e)}",
            ]
            return {
                "is_valid": is_valid,
                "corrected_sql": pre_corrected_sql,
                "issues_found": issues,
                "was_corrected": sql_query != pre_corrected_sql,
            }
        
        print(f"🔍 [SQL_CHECKER] LLM Response:")
        print(f"'{response_text}'")
        print(f"🔍 [SQL_CHECKER] Parsing response...")
        
        # Parse the response with proper multi-line handling
        is_valid = False
        corrected_sql = pre_corrected_sql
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
        
        # Post-LLM sanitization: ensure no new unknown columns were introduced
        post_invalid = self._find_invalid_identifiers(corrected_sql, actual_names)
        post_fix_issues: List[str] = []
        if post_invalid:
            corrected_sql, post_fix_issues = self._deterministic_validate_and_correct(corrected_sql, metadata_results, task)
        
        # Merge issues: deterministic pre-fix, post-fix, structural checks, then LLM-reported
        structural_issues = self._deterministic_quality_checks(corrected_sql, metadata_results)
        merged_issues = deterministic_issues + post_fix_issues + structural_issues + issues_found
        
        print(f"🔍 [SQL_CHECKER] Final parsed results:")
        print(f"  - is_valid: {is_valid}")
        print(f"  - corrected_sql: '{corrected_sql}'")
        print(f"  - issues_found: {merged_issues}")
        print(f"  - was_corrected: {sql_query != corrected_sql}")
        
        return {
            "is_valid": is_valid,
            "corrected_sql": corrected_sql,
            "issues_found": merged_issues,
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