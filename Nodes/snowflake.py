import os
import snowflake.connector
import pandas as pd
from dotenv import load_dotenv
from functools import lru_cache
from typing import Dict, Any
load_dotenv()

# Global single Snowflake connection for the app session
_snowflake_connection = None

def get_snowflake_connection():
    """Get or create a single Snowflake connection for the app session."""
    global _snowflake_connection
    if _snowflake_connection is not None:
        return _snowflake_connection

    SNOWFLAKE_USER = os.environ.get("SNOWFLAKE_USER")
    SNOWFLAKE_PASSWORD = os.environ.get("SNOWFLAKE_PASSWORD")
    SNOWFLAKE_ACCOUNT = os.environ.get("SNOWFLAKE_ACCOUNT")
    SNOWFLAKE_WAREHOUSE = os.environ.get("SNOWFLAKE_WAREHOUSE")
    SNOWFLAKE_DATABASE = os.environ.get("SNOWFLAKE_DATABASE")
    SNOWFLAKE_SCHEMA = os.environ.get("SNOWFLAKE_SCHEMA")

    connect_args = dict(
        user=SNOWFLAKE_USER,
        password=SNOWFLAKE_PASSWORD,
        account=SNOWFLAKE_ACCOUNT,
        warehouse=SNOWFLAKE_WAREHOUSE,
        database=SNOWFLAKE_DATABASE,
        schema=SNOWFLAKE_SCHEMA,
    )
    try:
        ctx = snowflake.connector.connect(**connect_args)
        _snowflake_connection = ctx
    except Exception as e:
        print(f"Connection error: {e}")
        raise
    return _snowflake_connection

@lru_cache(maxsize=50)
def run_snowflake_query_cached(sql: str) -> pd.DataFrame:
    """
    Cached version of Snowflake query execution.
    """
    ctx = get_snowflake_connection()
    try:
        df = pd.read_sql(sql, ctx)
        return df
    except Exception as e:
        print(f"Query error: {e}")
        raise

def run_snowflake_query(sql: str) -> pd.DataFrame:
    """
    Executes a SQL query on Snowflake and returns the result as a pandas DataFrame.
    """
    return run_snowflake_query_cached(sql)

