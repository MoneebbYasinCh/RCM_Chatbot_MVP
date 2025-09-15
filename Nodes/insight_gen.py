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
                final_response = "I'm sorry, but I couldn't retrieve the requested data due to an error: " + error_msg
                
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
        
        # Calculate actual totals from the data
        calculated_totals = self._calculate_actual_totals(data, original_query)
        
        # Add debug output to see the actual data
        print(f"[INSIGHT_GEN] Debug - Actual data shape: {data.shape}")
        data_columns = list(data.columns)
        print(f"[INSIGHT_GEN] Debug - Data columns: {data_columns}")
        print(f"[INSIGHT_GEN] Debug - First few rows of data:")
        print(data.head())
        print(f"[INSIGHT_GEN] Debug - Data summary: {data_summary}")
        print(f"[INSIGHT_GEN] Debug - Calculated totals: {calculated_totals}")
        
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
            kpi_context = "KPI Context: " + (kpi_results[0].get('description', '') if kpi_results else '')
        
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
        
        CALCULATED TOTALS FROM DATA:
        {calculated_totals}
        
        DATA SUMMARY: {data_summary}
        
        METADATA CONTEXT: """ + metadata_context + """
        
        KPI CONTEXT: """ + kpi_context
        
        ANALYSIS REQUIREMENTS:
        1. **USE THE CALCULATED TOTALS** - Use the exact calculated totals from the CALCULATED TOTALS section above, not placeholder values
        2. **Read the ACTUAL DATA values** - Look at the actual numbers in the data, not just the summary
        3. **Answer the user's specific question** - Don't provide generic insights that don't address what they asked
        4. **Be relevant and specific** - If they asked about closed claims in 2025, focus on that, not general trends
        5. **Avoid redundant information** - Don't repeat what the data obviously shows (e.g., "there are X claims")
        6. **Provide context when helpful** - Explain what the numbers mean in business terms
        7. **Only add insights if they add value** - If the data is straightforward, just answer the question clearly
        8. **Explain filtering logic using column descriptions** - When explaining how data was filtered, use column descriptions rather than column names
           - Instead of "filtered by FIRSTBILLEDDATE", say "filtered by the date when claims were first billed"
           - Instead of "filtered by TRANSACTIONSTATUS", say "filtered by the transaction status to identify billed claims"
           - Use the metadata descriptions to explain the business logic behind the filtering
        9. **Identify key columns used** - Look at the SQL query SELECT clause and WHERE clause to identify which columns were most important for the analysis
        10. **Use metadata descriptions** - When listing columns in the COLUMNS USED section, use the descriptions from the metadata context above
        11. **Adapt reasoning to question type** - Tailor the reasoning section based on what the user asked:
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
        - If user asks "How many closed claims in 2025?" and calculated_totals shows {"total_rows": 1234}:
          ✅ "There were 1,234 closed claims in 2025."
          ❌ "The data shows 1,234 claims. This represents a significant volume of closed claims..."
        
        - If user asks "Show me payments for procedure 99442" and calculated_totals shows {"total_paymentamount": 50000}:
          ✅ "Total payments for procedure 99442: $50,000.00 across X claims."
          ❌ "The data reveals payment patterns. The total amount is $50,000..."
        
        - If user asks "sum of all charges" and calculated_totals shows {"total_chargeamt": 1234567.89}:
          ✅ "The total sum of all charges is $1,234,567.89 across X records."
          ❌ "The total charges amount to approximately $1.2 million..."
        
        - If user asks "Bedford locations charges" and calculated_totals shows {"main_total": 371.00}:
          ✅ "The total sum of all charges for Bedford locations is $371.00."
          ❌ "The total sum of all charges for Bedford locations is $XX,XXX.XX."
        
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
                # Numeric column analysis - calculate actual totals
                numeric_cols = data.select_dtypes(include=['number']).columns
                for col in numeric_cols:
                    if data[col].notna().any():  # Skip if all null
                        min_val = data[col].min()
                        max_val = data[col].max()
                        mean_val = data[col].mean()
                        total_val = data[col].sum()
                        
                        total_str = "{:,.2f}".format(total_val) if total_val is not None else "0.00"
                        min_str = "{:,.2f}".format(min_val) if min_val is not None else "0.00"
                        max_str = "{:,.2f}".format(max_val) if max_val is not None else "0.00"
                        avg_str = "{:,.2f}".format(mean_val) if mean_val is not None else "0.00"
                        insights.append(col + ": Total=$" + total_str + ", Range=$" + min_str + "-$" + max_str + ", Average=$" + avg_str)
                
                # Add total summary if we have charge-related columns
                charge_cols = [col for col in numeric_cols if any(word in col.lower() for word in ['charge', 'payment', 'amount', 'total'])]
                if charge_cols:
                    grand_total = sum(data[col].sum() for col in charge_cols if data[col].notna().any())
                    if grand_total > 0:
                        grand_total_str = "{:,.2f}".format(grand_total) if grand_total is not None else "0.00"
                        insights.append("GRAND TOTAL: $" + grand_total_str + " across all charge columns")
                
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
                                insights.append(col + ": From " + min_date.strftime('%Y-%m-%d') + " to " + max_date.strftime('%Y-%m-%d'))
                        except:
                            pass  # Skip if date parsing fails
                
                # Categorical analysis (top values)
                categorical_cols = data.select_dtypes(include=['object']).columns
                for col in categorical_cols:
                    if 'date' not in col.lower() and data[col].notna().any():
                        value_counts = data[col].value_counts().head(3)
                        if len(value_counts) > 0:
                            top_values = ", ".join([str(val) + " (" + str(count) + ")" for val, count in value_counts.items()])
                            insights.append("Top " + col + ": " + top_values)
                
            except Exception as e:
                insights.append("Statistical analysis error: " + str(e))
        
        row_count_str = "{:,}".format(row_count) if row_count else "0"
        return "Dataset: " + row_count_str + " records\n" + "\n".join(insights[:8])  # Limit to 8 key insights
    
    def _calculate_actual_totals(self, data: pd.DataFrame, original_query: str) -> Dict[str, Any]:
        """
        Calculate actual totals from the data based on the user's query
        
        Args:
            data: DataFrame with results
            original_query: User's original question
            
        Returns:
            Dictionary with calculated totals and key metrics
        """
        if data.empty:
            return {"total_rows": 0, "calculated_totals": {}, "key_metrics": {}}
        
        calculated_totals = {}
        key_metrics = {}
        
        try:
            # Look for numeric columns that might represent totals/sums
            numeric_cols = data.select_dtypes(include=['number']).columns
            
            # Calculate totals for all numeric columns
            for col in numeric_cols:
                if data[col].notna().any():
                    total = data[col].sum()
                    calculated_totals[col] = total
            
            # If there's only one row and it looks like a summary row, use that
            if len(data) == 1 and any('total' in col.lower() or 'sum' in col.lower() for col in numeric_cols):
                for col in numeric_cols:
                    if data[col].notna().any():
                        key_metrics[f"main_total"] = data[col].iloc[0]
            
            # Look for charge/payment related columns
            charge_cols = [col for col in numeric_cols if any(word in col.lower() for word in ['charge', 'payment', 'amount', 'total'])]
            if charge_cols:
                for col in charge_cols:
                    if data[col].notna().any():
                        key_metrics[f"total_{col.lower()}"] = data[col].sum()
            
            # Special handling for total_charges column (common in KPI results)
            if 'total_charges' in data.columns:
                if data['total_charges'].notna().any():
                    key_metrics["total_charges"] = data['total_charges'].sum()
            
            key_metrics["total_rows"] = len(data)
            
        except Exception as e:
            print(f"[INSIGHT_GEN] Error calculating totals: {str(e)}")
        
        return {
            "total_rows": len(data),
            "calculated_totals": calculated_totals,
            "key_metrics": key_metrics
        }
    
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
            row_count_str = "{:,}".format(row_count) if row_count else "0"
            return "Found " + row_count_str + " records but couldn't analyze them: " + insights.get('analysis', 'Analysis error')
        
        # Just return the insights without extra formatting - let the LLM handle the structure
        return insights["analysis"]
    
    def _prepare_multi_task_summary(self, aggregated_data: List[Dict[str, Any]]) -> str:
        """
        Prepare a comprehensive summary of all task results
        """
        summary_parts = []
        
        for i, task_result in enumerate(aggregated_data):
            task_description = task_result.get("task_description", "Task " + str(i+1))
            data = task_result.get("data", pd.DataFrame())
            row_count = task_result.get("row_count", 0)
            columns = task_result.get("columns", [])
            
            summary_parts.append("\n📊 Task " + str(i+1) + ": " + task_description)
            row_count_str = "{:,}".format(row_count) if row_count else "0"
            summary_parts.append("   Rows: " + row_count_str + " | Columns: " + ', '.join(columns))
            
            if not data.empty:
                # Calculate basic stats for this task's data
                numeric_cols = data.select_dtypes(include=['number']).columns
                if len(numeric_cols) > 0:
                    stats = []
                    for col in numeric_cols[:3]:  # Limit to 3 key numeric columns
                        if data[col].notna().any():
                            total = data[col].sum()
                            avg = data[col].mean()
                            total_str = "{:,.2f}".format(total) if total is not None else "0.00"
                            avg_str = "{:,.2f}".format(avg) if avg is not None else "0.00"
                            stats.append(col + ": Total=$" + total_str + ", Avg=$" + avg_str)
                    if stats:
                        summary_parts.append("   Key Metrics: " + '; '.join(stats))
        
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
            kpi_context = "KPI Context: " + (kpi_results[0].get('description', '') if kpi_results else '')
        
        prompt = """
        You are an expert RCM analyst. Analyze the comprehensive data and provide insights that directly address the user's original question.
        
        USER'S ORIGINAL QUESTION: """ + original_query + """
        
        DATA SUMMARY FROM """ + str(len(aggregated_data)) + """ TASKS:
        """ + comprehensive_summary
        
        METADATA CONTEXT: """ + metadata_context + """
        
        KPI CONTEXT: """ + kpi_context
        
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
            return "Retrieved data from " + str(len(aggregated_data)) + " tasks but couldn't generate comprehensive analysis due to an error."
        
        # Just return the insights without extra formatting - let the LLM handle the structure
        return insights["analysis"]

def create_insight_gen_node():
    """
    Factory function to create an Insight Generation node
    
    Returns:
        InsightGenerationNode instance
    """
    return InsightGenerationNode()