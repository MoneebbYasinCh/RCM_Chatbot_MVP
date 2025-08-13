from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class LLMCheckerNode:
    """Node for checking if retrieved KPI is relevant to the task"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0.2)  # Faster model for yes/no decisions
    
    def __call__(self, state: NLToSQLState) -> Dict[str, Any]:
        """Check if retrieved KPI is relevant to the task. Returns only llm_check_result to avoid concurrent key updates."""
        task = state.get("task", "")
        kpi_results = state.get("kpi_rag_results", [])
        
        if not kpi_results:
            # No KPIs found, proceed to metadata retrieval
            return {
                "llm_check_result": {
                    "can_kpi_answer": False,
                    "reasoning": "No KPIs found in retrieval",
                    "should_exit": False,
                }
            }
        
        # Get the top KPI result
        top_kpi = kpi_results[0]
        kpi_metric = top_kpi.get("metric", "")
        kpi_description = top_kpi.get("description", "")
        kpi_report = top_kpi.get("report", "")
        kpi_score = top_kpi.get("score", 0)
        
        # Create prompt to evaluate KPI relevance
        prompt = f"""
        You are an expert at matching user requests to available KPIs. Analyze if the KPI can answer the user's question.

        USER REQUEST: "{task}"
        
        AVAILABLE KPI: "{kpi_metric}"
        KPI DESCRIPTION: {kpi_description}
        KPI REPORT: {kpi_report}

        EVALUATION CRITERIA:
        1. **Keyword Matching**: Look for key terms like "payment", "charge", "DOS", "date of service", "revenue", etc.
        2. **Conceptual Similarity**: Does the KPI measure what the user is asking about?
        3. **Time Dimension**: If user mentions "by DOS" or "by date", does KPI group by date?
        4. **Metric Type**: If user asks for payments, does KPI calculate payment amounts?

        EXAMPLES OF GOOD MATCHES:
        - "what is the current net payment by DOS?" → "Payments By DOS (Date of Service)" = YES
        - "show me charges by date of service" → "Charges by DOS (Date of Service)" = YES
        - "payment data by DOS" → "Payments By DOS (Date of Service)" = YES
        - "net payment by DOS" → "Payments By DOS (Date of Service)" = YES
        - "charges by dos" → "Charges by DOS (Date of Service)" = YES
        - "revenue by department" → "Revenue by Department" = YES
        - "patient counts" → "Patient Volume Metrics" = YES

        EXAMPLES OF NO MATCHES:
        - "payment data" → "Provider Schedule" = NO
        - "charges data" → "Patient Demographics" = NO
        - "revenue info" → "Provider Schedule" = NO

        ANALYSIS:
        - User wants: {task}
        - KPI provides: {kpi_metric}
        - KPI description: {kpi_description}
        
        Does this KPI directly answer what the user is asking for?
        
        Respond with only: YES or NO
        """
        
        response = self.llm.invoke(prompt)
        is_relevant = response.content.strip().upper() == "YES"
        
        # Decision logic - Use more reasonable threshold for semantic similarity
        should_exit = is_relevant and kpi_score > 0.4
        
        llm_check_result = {
            "can_kpi_answer": is_relevant,
            "should_exit": should_exit,
            "reasoning": response.content.strip(),
            "kpi_metric": kpi_metric,
            "kpi_score": kpi_score,
            "kpi_sql": top_kpi.get("sql_query", ""),
        }
        
        print(f"LLM Check Result:")
        print(f"  Task: {task}")
        print(f"  KPI: {kpi_metric}")
        print(f"  Relevance Score: {kpi_score:.3f} (threshold: >0.4)")
        print(f"  Is Relevant: {is_relevant}")
        print(f"  Should Exit: {should_exit}")
        print(f"  Reasoning: {response.content.strip()}")
        
        if should_exit:
            print(f"🎯 [KPI MATCH] Using KPI SQL instead of generating new query!")
        elif is_relevant and kpi_score <= 0.4:
            print(f"⚠️ [KPI THRESHOLD] KPI is relevant but score {kpi_score:.3f} below threshold 0.4")
        elif not is_relevant and kpi_score > 0.4:
            print(f"⚠️ [LLM DISAGREEMENT] Good score {kpi_score:.3f} but LLM said not relevant - check prompt!")
        
        return {"llm_check_result": llm_check_result}