def snowflake_executor(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Snowflake executor node that works with RCMState.
    Receives SQL from NL-to-SQL subgraph and executes it on Snowflake.
    """
    # Get SQL from NL-to-SQL subgraph state
    nl_to_sql_state = state.get("nl_to_sql_state", {})
    sql_query = nl_to_sql_state.get("sql_query")
    
    # If no SQL from subgraph, check if we have KPI SQL from early exit
    if not sql_query:
        llm_check_result = nl_to_sql_state.get("llm_check_result", {})
        kpi_sql = llm_check_result.get("kpi_sql", "")
        
        if kpi_sql:
            sql_query = kpi_sql
            print(f"[SNOWFLAKE] Using KPI SQL from early exit: {sql_query}")
        else:
            state["error_message"] = "No SQL query provided from NL-to-SQL subgraph or KPI"
            return state
    
    try:
        # Execute the SQL query
        data = run_snowflake_query(sql_query)
        
        # Get current task information
        current_task = nl_to_sql_state.get("current_task", {})
        task_id = current_task.get("id", "unknown_task")
        task_description = current_task.get("description", "Unknown task")
        
        # If task description is still "Unknown task", try to get it from the task field
        if task_description == "Unknown task":
            task_description = nl_to_sql_state.get("task", "Unknown task")
            print(f"[SNOWFLAKE] Using task from nl_to_sql_state.task: {task_description}")
        
        print(f"[SNOWFLAKE] Task ID: {task_id}")
        print(f"[SNOWFLAKE] Task Description: {task_description}")
        
        # Store results in state for this specific task
        task_result = {
            "task_id": task_id,
            "task_description": task_description,
            "sql_query": sql_query,
            "data": data,
            "row_count": len(data),
            "columns": list(data.columns) if hasattr(data, 'columns') else [],
            "status": "success",
            "source": "kpi_early_exit" if "kpi_sql" in nl_to_sql_state.get("llm_check_result", {}) else "nl_to_sql_subgraph"
        }
        
        # Initialize aggregated data if not exists
        if "aggregated_data" not in state:
            state["aggregated_data"] = []
        if "task_results" not in state:
            state["task_results"] = {}
        
        # Store this task's result
        state["task_results"][task_id] = task_result
        state["aggregated_data"].append(task_result)
        
        # Also store in snowflake_results for backward compatibility
        state["snowflake_results"] = task_result
        
        print(f"[SNOWFLAKE] Task {task_id} completed: {task_description}")
        print(f"[SNOWFLAKE] Results: {len(data)} rows, {list(data.columns)} columns")
        print(f"[SNOWFLAKE] Total tasks completed: {len(state['aggregated_data'])}")
        
        # Check if all tasks are completed
        main_task_queue = state.get("main_task_queue", [])
        completed_tasks = len(state["aggregated_data"])
        total_tasks = len(main_task_queue)
        
        if completed_tasks >= total_tasks:
            print(f"[SNOWFLAKE] All {total_tasks} tasks completed! Ready for comprehensive analysis.")
            state["workflow_status"] = "ready_for_insights"
        else:
            print(f"[SNOWFLAKE] {completed_tasks}/{total_tasks} tasks completed. Continuing...")
            state["workflow_status"] = "active"
        
        print(f"[SNOWFLAKE] Executed query: {sql_query}")
        print(f"[SNOWFLAKE] Results: {len(data)} rows, {list(data.columns)} columns")
        
    except Exception as e:
        error_msg = f"Snowflake query failed: {str(e)}"
        state["error_message"] = error_msg
        state["snowflake_results"] = {
            "sql_query": sql_query,
            "error": error_msg,
            "status": "failed"
        }
        print(f"[SNOWFLAKE] Error: {e}")
    
    return state

def create_snowflake_node():
    """
    Create the Snowflake node for the RCM workflow.
    """
    return snowflake_executor

def snowflake_node(state: 'ChatState') -> 'ChatState':
    """
    Snowflake Node (refactored):
    - Inputs (from state): MAIN_QUERY (authoritative), INITIAL_PARAMS (optional), schema (optional), error_message (if any)
    - Outputs (to state): data, error_message (if any)
    - Only uses MAIN_QUERY for execution, and INITIAL_PARAMS for setup.
    """
    initial_params = state.get("INITIAL_PARAMS")
    main_query = state.get("MAIN_QUERY")
    # Intercept LLM error messages
    if main_query and main_query.strip().startswith("ERROR:"):
        state["error_message"] = main_query
        state["retry_sql"] = False
        return state
    try:
        ctx = get_snowflake_connection()
        db = os.environ.get("SNOWFLAKE_DATABASE")
        schema = os.environ.get("SNOWFLAKE_SCHEMA")
        if db:
            ctx.cursor().execute(f"USE DATABASE {db}")
        if schema:
            ctx.cursor().execute(f"USE SCHEMA {schema}")
        # Execute initial params if present
        if initial_params:
            for stmt in initial_params.split(';'):
                stmt = stmt.strip()
                if stmt:
                    if (stmt.startswith("'") and stmt.endswith("'")) or (stmt.startswith('"') and stmt.endswith('"')):
                        stmt = stmt[1:-1]
                    ctx.cursor().execute(stmt)
        if not main_query:
            raise ValueError("No MAIN_QUERY provided in state.")
        # Remove leading/trailing quotes from main query if present
        query_to_run = main_query
        if (query_to_run.startswith("'") and query_to_run.endswith("'")) or (query_to_run.startswith('"') and query_to_run.endswith('"')):
            query_to_run = query_to_run[1:-1]
        import pandas as pd
        data = pd.read_sql(query_to_run, ctx)
        if isinstance(data, pd.DataFrame):
            print("[SNOWFLAKE RESULT] Columns:", list(data.columns))
            print("[SNOWFLAKE RESULT] Sample Rows:\n", data.head(3).to_string(index=False))
        else:
            print(f"[SNOWFLAKE RESULT] Type: {type(data)} | Preview: {str(data)[:200]}")
        state["data"] = data
        state["retry_sql"] = False
        state["retry_data"] = False
        state["error_message"] = None
    except Exception as e:
        state["error_message"] = f"Snowflake query failed: {str(e)}"
        state["retry_sql"] = True
        state["retry_data"] = False
        print(f"Snowflake error: {e}")
    return state

if __name__ == "__main__":
    sql = input("Enter the SQL query to run on Snowflake:\n")
    df = run_snowflake_query(sql)
    print(df) 