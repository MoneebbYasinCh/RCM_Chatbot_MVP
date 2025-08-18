from typing import Dict, Any, List, Tuple, Set
import re
import os
import csv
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
        """Detect identifiers that look like columns but are not in actual_columns. Return (IDENT, context)."""
        cleaned = self._strip_sql_strings(sql_query)
        tokens = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", cleaned))
        sql_keywords = {
            'SELECT','FROM','WHERE','GROUP','BY','ORDER','AS','SUM','COUNT','AVG','MIN','MAX','NVL','COALESCE','CASE','WHEN','THEN','ELSE','END',
            'AND','OR','IN','ON','JOIN','LEFT','RIGHT','INNER','OUTER','EXTRACT','YEAR','MONTH','DAY','DESC','ASC','DISTINCT','DATEADD','BETWEEN','CAST','DATE','TIMESTAMP',
            'TRUE','FALSE','LIKE','NOT','IS','NULL','HAVING','OVER','PARTITION','ALL'
        }
        known_non_columns = {'EDWELT_TRN','ACTIVITYFACT','ATHENAHEALTH','FINANCIALS'}
        invalid: List[Tuple[str, str]] = []
        for tok in tokens:
            up = tok.upper()
            if up in sql_keywords or up in known_non_columns:
                continue
            if re.fullmatch(r"\d+", tok):
                continue
            if up not in actual_columns:
                context = 'generic'
                if re.search(rf"EXTRACT\s*\(\s*YEAR\s*FROM\s*{re.escape(tok)}\s*\)", cleaned, flags=re.IGNORECASE):
                    context = 'date'
                invalid.append((up, context))
        return invalid

    def _rank_date_columns(self, candidates: List[Dict[str, Any]], task: str, sql_query: str) -> List[Dict[str, Any]]:
        """Rank date/timestamp columns by relevance to the task and SQL."""
        task_l = task.lower()
        sql_l = sql_query.lower()
        scored: List[Tuple[int, Dict[str, Any]]] = []
        for col in candidates:
            desc = (col.get('description') or '').lower()
            name = (col.get('column_name') or '').upper()
            dtype = (col.get('data_type') or '').upper()
            score = 0
            if 'DATE' in dtype or 'TIMESTAMP' in dtype:
                score += 2
            if 'payment' in task_l or "type = 'payment'" in sql_l:
                if 'post' in desc or 'posted' in desc:
                    score += 4
                if 'transaction' in desc:
                    score += 2
            if 'service' in desc:
                score += 1
            if 'close' in desc:
                score += 2
            if 'last action' in desc or 'LASTACTION' in name:
                score += 1
            for token in set(re.findall(r"[a-zA-Z]+", task_l)):
                if token and token in desc:
                    score += 1
            scored.append((score, col))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [col for s, col in scored if s > 0]

    def _deterministic_validate_and_correct(self, sql_query: str, metadata_results: List[Dict[str, Any]], task: str) -> Tuple[str, List[str]]:
        """Validate unknown columns deterministically and replace using metadata-driven best matches (no hard-coding)."""
        issues: List[str] = []
        actual_names, all_cols = self._build_actual_columns(metadata_results)
        invalid = self._find_invalid_identifiers(sql_query, actual_names)
        corrected_sql = sql_query
        
        # Fix ambiguous aliases first
        corrected_sql = self._fix_ambiguous_aliases(corrected_sql)
        
        if not invalid:
            return corrected_sql, issues
        
        # Fix common YEAR extraction from string MONTH formats
        # Detect if MONTH exists in metadata and is a string 'MM/YYYY'
        month_meta = next((c for c in all_cols if (c.get('column_name','').upper() == 'MONTH')), None)
        if month_meta:
            # If SQL uses EXTRACT(YEAR FROM CAST(MONTH || '-01' AS DATE)), rewrite safely using SPLIT_PART
            pat = re.compile(r"EXTRACT\(\s*YEAR\s*FROM\s*CAST\(\s*MONTH\s*\|\|\s*'-01'\s*AS\s*DATE\s*\)\s*\)", re.IGNORECASE)
            if pat.search(corrected_sql):
                # Try both patterns; by metadata the sample shows MM/YYYY
                replacement = "CAST(SPLIT_PART(MONTH, '/', 2) AS INT)"
                corrected_sql = pat.sub(replacement, corrected_sql)
                issues.append("Rewrote year extraction from MONTH using SPLIT_PART(MONTH, '/', 2) to avoid invalid date cast")
        
        date_candidates = [c for c in all_cols if 'DATE' in (c.get('data_type','').upper()) or 'TIMESTAMP' in (c.get('data_type','').upper())]
        for ident, context in invalid:
            replacement = None
            if context == 'date' and date_candidates:
                ranked = self._rank_date_columns(date_candidates, task, sql_query)
                if ranked:
                    replacement = ranked[0]['column_name'].upper()
            if not replacement:
                # More precise matching - prefer exact matches first
                for c in all_cols:
                    cname = (c.get('column_name') or '').upper()
                    if ident == cname:  # Exact match
                        replacement = cname
                        break
                    elif ident in cname and cname != ident:  # Substring match, but not exact
                        # Only use substring match if it's a reasonable replacement
                        # Avoid replacing LASTACTIONDATE with LASTACTION
                        if not (ident == 'LASTACTIONDATE' and cname == 'LASTACTION'):
                            replacement = cname
                            break
            if replacement and replacement != ident:
                corrected_sql = re.sub(rf"\b{re.escape(ident)}\b", replacement, corrected_sql, flags=re.IGNORECASE)
                issues.append(f"Replaced unknown column {ident} with {replacement} based on metadata")
            else:
                issues.append(f"Unknown column {ident} not found in metadata; left as-is")
        return corrected_sql, issues

    def _detect_ambiguous_aliases(self, sql_query: str) -> List[str]:
        """Detect ambiguous column aliases that could cause ORDER BY conflicts."""
        issues: List[str] = []
        sql_u = sql_query.upper()
        
        # Extract all column aliases from SELECT clause
        select_match = re.search(r"SELECT\s+(.*?)\s+FROM\s", sql_u, flags=re.DOTALL)
        if not select_match:
            return issues
            
        select_clause = select_match.group(1)
        aliases = []
        
        # Find all AS aliases
        as_pattern = r"\bAS\s+([A-Z_][A-Z0-9_]*)\b"
        for match in re.finditer(as_pattern, select_clause):
            alias = match.group(1)
            aliases.append(alias)
        
        # Check for duplicates
        seen = set()
        duplicates = set()
        for alias in aliases:
            if alias in seen:
                duplicates.add(alias)
            seen.add(alias)
        
        if duplicates:
            issues.append(f"Ambiguous column aliases detected: {', '.join(duplicates)}. This will cause ORDER BY conflicts.")
            
        return issues

    def _check_data_type_violations(self, sql_query: str, metadata_results: List[Dict]) -> List[str]:
        """Check for data type violations, especially VARCHAR columns used in date operations."""
        issues = []
        
        # Build column data type lookup
        column_types = {}
        for col in metadata_results:
            col_name = col.get('column_name', '').upper()
            data_type = col.get('data_type', '').upper()
            if col_name and data_type:
                column_types[col_name] = data_type
        
        # Check for EXTRACT(YEAR FROM column) patterns
        extract_pattern = r"EXTRACT\s*\(\s*YEAR\s+FROM\s+([A-Z_][A-Z0-9_]*)\s*\)"
        for match in re.finditer(extract_pattern, sql_query, re.IGNORECASE):
            column_name = match.group(1).upper()
            if column_name in column_types:
                data_type = column_types[column_name]
                if 'VARCHAR' in data_type or 'CHAR' in data_type:
                    issues.append(f"Cannot use EXTRACT(YEAR FROM {column_name}) - {column_name} is {data_type}, not a date type")
        
        # Check for other date functions on non-date columns
        date_functions = [
            r"EXTRACT\s*\(\s*MONTH\s+FROM\s+([A-Z_][A-Z0-9_]*)\s*\)",
            r"EXTRACT\s*\(\s*DAY\s+FROM\s+([A-Z_][A-Z0-9_]*)\s*\)",
            r"DATE_PART\s*\(\s*['\"]YEAR['\"]\s*,\s*([A-Z_][A-Z0-9_]*)\s*\)",
            r"DATE_PART\s*\(\s*['\"]MONTH['\"]\s*,\s*([A-Z_][A-Z0-9_]*)\s*\)",
            r"DATE_PART\s*\(\s*['\"]DAY['\"]\s*,\s*([A-Z_][A-Z0-9_]*)\s*\)"
        ]
        
        for pattern in date_functions:
            for match in re.finditer(pattern, sql_query, re.IGNORECASE):
                column_name = match.group(1).upper()
                if column_name in column_types:
                    data_type = column_types[column_name]
                    if 'VARCHAR' in data_type or 'CHAR' in data_type:
                        issues.append(f"Cannot use date extraction on {column_name} - it is {data_type}, not a date type")
        
        return issues

    def _fix_ambiguous_aliases(self, sql_query: str) -> str:
        """Fix ambiguous column aliases by making them unique."""
        sql_u = sql_query.upper()
        
        # Extract SELECT clause
        select_match = re.search(r"SELECT\s+(.*?)\s+FROM\s", sql_u, flags=re.DOTALL)
        if not select_match:
            return sql_query
            
        select_clause = select_match.group(1)
        original_select = select_clause
        
        # Find all AS aliases and their positions
        as_matches = list(re.finditer(r"\bAS\s+([A-Z_][A-Z0-9_]*)\b", select_clause))
        aliases = {}
        
        # Build alias frequency map
        for match in as_matches:
            alias = match.group(1)
            if alias not in aliases:
                aliases[alias] = []
            aliases[alias].append(match)
        
        # Fix duplicates by appending numbers
        fixed_select = select_clause
        for alias, matches in aliases.items():
            if len(matches) > 1:
                # Replace duplicates with numbered versions
                for i, match in enumerate(matches[1:], 2):  # Start from 2 for second occurrence
                    old_alias = f"AS {alias}"
                    new_alias = f"AS {alias}_{i}"
                    # Replace in reverse order to maintain positions
                    fixed_select = fixed_select[:match.start()] + new_alias + fixed_select[match.end():]
        
        # Replace the SELECT clause in the original query
        if fixed_select != original_select:
            sql_query = sql_query.replace(select_clause, fixed_select)
            
        return sql_query

    def _deterministic_quality_checks(self, sql_query: str, metadata_results: List[Dict] = None) -> List[str]:
        """Additional simple structural checks: table name and GROUP BY presence when needed."""
        issues: List[str] = []
        sql_u = sql_query.upper()
        # Table name check: prefer a FROM referencing ACTIVITYFACT, ignore FROM inside expressions like EXTRACT(... FROM ...) or CAST(...)
        from_matches = list(re.finditer(r"\bFROM\s+([A-Z0-9_\.]+)", sql_u))
        table_ref = None
        for m in from_matches:
            cand = m.group(1)
            if "ACTIVITYFACT" in cand:
                table_ref = cand
                break
        if table_ref is None and from_matches:
            table_ref = from_matches[-1].group(1)
        if table_ref:
            if "ACTIVITYFACT" not in table_ref:
                issues.append(f"Unexpected table '{table_ref}'. Expected ACTIVITYFACT")
        else:
            issues.append("Unable to detect FROM table")
        # GROUP BY check when aggregates used with non-aggregated columns
        if re.search(r"\b(SUM|COUNT|AVG|MIN|MAX)\s*\(", sql_u):
            # Extract select list
            sel = None
            msel = re.search(r"SELECT\s+(.*?)\s+FROM\s", sql_u, flags=re.DOTALL)
            if msel:
                sel = msel.group(1)
                # Remove aggregate function arguments to avoid capturing columns inside
                sel_no_aggs = re.sub(r"(SUM|COUNT|AVG|MIN|MAX)\s*\([^\)]*\)", "", sel)
                # Find identifier-like tokens
                tokens = re.findall(r"\b[A-Z_][A-Z0-9_]*\b", sel_no_aggs)
                # Filter out keywords
                keywords = {"AS","DISTINCT","CASE","WHEN","THEN","ELSE","END"}
                cols = [t for t in tokens if t not in keywords]
                if cols:
                    if "GROUP BY" not in sql_u:
                        issues.append("Aggregation with non-aggregated columns but missing GROUP BY")
        
        # Check for ambiguous aliases
        alias_issues = self._detect_ambiguous_aliases(sql_query)
        issues.extend(alias_issues)
        
        # Check for data type violations in date operations
        if metadata_results:
            data_type_issues = self._check_data_type_violations(sql_query, metadata_results)
            issues.extend(data_type_issues)
        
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

        TASK: {task}

        AVAILABLE COLUMNS (from edwelt_trn.activityfact):
        {metadata_content}

        ACTUAL COLUMN NAMES IN DATABASE:
        {', '.join(actual_columns)}

        SQL QUERY TO VALIDATE:
        {pre_corrected_sql}

        VALIDATION REQUIREMENTS:
        1. **Syntax Check**: Ensure proper SQL syntax for Amazon Redshift
        2. **Column Validation**: ONLY use columns that exist in the metadata above - this is CRITICAL
        3. **Table Name**: Must use edwelt_trn.activityfact
        4. **Logic Check**: Ensure the query logic makes sense for the task
        5. **Hallucination Check**: Remove any columns/tables that don't exist
        6. **Redshift Compatibility**: Use proper Redshift functions and syntax (no TO_CHAR/TO_DATE like Snowflake)
        7. **Performance**: Ensure efficient query structure
        8. **Follow Metadata Descriptions**: Read metadata descriptions for business rules

        CRITICAL CONSTRAINTS:
        - Do NOT introduce any column names that are not in ACTUAL COLUMN NAMES IN DATABASE.
        - If KPI SQL shows aliases like "fromdate as servicedate", treat the alias as non-existent. Always use the real column from the metadata (e.g., FROMDATE).
        - If a "service date" concept is needed, choose the most appropriate real column from metadata descriptions (e.g., FROMDATE, TODATE, POSTDATE, LASTACTIONDATE), but only by its actual name.
        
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
        - POSTDATE: Main transaction post date (preferred for most queries)
        - LASTACTIONDATE: Use when TRANSACTIONSTATUS is involved (per metadata description)
        - CLOSEDPOSTDATE: Only for closed date queries
        - CHARGEPOSTDATE: Only for charge post date queries
        
        IMPORTANT: When user specifically mentions "lastactiondate" or "last action date", use LASTACTIONDATE column, not CLOSEDPOSTDATE
        
        CRITICAL: NEVER use LASTACTION for date filtering - it's VARCHAR(20) containing action types like "CLOSE", "BILL", "ERA", NOT dates!
        - LASTACTIONDATE is a DATE column for the date of the last action
        - LASTACTION is a VARCHAR column for the type of last action
        
        DATE HANDLING:
        - For year queries (e.g., "2025"), use proper date range comparisons
        - For month queries, use proper date range comparisons
        - For date ranges, use proper date literals: 'YYYY-MM-DD'
        - Do NOT use string matching like MONTH LIKE '2025%' - use proper date comparisons
        
        DATA TYPE VALIDATION:
        - Check column data types before using them in date operations
        - ONLY use TIMESTAMP, DATE, or DATETIME columns for EXTRACT(YEAR FROM ...)
        - NEVER use VARCHAR columns for date operations
        - For VARCHAR columns that contain date-like data (e.g., MONTH with 'MM/YYYY' format), use SPLIT_PART instead of EXTRACT
        - Always verify the actual data type from the metadata before suggesting date operations
        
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
        8. RESPECT USER PREFERENCES: If the user explicitly mentions a specific column name (like "lastactiondate"), use that column unless it doesn't exist in the database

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