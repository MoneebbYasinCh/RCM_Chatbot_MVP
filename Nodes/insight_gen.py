from typing import Dict, Any, List
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
import pandas as pd
import json

class InsightGenerationNode:
    """
    Insight Generation Node for RCM Healthcare Chatbot
    Analyzes Snowflake query results and generates meaningful insights and explanations
    """
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)
    
    def __call__(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate comprehensive insights from multiple Snowflake query results
        
        Args:
            state: Current state containing aggregated data from multiple tasks
            
        Returns:
            Updated state with generated insights and final response
        """
        # Check if we have aggregated data from multiple tasks
        aggregated_data = state.get("aggregated_data", [])
        workflow_status = state.get("workflow_status", "active")
        main_task_queue = state.get("main_task_queue", [])
        
        # Determine if this is a multi-task scenario
        total_tasks = len(main_task_queue)
        completed_tasks = len(aggregated_data)
        
        print(f"[INSIGHT_GEN] Total tasks: {total_tasks}, Completed tasks: {completed_tasks}")
        print(f"[INSIGHT_GEN] Workflow status: {workflow_status}")
        
        # Single task scenario (either 1 task or no aggregated data)
        if total_tasks <= 1 or not aggregated_data:
            print(f"[INSIGHT_GEN] Single task mode - generating insights for 1 task")
            redshift_results = state.get("redshift_results", {})
            print(f"[INSIGHT_GEN] Redshift results found: {redshift_results}")
            print(f"[INSIGHT_GEN] Redshift results keys: {list(redshift_results.keys()) if redshift_results else 'None'}")
            print(f"[INSIGHT_GEN] Redshift results type: {type(redshift_results)}")
            print(f"[INSIGHT_GEN] Redshift results empty: {not redshift_results}")
            print(f"[INSIGHT_GEN] Redshift status: {redshift_results.get('status', 'NO_STATUS')}")
            
            if not redshift_results or redshift_results.get("status") == "failed":
                error_msg = redshift_results.get("error", "No data available from Redshift")
                final_response = f"I'm sorry, but I couldn't retrieve the requested data due to an error: {error_msg}"
                
                ai_message = AIMessage(content=final_response)
                state["messages"].append(ai_message)
                state["final_response"] = final_response
                
                print(f"[INSIGHT_GEN] Error case: {error_msg}")
                return state
            
            # Single task mode - use existing logic
            return self._generate_single_task_insights(state, redshift_results)
        
        # Multi-task scenario - check if all tasks are completed
        if workflow_status != "ready_for_insights":
            print(f"[INSIGHT_GEN] Waiting for all tasks to complete. Status: {workflow_status}")
            return state
        
        print(f"[INSIGHT_GEN] Multi-task mode - generating comprehensive insights from {len(aggregated_data)} tasks")
        return self._generate_multi_task_insights(state, aggregated_data)
        
        # Extract data and metadata
        sql_query = snowflake_results.get("sql_query", "")
        data = snowflake_results.get("data", pd.DataFrame())
        row_count = snowflake_results.get("row_count", 0)
        columns = snowflake_results.get("columns", [])
        source = snowflake_results.get("source", "unknown")
        
        # Get original user query for context
        messages = state.get("messages", [])
        original_query = ""
        for msg in messages:
            if isinstance(msg, HumanMessage):
                original_query = msg.content
                break
        
        # Generate insights using LLM
        insights = self._generate_insights(
            original_query=original_query,
            sql_query=sql_query,
            data=data,
            row_count=row_count,
            columns=columns,
            source=source
        )
        
        # Create final response
        final_response = self._create_final_response(insights, data, row_count)
        
        # Update state
        state["insights"] = insights
        state["final_response"] = final_response
        
        # Add to messages
        ai_message = AIMessage(content=final_response)
        state["messages"].append(ai_message)
        
        print(f"[INSIGHT_GEN] Generated insights for {row_count} rows")
        print(f"[INSIGHT_GEN] Final response length: {len(final_response)} characters")
        
        return state
    
    def _generate_single_task_insights(self, state: Dict[str, Any], redshift_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate insights for a single task with context-aware analysis
        """
        # Extract data and metadata
        sql_query = redshift_results.get("sql_query", "")
        data = redshift_results.get("data", pd.DataFrame())
        row_count = redshift_results.get("row_count", 0)
        columns = redshift_results.get("columns", [])
        source = redshift_results.get("source", "unknown")
        
        # Get original user query from nl_to_sql_state
        nl_to_sql_state = state.get("nl_to_sql_state", {})
        original_query = nl_to_sql_state.get("task", "")
        
        # Get metadata and KPI context
        metadata_results = nl_to_sql_state.get("metadata_rag_results", [])
        kpi_results = nl_to_sql_state.get("kpi_rag_results", [])
        
        # Generate insights using LLM with full context
        insights = self._generate_insights_with_context(
            original_query=original_query,
            sql_query=sql_query,
            data=data,
            row_count=row_count,
            columns=columns,
            source=source,
            metadata_results=metadata_results,
            kpi_results=kpi_results
        )
        
        # Create final response
        final_response = self._create_final_response(insights, data, row_count)
        
        # Update state
        state["insights"] = insights
        state["final_response"] = final_response
        
        # Add to messages
        ai_message = AIMessage(content=final_response)
        state["messages"].append(ai_message)
        
        print(f"[INSIGHT_GEN] Generated single task insights for {row_count} rows")
        print(f"[INSIGHT_GEN] Final response length: {len(final_response)} characters")
        
        return state
    
    def _generate_multi_task_insights(self, state: Dict[str, Any], aggregated_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Generate comprehensive insights from multiple completed tasks
        """
        # Get original user query from nl_to_sql_state
        nl_to_sql_state = state.get("nl_to_sql_state", {})
        original_query = nl_to_sql_state.get("task", "")
        
        # Get metadata and KPI context
        metadata_results = nl_to_sql_state.get("metadata_rag_results", [])
        kpi_results = nl_to_sql_state.get("kpi_rag_results", [])
        
        # Prepare comprehensive data summary
        comprehensive_summary = self._prepare_multi_task_summary(aggregated_data)
        
        # Generate comprehensive insights with context
        insights = self._generate_comprehensive_insights_with_context(
            original_query, comprehensive_summary, aggregated_data, 
            metadata_results, kpi_results
        )
        
        # Create comprehensive final response
        final_response = self._create_comprehensive_response(insights, aggregated_data)
        
        # Update state
        state["insights"] = insights
        state["final_response"] = final_response
        
        # Add to messages
        ai_message = AIMessage(content=final_response)
        state["messages"].append(ai_message)
        
        print(f"[INSIGHT_GEN] Generated comprehensive insights from {len(aggregated_data)} tasks")
        print(f"[INSIGHT_GEN] Final response length: {len(final_response)} characters")
        
        return state
    
    def _generate_insights_with_context(self, original_query: str, sql_query: str, data: pd.DataFrame, 
                                      row_count: int, columns: list, source: str, 
                                      metadata_results: List[Dict], kpi_results: List[Dict]) -> Dict[str, Any]:
        """
        Generate intelligent, context-aware insights based on the original user question
        
        Args:
            original_query: User's original question
            sql_query: SQL query that was executed
            data: Results from Redshift
            row_count: Number of rows returned
            columns: Column names
            source: Source of the data
            metadata_results: Metadata context from retrieval
            kpi_results: KPI context if available
            
        Returns:
            Dictionary containing insights
        """
        # Prepare data summary for LLM
        data_summary = self._prepare_data_summary(data, columns, row_count)
        
        # Add debug output to see the actual data
        print(f"[INSIGHT_GEN] Debug - Actual data shape: {data.shape}")
        print(f"[INSIGHT_GEN] Debug - Data columns: {list(data.columns)}")
        print(f"[INSIGHT_GEN] Debug - First few rows of data:")
        print(data.head())
        print(f"[INSIGHT_GEN] Debug - Data summary: {data_summary}")
        
        # Format metadata context
        metadata_context = ""
        if metadata_results:
            metadata_context = "\n".join([
                f"- {col.get('column_name', '')}: {col.get('description', 'No description available')}"
                for col in metadata_results
            ])
        
        # Format KPI context
        kpi_context = ""
        if kpi_results:
            kpi_context = f"KPI Context: {kpi_results[0].get('description', '') if kpi_results else ''}"
        
        # Create intelligent analysis prompt
        prompt = f"""
        You are an expert RCM analyst. Analyze the data and provide insights that directly address the user's original question.
        
        USER'S ORIGINAL QUESTION: "{original_query}"
        
        SQL QUERY EXECUTED: {sql_query}
        
        FILTERING ANALYSIS:
        Analyze the WHERE clause in the SQL query to understand what filters were applied:
        - Look for date filters (e.g., EXTRACT(YEAR FROM column) = 2025, column >= '2025-01-01')
        - Look for status filters (e.g., column = 'BILLED', column = 'CLOSED')
        - Look for other conditions (e.g., column IS NOT NULL, column IN (...))
        - Use the metadata descriptions to explain what each filter means in business terms
        
        ACTUAL DATA (first 5 rows):
        {data.head().to_string()}
        
        DATA SUMMARY: {data_summary}
        
        METADATA CONTEXT: {metadata_context}
        
        KPI CONTEXT: {kpi_context}
        
        ANALYSIS REQUIREMENTS:
        1. **Read the ACTUAL DATA values** - Look at the actual numbers in the data, not just the summary
        2. **Answer the user's specific question** - Don't provide generic insights that don't address what they asked
        3. **Be relevant and specific** - If they asked about closed claims in 2025, focus on that, not general trends
        4. **Avoid redundant information** - Don't repeat what the data obviously shows (e.g., "there are X claims")
        5. **Provide context when helpful** - Explain what the numbers mean in business terms
        6. **Only add insights if they add value** - If the data is straightforward, just answer the question clearly
        7. **Explain filtering logic using column descriptions** - When explaining how data was filtered, use column descriptions rather than column names
           - Instead of "filtered by FIRSTBILLEDDATE", say "filtered by the date when claims were first billed"
           - Instead of "filtered by TRANSACTIONSTATUS", say "filtered by the transaction status to identify billed claims"
           - Use the metadata descriptions to explain the business logic behind the filtering
        8. **Identify key columns used** - Look at the SQL query SELECT clause and WHERE clause to identify which columns were most important for the analysis
        9. **Use metadata descriptions** - When listing columns in the COLUMNS USED section, use the descriptions from the metadata context above
        10. **Adapt reasoning to question type** - Tailor the reasoning section based on what the user asked:
            - Simple count questions → brief explanation of what the number means
            - Comparison questions → explain the differences and why they matter
            - Trend questions → provide context about the patterns
            - Complex analysis → deeper business insights and implications
        
        CRITICAL: Look at the ACTUAL DATA values in the table above, not just the summary statistics.
        
        AGGREGATION DETECTION:
        If the user asks for:
        - "sum of all rows" → Calculate and show the total sum across all data
        - "total sum" → Calculate and show the total sum across all data
        - "sum of all [column]" → Calculate and show the total sum of that specific column
        - "overall total" → Calculate and show the grand total
        
        When aggregation is requested:
        1. **Calculate the total sum** of the relevant numeric columns
        2. **Show the total first** - this is what they asked for
        3. **Then show sample data** if it's helpful for context
        4. **Use the actual calculated totals**, not just the first few rows
        
        EXAMPLES:
        - If user asks "How many closed claims in 2025?" and the data shows 1,234 in the first row:
          ✅ "There were 1,234 closed claims in 2025."
          ❌ "The data shows 1,234 claims. This represents a significant volume of closed claims..."
        
        - If user asks "Show me payments for procedure 99442" and the data shows $50,000 total:
          ✅ "Total payments for procedure 99442: $50,000 across X claims."
          ❌ "The data reveals payment patterns. The total amount is $50,000..."
        
        - If user asks "sum of all rows" and data has 13,764 rows with payment amounts:
          ✅ "The total sum of all 13,764 rows is $X,XXX,XXX.XX. Here are the first 5 rows for reference: [list first 5 rows]"
          ❌ "The first 5 rows show payments of $X,XXX.XX, $X,XXX.XX, etc."
        
        REASONING EXAMPLES:
        - Simple count: "This represents the total number of claims that met your criteria. Each claim represents a patient encounter that has been processed through the billing system."
        - Comparison: "The difference between these values suggests varying levels of activity across departments. Higher numbers typically indicate busier departments or more complex billing processes."
        - Trend analysis: "The data shows a pattern that suggests seasonal variations in claim processing, which is common in healthcare due to insurance cycles and patient behavior."
        - Business insight: "This analysis reveals opportunities for process improvement in departments with lower performance metrics, potentially indicating areas where workflow optimization could increase efficiency."
        
        RESPONSE FORMAT:
        Structure your response in this exact format:

        **ANSWER:**
        [Put the direct answer to the user's question here in bold]


        **REASONING:**
        [Provide intelligent reasoning based on what the user asked for. This could be:
        • An explanation of the data and what it means
        • A comparison between different values or time periods
        • Context about why certain numbers are significant
        • Business insights derived from the analysis
        • Simple clarification if the data is straightforward
        Adapt your reasoning to match the complexity and nature of the user's question]

        Use markdown formatting for better readability:
        - **bold** for the main answer
        - *italic* for emphasis on key points
        - Use bullet points for columns and reasoning
        - Keep the answer clear and easy to understand
        
        Generate your response:
        """
        
        try:
            response = self.llm.invoke(prompt)
            insights_text = response.content.strip()
            
            return {
                "analysis": insights_text,
                "data_summary": data_summary,
                "source": source,
                "row_count": row_count,
                "columns": columns,
                "status": "success",
                "original_query": original_query,
                "sql_query": sql_query
            }
        except Exception as e:
            print(f"[INSIGHT_GEN] Error generating insights: {e}")
            return {
                "analysis": f"Analysis unavailable due to error: {str(e)}",
                "data_summary": data_summary,
                "source": source,
                "row_count": row_count,
                "columns": columns,
                "status": "error",
                "original_query": original_query,
                "sql_query": sql_query
            }
    
    def _prepare_data_summary(self, data: pd.DataFrame, columns: list, row_count: int) -> str:
        """
        Calculate actual statistics and insights from the retrieved data
        
        Args:
            data: DataFrame with results
            columns: Column names
            row_count: Number of rows
            
        Returns:
            String with calculated insights from actual data
        """
        if row_count == 0:
            return "No data returned from the query."
        
        insights = []
        
        # Calculate real statistics from the data
        if not data.empty:
            try:
                # Numeric column analysis
                numeric_cols = data.select_dtypes(include=['number']).columns
                for col in numeric_cols:
                    if data[col].notna().any():  # Skip if all null
                        min_val = data[col].min()
                        max_val = data[col].max()
                        mean_val = data[col].mean()
                        total_val = data[col].sum()
                        
                        insights.append(f"{col}: Total=${total_val:,.2f}, Range=${min_val:,.2f}-${max_val:,.2f}, Average=${mean_val:,.2f}")
                
                # Date/Time analysis
                date_cols = data.select_dtypes(include=['datetime64', 'object']).columns
                for col in date_cols:
                    if 'date' in col.lower() and data[col].notna().any():
                        try:
                            # Try to convert to datetime if it's not already
                            if data[col].dtype == 'object':
                                date_series = pd.to_datetime(data[col], errors='coerce')
                            else:
                                date_series = data[col]
                            
                            date_series = date_series.dropna()
                            if len(date_series) > 0:
                                min_date = date_series.min()
                                max_date = date_series.max()
                                insights.append(f"{col}: From {min_date.strftime('%Y-%m-%d')} to {max_date.strftime('%Y-%m-%d')}")
                        except:
                            pass  # Skip if date parsing fails
                
                # Categorical analysis (top values)
                categorical_cols = data.select_dtypes(include=['object']).columns
                for col in categorical_cols:
                    if 'date' not in col.lower() and data[col].notna().any():
                        value_counts = data[col].value_counts().head(3)
                        if len(value_counts) > 0:
                            top_values = ", ".join([f"{val} ({count})" for val, count in value_counts.items()])
                            insights.append(f"Top {col}: {top_values}")
                
            except Exception as e:
                insights.append(f"Statistical analysis error: {str(e)}")
        
        return f"Dataset: {row_count:,} records\n" + "\n".join(insights[:8])  # Limit to 8 key insights
    
    def _create_final_response(self, insights: Dict[str, Any], data: pd.DataFrame, row_count: int) -> str:
        """
        Create a clean, concise response for the user
        
        Args:
            insights: Generated insights dictionary
            data: Query results
            row_count: Number of rows
            
        Returns:
            Clean response string
        """
        if insights["status"] == "error":
            return f"Found {row_count:,} records but couldn't analyze them: {insights.get('analysis', 'Analysis error')}"
        
        # Just return the insights without extra formatting - let the LLM handle the structure
        return insights["analysis"]
    
    def _prepare_multi_task_summary(self, aggregated_data: List[Dict[str, Any]]) -> str:
        """
        Prepare a comprehensive summary of all task results
        """
        summary_parts = []
        
        for i, task_result in enumerate(aggregated_data):
            task_description = task_result.get("task_description", f"Task {i+1}")
            data = task_result.get("data", pd.DataFrame())
            row_count = task_result.get("row_count", 0)
            columns = task_result.get("columns", [])
            
            summary_parts.append(f"\n📊 Task {i+1}: {task_description}")
            summary_parts.append(f"   Rows: {row_count:,} | Columns: {', '.join(columns)}")
            
            if not data.empty:
                # Calculate basic stats for this task's data
                numeric_cols = data.select_dtypes(include=['number']).columns
                if len(numeric_cols) > 0:
                    stats = []
                    for col in numeric_cols[:3]:  # Limit to 3 key numeric columns
                        if data[col].notna().any():
                            total = data[col].sum()
                            avg = data[col].mean()
                            stats.append(f"{col}: Total=${total:,.2f}, Avg=${avg:,.2f}")
                    if stats:
                        summary_parts.append(f"   Key Metrics: {'; '.join(stats)}")
        
        return "\n".join(summary_parts)
    
    def _generate_comprehensive_insights_with_context(self, original_query: str, comprehensive_summary: str, 
                                                    aggregated_data: List[Dict[str, Any]], 
                                                    metadata_results: List[Dict], kpi_results: List[Dict]) -> Dict[str, Any]:
        """
        Generate comprehensive insights from multiple task results with context
        """
        # Format metadata context
        metadata_context = ""
        if metadata_results:
            metadata_context = "\n".join([
                f"- {col.get('column_name', '')}: {col.get('description', 'No description available')}"
                for col in metadata_results
            ])
        
        # Format KPI context
        kpi_context = ""
        if kpi_results:
            kpi_context = f"KPI Context: {kpi_results[0].get('description', '') if kpi_results else ''}"
        
        prompt = f"""
        You are an expert RCM analyst. Analyze the comprehensive data and provide insights that directly address the user's original question.
        
        USER'S ORIGINAL QUESTION: "{original_query}"
        
        DATA SUMMARY FROM {len(aggregated_data)} TASKS:
        {comprehensive_summary}
        
        METADATA CONTEXT: {metadata_context}
        
        KPI CONTEXT: {kpi_context}
        
        ANALYSIS REQUIREMENTS:
        1. **Answer the user's specific question** - Focus on what they actually asked for
        2. **Be relevant and specific** - Don't provide generic insights that don't address their question
        3. **Avoid redundant information** - Don't repeat obvious data points
        4. **Provide cross-dataset insights** - If multiple datasets reveal patterns, mention them
        5. **Only add insights if they add value** - If the data is straightforward, just answer clearly
        6. **Identify key columns used** - Look at the data structure and identify which columns were most important for the analysis
        7. **Use metadata descriptions** - When listing columns in the COLUMNS USED section, use the descriptions from the metadata context above
        8. **Adapt reasoning to question type** - Tailor the reasoning section based on what the user asked:
            - Simple questions → brief explanation of what the data shows
            - Comparison questions → explain the differences and significance
            - Trend questions → provide context about the patterns across datasets
            - Complex analysis → deeper business insights and implications
        
        REASONING EXAMPLES:
        - Simple count: "This represents the total number of records across all data sources that met your criteria."
        - Comparison: "The differences between datasets suggest varying levels of activity or different processing workflows across different systems."
        - Trend analysis: "The patterns across multiple datasets reveal consistent trends that suggest systemic factors rather than isolated incidents."
        - Business insight: "This multi-source analysis reveals opportunities for process standardization and workflow optimization across different departments."
        
        RESPONSE FORMAT:
        Structure your response in this exact format:

        **ANSWER:**
        [Put the direct answer to the user's question here in bold]

        **COLUMNS USED:**
        [List the key columns that were used for this analysis with brief descriptions from the metadata context above. For example:
        • FIRSTBILLEDDATE: Date when claims were first billed to insurance
        • TRANSACTIONSTATUS: Current status of the claim transaction
        • PAYMENTAMOUNT: Dollar amount of the payment received]

        **REASONING:**
        [Provide intelligent reasoning based on what the user asked for. This could be:
        • An explanation of the data and what it means
        • A comparison between different values or time periods
        • Context about why certain numbers are significant
        • Business insights derived from the analysis
        • Simple clarification if the data is straightforward
        Adapt your reasoning to match the complexity and nature of the user's question]

        Use markdown formatting for better readability:
        - **bold** for the main answer
        - *italic* for emphasis on key points
        - Use bullet points for columns and reasoning
        - Keep the answer clear and easy to understand
        
        Generate your response:
        """
        
        try:
            response = self.llm.invoke(prompt)
            insights_text = response.content.strip()
            
            return {
                "analysis": insights_text,
                "comprehensive_summary": comprehensive_summary,
                "task_count": len(aggregated_data),
                "status": "success",
                "original_query": original_query
            }
        except Exception as e:
            print(f"[INSIGHT_GEN] Error generating comprehensive insights: {e}")
            return {
                "analysis": f"Comprehensive analysis unavailable due to error: {str(e)}",
                "comprehensive_summary": comprehensive_summary,
                "task_count": len(aggregated_data),
                "status": "error",
                "original_query": original_query
            }
    
    def _create_comprehensive_response(self, insights: Dict[str, Any], aggregated_data: List[Dict[str, Any]]) -> str:
        """
        Create comprehensive response with all task data
        """
        if insights["status"] == "error":
            return f"Retrieved data from {len(aggregated_data)} tasks but couldn't generate comprehensive analysis due to an error."
        
        # Just return the insights without extra formatting - let the LLM handle the structure
        return insights["analysis"]

def create_insight_gen_node():
    """
    Factory function to create an Insight Generation node
    
    Returns:
        InsightGenerationNode instance
    """
    return InsightGenerationNode()