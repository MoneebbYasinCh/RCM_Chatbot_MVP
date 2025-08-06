# RCM Healthcare Chatbot - Architecture Diagrams

## 1. Main System Overview

```mermaid
graph TD
    A[User Query] --> B[Orchestrator]
    B --> C{Direct Reply?}
    C -->|Yes| D[Generate Response]
    C -->|No| E[Task Breakdown]
    E --> F[NL-to-SQL Subgraph]
    F --> G[Snowflake Query]
    G --> H[Generate Insights]
    D --> I[Final Response]
    H --> I
    
    style A fill:#e1d5e7
    style B fill:#d5e8d4
    style C fill:#fff2cc
    style F fill:#dae8fc
    style I fill:#f8cecc
```

## 2. NL-to-SQL Subgraph Flow

```mermaid
graph TD
    A[Connector Node] --> B[KPI Retrieval]
    B --> C[LLM Checker]
    C --> D{Can KPIs Answer?}
    D -->|Yes| E[KPI Response]
    D -->|No| F[Metadata Retrieval]
    F --> G[SQL Generator]
    G --> H[SQL Checker]
    E --> I[Exit Subgraph]
    H --> I
    
    style A fill:#e1d5e7
    style B fill:#d5e8d4
    style C fill:#fff2cc
    style D fill:#fff2cc
    style F fill:#d5e8d4
    style G fill:#dae8fc
    style H fill:#dae8fc
```

## 3. State and Queue Management

```mermaid
graph TD
    A[RCM State] --> B[Main Task Queue]
    A --> C[NL-to-SQL Queue]
    A --> D[Messages History]
    A --> E[Workflow Status]
    
    B --> F[Task Decomposition]
    C --> G[Subgraph Processing]
    F --> C
    G --> H[Completed Tasks]
    H --> E
    
    style A fill:#e1d5e7
    style B fill:#fff2cc
    style C fill:#dae8fc
    style D fill:#d5e8d4
    style E fill:#f8cecc
```

## 4. Data Flow

```mermaid
graph LR
    A[CSV Files] --> B[Embedding Pipeline]
    B --> C[Pinecone Vector DB]
    D[User Query] --> E[Vector Search]
    E --> C
    C --> F[LLM Processing]
    F --> G[SQL Generation]
    G --> H[Snowflake Execution]
    H --> I[Final Response]
    
    style A fill:#e1d5e7
    style B fill:#d5e8d4
    style C fill:#dae8fc
    style F fill:#fff2cc
    style I fill:#f8cecc
```

## 5. Orchestrator Decision Logic

```mermaid
graph TD
    A[User Input] --> B[LLM Analysis]
    B --> C{Can Handle Directly?}
    C -->|Yes| D[Direct Response]
    C -->|No| E[Task Breakdown]
    E --> F[Queue Assignment]
    F --> G[Subgraph Router]
    G --> H[Execute Subgraph]
    D --> I[Final Output]
    H --> I
    
    style A fill:#e1d5e7
    style B fill:#d5e8d4
    style C fill:#fff2cc
    style D fill:#d5e8d4
    style E fill:#dae8fc
    style I fill:#f8cecc
```

## 6. MVP Current vs Future

```mermaid
graph TD
    subgraph "Current MVP"
        A[Streamlit UI]
        B[Orchestrator]
        C[NL-to-SQL Subgraph]
        D[RAG System]
        E[Snowflake Integration]
    end
    
    subgraph "Future Extensions"
        F[Hybrid Search]
        G[ML Models]
        H[Advanced LLM Functions]
    end
    
    A --> B
    B --> C
    C --> D
    C --> E
    B -.-> F
    B -.-> G
    B -.-> H
    
    style A fill:#d5e8d4
    style B fill:#d5e8d4
    style C fill:#d5e8d4
    style D fill:#d5e8d4
    style E fill:#d5e8d4
    style F fill:#f8cecc
    style G fill:#f8cecc
    style H fill:#f8cecc
```

## Usage Instructions

1. Copy any diagram code to [Mermaid Live Editor](https://mermaid.live/)
2. Export as PNG/SVG for presentations
3. Modify colors and labels as needed
4. Test in Mermaid editor before using

These diagrams are simplified and should work without syntax errors!