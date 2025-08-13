from typing import Dict, Any, List, Tuple
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
import json
import re

class RCMOrchestrator:
    """
    Orchestrator node for RCM Healthcare Chatbot
    Handles input processing, task decomposition, and routing to appropriate tools
    """
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0.3)  # Faster model for routing decisions
        self.task_categories = {
            "claims": ["claim", "claims", "billing", "payment", "denial", "appeal"],
            "eligibility": ["eligibility", "coverage", "benefits", "insurance", "verification"],
            "patient": ["patient", "demographics", "information", "record"],
            "scheduling": ["appointment", "schedule", "booking", "visit"],
            "general": ["help", "assist", "question", "information"]
        }
        # Sliding conversation history configuration
        self.max_history_messages: int = 12   # unused (history no longer trimmed)
        self.max_history_chars: int = 6000    # unused (history no longer trimmed)

    def _build_sliding_history(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """Return full conversation history without trimming."""
        return messages or []

    def _format_history_as_text(self, messages: List[BaseMessage]) -> str:
        """Format a brief human-readable history section from a small window."""
        if not messages:
            return ""
        lines: List[str] = []
        for msg in messages:
            role = "User" if isinstance(msg, HumanMessage) else ("Assistant" if isinstance(msg, AIMessage) else "System")
            content = str(getattr(msg, "content", "")).strip()
            lines.append(f"- {role}: {content}")
        return "\n".join(lines)

    def _get_sliding_history(self, state: Dict[str, Any]) -> Tuple[List[BaseMessage], str]:
        """Compute sliding history and a compact text representation; store window in state for downstream nodes."""
        all_messages: List[BaseMessage] = state.get("messages", [])
        window = self._build_sliding_history(all_messages)
        state["messages_window"] = window
        # Do not trim or replace messages; keep full history for downstream nodes
        return window, self._format_history_as_text(window)
    
    def __call__(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main orchestrator function that processes input and determines next steps
        
        Args:
            state: Current state containing messages and other context
            
        Returns:
            Updated state with orchestration results
        """
        messages = state.get("messages", [])
        if not messages:
            return state
        
        # Get the latest user message
        latest_message = messages[-1]
        if not isinstance(latest_message, HumanMessage):
            return state
        
        # Compute compact sliding history
        window, history_text = self._get_sliding_history(state)
        user_input = latest_message.content
        
        # Use LLM to decide whether to directly reply or proceed with task breakdown
        llm_decision = self._llm_analyze_input(user_input, history_text)
        print(f"[ORCHESTRATOR] LLM Decision: {llm_decision}")
        
        if llm_decision["action"] == "direct_reply":
            # Generate direct response
            direct_response = self._generate_direct_response(user_input, history_text)
            ai_message = AIMessage(content=direct_response)
            state["messages"].append(ai_message)
            state["final_response"] = direct_response
            print(f"[ORCHESTRATOR] Generated direct response: {direct_response[:100]}...")
        else:
            # Proceed with task breakdown and tool selection
            task_analysis = self._analyze_task(user_input)
            decomposed_tasks = self._decompose_tasks(user_input, task_analysis, history_text)
            selected_tools = self._select_tools(task_analysis, decomposed_tasks)
            
            print(f"[ORCHESTRATOR] Task Analysis: {task_analysis}")
            print(f"[ORCHESTRATOR] Decomposed Tasks: {decomposed_tasks}")
            print(f"[ORCHESTRATOR] Selected Tools: {selected_tools}")
            
            orchestration_plan = {
                "original_input": user_input,
                "task_category": task_analysis["category"],
                "confidence": 1.0,
                "decomposed_tasks": decomposed_tasks,
                "selected_tools": selected_tools,
                "requires_multiple_steps": len(decomposed_tasks) > 1,
                "priority": "normal"
                        }
            
            # Clear old task data to prevent interference
            state.pop("aggregated_data", None)
            state.pop("task_results", None)
            state.pop("snowflake_results", None)
            state.pop("final_response", None)
            state.pop("dual_query_results", None)
            state.pop("dual_query_analysis", None)
            
            # Initialize queue-based task management
            state["orchestration"] = orchestration_plan
            state["main_task_queue"] = decomposed_tasks
            state["completed_tasks"] = []
            state["workflow_status"] = "active"
            
            # Assign tasks to appropriate subgraph queues
            self._assign_tasks_to_queues(state, decomposed_tasks)
            print(f"[ORCHESTRATOR] NL-to-SQL Queue: {state.get('nl_to_sql_queue', [])}")
        
        return state
    
    def _assign_tasks_to_queues(self, state: Dict[str, Any], decomposed_tasks: List[Dict[str, Any]]) -> None:
        """
        Assign decomposed tasks to appropriate subgraph queues
        
        Args:
            state: Current state
            decomposed_tasks: List of tasks to assign
        """
        # Initialize subgraph queues
        state["nl_to_sql_queue"] = []
        
        # Assign tasks based on their type and required tools
        for task in decomposed_tasks:
            task_type = task.get("type", "")
            tools = task.get("tools", [])
            required_tools = task.get("required_tools", [])
            
            # Assign to NL-to-SQL queue if it requires nl_to_sql_generator
            if "nl_to_sql_generator" in tools or "nl_to_sql_generator" in required_tools or task_type == "nl_to_sql":
                state["nl_to_sql_queue"].append(task)
                print(f"[ORCHESTRATOR] Added task to NL-to-SQL queue: {task.get('description', '')}")
            else:
                print(f"[ORCHESTRATOR] Task not added to NL-to-SQL queue. Tools: {tools}, Required tools: {required_tools}, Type: {task_type}")
            
            # Future: Add other subgraph queues as they're implemented
            # elif "claims_processor" in required_tools:
            #     state["claims_queue"].append(task)
            # elif "eligibility_checker" in required_tools:
            #     state["eligibility_queue"].append(task)
    
    def _llm_analyze_input(self, user_input: str, history_text: str) -> Dict[str, Any]:
        """
        Use LLM to analyze user input and decide whether to directly reply or use tools
        
        Args:
            user_input: The user's input text
            
        Returns:
            Dictionary with LLM's decision
        """
        prompt = f"""
        Analyze this user input and decide whether to directly reply or use tools/task breakdown.
        
        Conversation context (last turns):
        {history_text}

        User input: "{user_input}"
        
        Rules for DIRECT_REPLY (only basic informational questions with no analysis needed):
        - Pure help/capability questions: "How can you help me?", "What can you do?", "What are your features?"
        - Basic definitions: "What is RCM?", "Define revenue cycle", "What does billing mean?"
        - Simple process explanations: "How does billing work?", "Explain claim processing"
        
        Rules for USE_TOOLS (when data analysis, current situation assessment, or specific information is needed):
        
        🎯 ANALYTICAL REQUESTS (Always USE_TOOLS):
        - Current situation analysis: "how are things going", "current situation", "how is business", "overall performance"
        - Status/health checks: "how are we doing", "what's our status", "business health", "current state"
        - Trend analysis: "how are we trending", "what's happening lately", "recent performance", "trends"
        - General analysis: "give me an analysis", "analyze our performance", "overview of operations"
        - Comparative questions: "how do we compare", "are we improving", "performance vs targets"
        
        📊 DATA REQUESTS (Always USE_TOOLS):
        - Explicit data requests: "retrieve", "get", "show", "find", "data", "report"
        - Specific metrics: "charges", "payments", "claims", "revenue", "billing", "patients"
        - Time-based queries: "last month", "recent", "current", "latest", "this year"
        - Department/provider specific: "department performance", "provider analysis"
        
        💡 KEY INSIGHT: If the question implies "analyze current Intracare situation" or "how things are going" → USE_TOOLS
        
        🎯 SIMPLE QUERIES (Single task, no breakdown needed):
        - Specific count queries: "how many", "count of", "number of"
        - Specific data retrieval: "show me", "get me", "find"
        - Direct questions with specific parameters: "claims closed in 2025", "payments for procedure 99442"
        - Single metric requests: "total charges", "revenue for department", "claims by status"
        - Specific comparison queries: "which department had the lowest", "which provider had the highest"
        - Direct ranking questions: "lowest adjustment amount", "highest revenue", "most claims"
        - Single-dimension analysis: "department performance", "provider ranking", "service comparison"
        
        Examples:
        - "What is RCM?" → DIRECT_REPLY (basic definition)
        - "How can you help me?" → DIRECT_REPLY (capability question)
        - "Give me a general analysis of how things are going right now" → USE_TOOLS (analytical request)
        - "How is our current performance?" → USE_TOOLS (situation assessment)  
        - "What's our recent billing trend?" → USE_TOOLS (trend analysis)
        - "Show me department performance" → USE_TOOLS (data analysis)
        - "How are we doing financially?" → USE_TOOLS (analytical assessment)
        - "Current state of operations" → USE_TOOLS (situational analysis)
        - "Are we meeting our targets?" → USE_TOOLS (performance analysis)
        - "Which department had the lowest adjustment amount?" → USE_TOOLS (single specific query)
        - "Which provider had the highest revenue?" → USE_TOOLS (single specific query)
        - "What's the lowest adjustment amount by department?" → USE_TOOLS (single specific query)
        
        Respond with only: DIRECT_REPLY or USE_TOOLS
        """
        
        response = self.llm.invoke(prompt)
        decision = response.content.strip().upper()
        
        return {
            "action": "direct_reply" if decision == "DIRECT_REPLY" else "use_tools",
            "reasoning": decision
        }
    
    def _generate_direct_response(self, user_input: str, history_text: str) -> str:
        """
        Generate a direct response for simple queries that don't need tools
        
        Args:
            user_input: The user's input text
            
        Returns:
            Direct response string
        """
        prompt = f"""
        You are an RCM Healthcare Assistant. Provide a helpful, direct response to this user query.
        
        Conversation context (last turns):
        {history_text}

        User query: "{user_input}"
        
        Guidelines:
        - Keep your response concise, professional, and helpful
        - Use proper formatting with line breaks for readability
        - If they're asking about RCM capabilities, explain what you can help with
        - If they're asking for general information, provide it directly
        - Structure your response with clear sections if needed
        - Use bullet points or numbered lists when appropriate
        
        Format your response with proper spacing and structure for a chat interface.
        
        Response:
        """
        
        response = self.llm.invoke(prompt)
        return response.content.strip()
    
    def _analyze_task(self, user_input: str) -> Dict[str, Any]:
        """
        Analyze user input to determine task category
        
        Args:
            user_input: The user's input text
            
        Returns:
            Dictionary containing task analysis results
        """
        input_lower = user_input.lower()
        
        # Determine the primary category based on keyword matches
        for category, keywords in self.task_categories.items():
            for keyword in keywords:
                if keyword in input_lower:
                    return {
                        "category": category,
                        "category_scores": {category: 1}
                    }
        
        # Default to general if no specific category found
        return {
            "category": "general",
            "category_scores": {"general": 1}
        }
    
    def _decompose_tasks(self, user_input: str, task_analysis: Dict[str, Any], history_text: str) -> List[Dict[str, Any]]:
        """
        Decompose complex user requests into structured tasks with node flows
        
        Args:
            user_input: The user's input text
            task_analysis: Results from task analysis
            
        Returns:
            List of decomposed tasks with node flows
        """
        # Use LLM to break down the request into structured tasks
        task_breakdown = self._llm_breakdown_tasks(user_input, task_analysis["category"], history_text)
        
        tasks = []
        for i, task in enumerate(task_breakdown):
            task_obj = {
                "id": f"task_{i+1}",
                "description": task["description"],
                "order": i + 1,
                "dependencies": task.get("dependencies", []),
                "node_flow": task["node_flow"],
                "tools": task["tools"],
                "category": task_analysis["category"]
            }
            tasks.append(task_obj)
        
        return tasks
    
    def _llm_breakdown_tasks(self, user_input: str, category: str, history_text: str) -> List[Dict[str, Any]]:
        """
        Use LLM to break down user input into structured tasks with node flows
        
        Args:
            user_input: The user's input text
            category: Task category
            
        Returns:
            List of task breakdowns with node flows
        """
        prompt = f"""
        Break down this user request into specific data retrieval tasks for RCM healthcare analytics.
        
        Conversation context (last turns):
        {history_text}

        User input: "{user_input}"
        Category: {category}
        
        🎯 SMART TASK BREAKDOWN RULES:
        
        **CRITICAL: For SIMPLE QUERIES (single task, no breakdown needed):**
        - Specific count requests: "how many claims", "count of payments", "number of patients"
        - Direct data retrieval: "show me claims", "get payments", "find patients"
        - Specific parameter queries: "claims closed in 2025", "payments for procedure 99442"
        - Specific comparison queries: "which department had the lowest", "which provider had the highest"
        - Direct ranking questions: "lowest adjustment amount", "highest revenue", "most claims"
        - Specific department/provider queries: "which service department had the lowest"
        → **ALWAYS return single task with original description - DO NOT break down**
        
        **SIMPLE QUERY EXAMPLES:**
        "which service department had the lowest adjustment amount overall in 2025" → Single task
        "how many claims were closed in 2025 for procedure code 99442" → Single task
        "which provider had the highest revenue" → Single task
        
        For GENERAL ANALYSIS requests like "how are things going", "current situation", "overall performance":
        → Break into specific measurable components:
        1. Recent revenue/charges analysis
        2. Department performance comparison  
        3. Payment collection trends
        4. Provider productivity analysis
        
        For SITUATIONAL ASSESSMENT like "how is business", "current state":
        → Focus on key health indicators:
        1. Current month vs previous performance
        2. Top performing departments/providers
        3. Payment processing efficiency
        4. Outstanding claims status
        
        For TREND ANALYSIS like "recent trends", "how are we trending":
        → Create time-based comparisons:
        1. Month-over-month revenue trends
        2. Department performance trends
        3. Collection rate trends
        
        📊 Task Template:
        [
            {{
                "description": "analyze recent charges and revenue by department",
                "node_flow": ["nl_to_sql_node"],
                "tools": ["nl_to_sql_generator"],
                "dependencies": []
            }},
            {{
                "description": "review payment collection trends by status", 
                "node_flow": ["nl_to_sql_node"],
                "tools": ["nl_to_sql_generator"],
                "dependencies": []
            }}
        ]
        
        💡 EXAMPLES:
        "Give me a general analysis" → 
        [
            {{"description": "analyze current charges by department and provider", "node_flow": ["nl_to_sql_node"], "tools": ["nl_to_sql_generator"], "dependencies": []}},
            {{"description": "review recent payment trends and collection status", "node_flow": ["nl_to_sql_node"], "tools": ["nl_to_sql_generator"], "dependencies": []}}
        ]
        
        "How are we doing financially?" →
        [
            {{"description": "analyze total revenue and charges for current period", "node_flow": ["nl_to_sql_node"], "tools": ["nl_to_sql_generator"], "dependencies": []}},
            {{"description": "compare department financial performance", "node_flow": ["nl_to_sql_node"], "tools": ["nl_to_sql_generator"], "dependencies": []}}
        ]
        
        Rules:
        - Always use nl_to_sql_node for data retrieval
        - Create 1-3 specific, actionable tasks
        - Focus on measurable RCM metrics (charges, payments, claims, departments, providers)
        - Make descriptions specific enough to generate meaningful SQL queries
        
        Respond with only the JSON array:
        """
        
        response = self.llm.invoke(prompt)
        
        try:
            # Parse the JSON response
            import json
            task_breakdown = json.loads(response.content.strip())
            
            # Validation: Check if this should be a simple query
            simple_query_indicators = [
                "which service department had the lowest",
                "which provider had the highest", 
                "how many claims",
                "count of",
                "number of",
                "lowest adjustment amount",
                "highest revenue",
                "most claims"
            ]
            
            is_simple_query = any(indicator in user_input.lower() for indicator in simple_query_indicators)
            
            if is_simple_query and len(task_breakdown) > 1:
                print(f"[ORCHESTRATOR] WARNING: Simple query '{user_input}' was broken into {len(task_breakdown)} tasks. Forcing single task.")
                return [{
                    "description": user_input,
                    "node_flow": ["nl_to_sql_node"],
                    "tools": ["nl_to_sql_generator"],
                    "dependencies": []
                }]
            
            return task_breakdown
        except json.JSONDecodeError:
            # Fallback to simple task if JSON parsing fails
            return [{
                "description": user_input,
                "node_flow": ["nl_to_sql_node"],
                "tools": ["nl_to_sql_generator"],
                "dependencies": []
            }]
    
    def _select_tools(self, task_analysis: Dict[str, Any], decomposed_tasks: List[Dict[str, Any]]) -> List[str]:
        """
        Select appropriate tools based on task breakdown
        
        Args:
            task_analysis: Results from task analysis
            decomposed_tasks: List of decomposed tasks
            
        Returns:
            List of selected tool names
        """
        selected_tools = []
        
        # Collect tools from all tasks
        for task in decomposed_tasks:
            if "tools" in task:
                selected_tools.extend(task["tools"])
        
        # Remove duplicates and add conversation manager
        selected_tools = list(set(selected_tools))
        selected_tools.append("conversation_manager")
        
        return selected_tools
    
    def get_orchestration_summary(self, state: Dict[str, Any]) -> str:
        """
        Generate a summary of the orchestration plan
        
        Args:
            state: Current state with orchestration results
            
        Returns:
            Summary string
        """
        if "orchestration" not in state:
            return "No orchestration plan available."
        
        plan = state["orchestration"]
        
        summary = f"""
        **Orchestration Summary:**
        - **Input:** {plan['original_input']}
        - **Category:** {plan['task_category']} (confidence: {plan['confidence']:.2f})
        - **Priority:** {plan['priority']}
        - **Tasks:** {len(plan['decomposed_tasks'])} task(s)
        - **Tools:** {', '.join(plan['selected_tools'])}
        """
        
        return summary.strip()

# Factory function to create orchestrator instance
def create_orchestrator() -> RCMOrchestrator:
    """
    Factory function to create an RCM Orchestrator instance
    
    Returns:
        RCMOrchestrator instance
    """
    return RCMOrchestrator() 