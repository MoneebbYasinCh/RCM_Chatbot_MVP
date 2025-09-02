# Complete RCM Workflow Mermaid Diagram

```mermaid
graph TD
    %% Main Workflow Nodes
    START([START]) --> ORCH[Orchestrator<br/>Task Routing & Queue Management]
    
    %% Orchestrator Decision
    ORCH --> DECISION{Has NL-to-SQL Tasks?}
    DECISION -->|Yes| NL_SUB[NL-to-SQL Subgraph<br/>Parallel Metadata + KPI Retrieval]
    DECISION -->|No| END([END - Workflow Complete])
    
    %% NL-to-SQL Subgraph Start
    NL_SUB --> CONNECTOR[Connector Node<br/>Initialize State]
    
    %% Parallel Execution Paths (Both start from connector)
    CONNECTOR --> KPI_RETRIEVAL[KPI Retrieval Node<br/>Vector Search for KPIs]
    CONNECTOR --> METADATA_RETRIEVAL[Metadata Retrieval Node<br/>Parallel 5 Iterations]
    
    %% KPI Path (Sequential)
    KPI_RETRIEVAL --> LLM_CHECKER[LLM Checker Node<br/>Evaluate KPI Relevance]
    
    %% LLM Checker Decision
    LLM_CHECKER --> KPI_DECISION{KPI Can Answer?<br/>Score > 0.4?}
    KPI_DECISION -->|Yes - Use KPI SQL| KPI_EXIT[Exit Subgraph<br/>Use KPI SQL Directly]
    KPI_DECISION -->|No - Generate Custom SQL| METADATA_JOIN[Metadata Join Node<br/>Aggregate Results]
    
    %% Metadata Path (Always goes to join)
    METADATA_RETRIEVAL --> METADATA_JOIN
    
    %% SQL Generation Path (Only if KPI path doesn't exit)
    METADATA_JOIN --> SQL_GENERATOR[SQL Generator Node<br/>FROMDATE-based Templates]
    SQL_GENERATOR --> SQL_CHECKER[SQL Checker Node<br/>Validate & Optimize]
    
    %% Subgraph Exit
    KPI_EXIT --> REDSHIFT[Redshift Node<br/>Execute Query]
    SQL_CHECKER --> REDSHIFT
    
    %% Main Workflow Continuation
    REDSHIFT --> INSIGHT_GEN[Insight Generation Node<br/>Analyze Results & Generate Insights]
    INSIGHT_GEN --> END
    
    %% Styling
    classDef startEnd fill:#e1f5fe,stroke:#01579b,stroke-width:2px
    classDef mainNode fill:#f3e5f5,stroke:#4a148c,stroke-width:2px
    classDef subgraphNode fill:#e8f5e8,stroke:#1b5e20,stroke-width:2px
    classDef decisionNode fill:#fff3e0,stroke:#e65100,stroke-width:2px
    classDef parallelNode fill:#e0f2f1,stroke:#004d40,stroke-width:2px
    classDef dataNode fill:#fce4ec,stroke:#880e4f,stroke-width:2px
    
    %% Apply Styles
    class START,END startEnd
    class ORCH,REDSHIFT,INSIGHT_GEN mainNode
    class CONNECTOR,KPI_RETRIEVAL,LLM_CHECKER,METADATA_JOIN,SQL_GENERATOR,SQL_CHECKER subgraphNode
    class DECISION,KPI_DECISION decisionNode
    class METADATA_RETRIEVAL parallelNode
    class KPI_EXIT dataNode
    
    %% Add Notes
    NOTE1[Note: Metadata Retrieval runs<br/>5 iterations in parallel<br/>using ThreadPoolExecutor]
    NOTE2[Note: FROMDATE-based default<br/>filtering templates ensure<br/>consistent results]
    NOTE3[Note: Metadata Join happens AFTER<br/>LLM Checker decision - not before!<br/>This is the correct flow from code]
    
    METADATA_RETRIEVAL -.-> NOTE1
    SQL_GENERATOR -.-> NOTE2
    LLM_CHECKER -.-> NOTE3
```

## Workflow Description

### **Main Workflow (Top Level)**
1. **START** → **Orchestrator**: Task routing and queue management
2. **Decision Point**: Check if NL-to-SQL tasks exist
3. **If Yes**: Route to NL-to-SQL subgraph
4. **If No**: End workflow (complete)

### **NL-to-SQL Subgraph (Corrected Flow)**
1. **Connector**: Initialize subgraph state
2. **Parallel Execution**: 
   - **KPI Retrieval**: Vector search for relevant KPIs
   - **Metadata Retrieval**: Parallel 5-iteration metadata search
3. **KPI Path**: 
   - **LLM Checker**: Evaluate KPI relevance
   - **Decision**: Use KPI SQL OR continue to custom SQL
4. **Metadata Path**: 
   - **Metadata Join**: Always aggregates metadata results
5. **Custom SQL Path** (only if KPI path doesn't exit):
   - **SQL Generator**: Generate SQL using FROMDATE-based templates
   - **SQL Checker**: Validate and optimize SQL
6. **Exit**: Return to main workflow

### **Main Workflow Continuation**
1. **Redshift Node**: Execute the final SQL query
2. **Insight Generation**: Analyze results and generate business insights
3. **END**: Workflow complete

### **Key Flow Insights**
- **Metadata Join** happens **AFTER** LLM Checker decision, not before
- **Both paths** (KPI and Metadata) can reach Metadata Join
- **KPI path** can exit early if relevant KPI found
- **Metadata path** always goes to Metadata Join for aggregation
- **SQL generation** only happens if KPI path doesn't exit

### **Key Features**
- **Parallel Processing**: Metadata retrieval runs 5 iterations simultaneously
- **Smart Routing**: KPI path exits early if relevant KPI found
- **Consistent Filtering**: FROMDATE-based default templates ensure reproducible results
- **Error Handling**: Robust validation at each step
- **Performance**: Parallel execution provides 3-5x speed improvement

## Usage Instructions

1. Copy the Mermaid code (between the ```mermaid tags)
2. Paste into any Mermaid-compatible viewer (GitHub, Mermaid Live Editor, etc.)
3. The diagram will render showing your complete workflow architecture with the correct flow
