from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from .state import NLToSQLState

class LLMCheckerNode:
    """Node for intelligently deciding what to do with retrieved KPI results"""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.1)  # More capable model for complex decisions
    
    def __call__(self, state: NLToSQLState) -> Dict[str, Any]:
        """
        Intelligently decide what to do with the retrieved KPI based on how well it matches the user's task.
        Returns a decision type that determines the next path in the workflow.
        """
        task = state.get("task", "")
        kpi_results = state.get("kpi_rag_results", [])
        
        if not kpi_results:
            # No KPIs found, proceed to metadata retrieval
            return {
                "llm_check_result": {
                    "decision_type": "metadata_retrieval",
                    "reasoning": "No KPIs found in retrieval",
                    "kpi_metric": "",
                    "kpi_score": 0,
                    "kpi_sql": "",
                }
            }
        
        # Get the top KPI result
        top_kpi = kpi_results[0]
        kpi_metric = top_kpi.get("metric", "")
        kpi_description = top_kpi.get("description", "")
        kpi_report = top_kpi.get("report", "")
        kpi_score = top_kpi.get("score", 0)
        kpi_sql = top_kpi.get("sql_query", "")
        
        # Create comprehensive prompt for intelligent decision making
        prompt = f"""
        You are an expert at analyzing how well retrieved KPIs match user requests and deciding the best course of action.

        USER REQUEST: "{task}"
        
        RETRIEVED KPI: "{kpi_metric}"
        KPI DESCRIPTION: {kpi_description}
        KPI REPORT: {kpi_report}
        KPI SIMILARITY SCORE: {kpi_score:.3f}

        DECISION CRITERIA - Choose the most appropriate action:

        1. **PERFECT_MATCH** → Use KPI directly
           - KPI exactly matches what user is asking for
           - No modifications needed
           - High confidence the KPI will answer the user's question

        2. **NEEDS_MINOR_EDIT** → Edit the KPI
           - KPI is very close but needs small adjustments
           - Same core concept but different filtering/grouping/metrics
           - Can be improved with minor SQL modifications

        3. **NOT_RELEVANT** → Use metadata retrieval
           - KPI doesn't match the user's request
           - Different concept entirely
           - Better to generate new SQL from scratch

        EXAMPLES:

        PERFECT_MATCH:
        - User: "show me payments by DOS" → KPI: "Payments By DOS (Date of Service)" → PERFECT_MATCH
        - User: "charges by date of service" → KPI: "Charges by DOS (Date of Service)" → PERFECT_MATCH

        NEEDS_MINOR_EDIT:
        - User: "show me current payments by DOS" → KPI: "Payments By DOS (Date of Service)" → NEEDS_MINOR_EDIT (needs date filter)
        - User: "net payments by department" → KPI: "Payments By DOS" → NEEDS_MINOR_EDIT (needs department grouping)
        - User: "revenue last month" → KPI: "Revenue by Department" → NEEDS_MINOR_EDIT (needs date filter)

        NOT_RELEVANT:
        - User: "patient demographics" → KPI: "Payments By DOS" → NOT_RELEVANT
        - User: "provider schedule" → KPI: "Revenue by Department" → NOT_RELEVANT
        - User: "appointment data" → KPI: "Payment Metrics" → NOT_RELEVANT

        ANALYSIS:
        - User wants: {task}
        - KPI provides: {kpi_metric}
        - Similarity score: {kpi_score:.3f}
        
        Consider:
        1. How well does the KPI concept match the user's intent?
        2. Are the metrics, grouping, and filtering appropriate?
        3. Would minor adjustments make it perfect?
        4. Is it worth editing or better to start fresh?

        DECISION: [PERFECT_MATCH/NEEDS_MINOR_EDIT/NOT_RELEVANT]
        REASONING: [Brief explanation of why you chose this decision]
        CONFIDENCE: [HIGH/MEDIUM/LOW]
        """
        
        try:
            response = self.llm.invoke(prompt)
            response_text = response.content.strip()
            
            # Parse the response
            decision_type, reasoning, confidence = self._parse_decision_response(response_text)
            
            llm_check_result = {
                "decision_type": decision_type,
                "reasoning": reasoning,
                "confidence": confidence,
                "kpi_metric": kpi_metric,
                "kpi_score": kpi_score,
                "kpi_sql": kpi_sql,
            }
            
            print(f"🧠 [LLM_CHECKER] Intelligent Decision:")
            print(f"  Task: {task}")
            print(f"  KPI: {kpi_metric}")
            print(f"  Similarity Score: {kpi_score:.3f}")
            print(f"  Decision: {decision_type}")
            print(f"  Confidence: {confidence}")
            print(f"  Reasoning: {reasoning}")
            
            if decision_type == "perfect_match":
                print(f"🎯 [PERFECT_MATCH] Using KPI SQL directly!")
            elif decision_type == "needs_minor_edit":
                print(f"🔧 [NEEDS_EDIT] Will edit KPI with minor adjustments")
            elif decision_type == "not_relevant":
                print(f"🔄 [NOT_RELEVANT] Proceeding to metadata retrieval")
            
            return {"llm_check_result": llm_check_result}
            
        except Exception as e:
            # Fallback to conservative decision
            fallback_result = {
                "decision_type": "not_relevant",
                "reasoning": f"Error in decision making: {str(e)}. Defaulting to metadata retrieval.",
                "confidence": "LOW",
                "kpi_metric": kpi_metric,
                "kpi_score": kpi_score,
                "kpi_sql": kpi_sql,
            }
            
            print(f"❌ [LLM_CHECKER] Error: {str(e)} - Using fallback decision")
            return {"llm_check_result": fallback_result}
    
    def _parse_decision_response(self, response_text: str) -> tuple[str, str, str]:
        """Parse the LLM response to extract decision type, reasoning, and confidence"""
        lines = response_text.split('\n')
        decision_type = "not_relevant"  # Default fallback
        reasoning = "Unable to parse response"
        confidence = "LOW"
        
        for line in lines:
            line = line.strip()
            if line.startswith("DECISION:"):
                decision = line.replace("DECISION:", "").strip().upper()
                if decision in ["PERFECT_MATCH", "NEEDS_MINOR_EDIT", "NOT_RELEVANT"]:
                    decision_type = decision.lower()
            elif line.startswith("REASONING:"):
                reasoning = line.replace("REASONING:", "").strip()
            elif line.startswith("CONFIDENCE:"):
                confidence = line.replace("CONFIDENCE:", "").strip().upper()
        
        return decision_type, reasoning, confidence