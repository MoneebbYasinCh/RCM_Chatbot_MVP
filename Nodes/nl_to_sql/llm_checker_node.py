from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class LLMCheckerNode:
    """Node for checking if retrieved KPI is relevant to the task"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)  # Lower temp for more consistent yes/no decisions
    
    def __call__(self, state: NLToSQLState) -> NLToSQLState:
        """Check if retrieved KPI is relevant to the task"""
        task = state.get("task", "")
        kpi_results = state.get("kpi_rag_results", [])
        
        if not kpi_results:
            # No KPIs found, proceed to metadata retrieval
            state["llm_check_result"] = {
                "can_kpi_answer": False,
                "reasoning": "No KPIs found in retrieval",
                "should_exit": False
            }
            return state
        
        # Get the top KPI result
        top_kpi = kpi_results[0]
        kpi_metric = top_kpi.get("metric", "")
        kpi_description = top_kpi.get("description", "")
        kpi_report = top_kpi.get("report", "")
        kpi_score = top_kpi.get("score", 0)
        
        # Create prompt to evaluate KPI relevance
        prompt = f"""
        User wants: "{task}"
        Available KPI: "{kpi_metric}"
        Description: {kpi_description}
        
        Does this KPI match what the user is asking for?
        
        Examples of MATCHES:
        - "charges by dos" → "Charges by DOS (Date of Service)" = YES
        - "payment data" → "Payment Analytics" = YES  
        - "revenue report" → "Revenue by Department" = YES
        - "patient counts" → "Patient Volume Metrics" = YES
        
        Examples of NO MATCHES:
        - "charges data" → "Patient Demographics" = NO
        - "payment info" → "Provider Schedule" = NO
        
        Look for keyword overlap and conceptual similarity, not perfect text matching.
        
        Respond with only: YES or NO
        """
        
        response = self.llm.invoke(prompt)
        is_relevant = response.content.strip().upper() == "YES"
        
        # Decision logic - Use more reasonable threshold for semantic similarity
        should_exit = is_relevant and kpi_score > 0.4
        
        state["llm_check_result"] = {
            "can_kpi_answer": is_relevant,
            "should_exit": should_exit,
            "reasoning": response.content.strip(),
            "kpi_metric": kpi_metric,
            "kpi_score": kpi_score,
            "kpi_sql": top_kpi.get("sql_query", "")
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
        
        return state 