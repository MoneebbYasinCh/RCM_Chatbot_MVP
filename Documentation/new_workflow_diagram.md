# New Intelligent KPI Decision Workflow

## Overview
The LLM checker node now makes intelligent decisions instead of using a fixed threshold, providing three possible paths based on how well the retrieved KPI matches the user's request.

## Workflow Diagram

```
START
  ↓
connector
  ↓
(kpi_retrieval || metadata_retrieval) [PARALLEL]
  ↓                    ↓
llm_checker ←──────────┘
  ↓
[INTELLIGENT DECISION]
  ↓
┌─────────────────┬─────────────────┬─────────────────┐
│   PERFECT_MATCH │ NEEDS_MINOR_EDIT│   NOT_RELEVANT  │
│                 │                 │                 │
│      END        │  metadata_join  │  metadata_join  │
│ (Use KPI SQL)   │       ↓         │       ↓         │
│                 │   kpi_editor    │  sql_generator  │
│                 │       ↓         │       ↓         │
│                 │      END        │  sql_checker    │
│                 │ (Use Edited SQL)│       ↓         │
│                 │                 │      END        │
└─────────────────┴─────────────────┴─────────────────┘
```

## Decision Types

### 1. PERFECT_MATCH
- **When**: KPI exactly matches what user is asking for
- **Action**: Use KPI SQL directly without any modifications
- **Path**: llm_checker → END
- **Example**: User asks "show me payments by DOS" → KPI "Payments By DOS (Date of Service)" → PERFECT_MATCH

### 2. NEEDS_MINOR_EDIT
- **When**: KPI is very close but needs small adjustments
- **Action**: Edit the KPI SQL using processed metadata to make minor improvements
- **Path**: llm_checker → metadata_join → kpi_editor → END
- **Validation**: KPI editor validates that only columns from available metadata are used
- **Value Matching**: KPI editor intelligently matches user values (like "Bedford") to actual data using exact and partial matching
- **Example**: User asks "Bedford locations charges" → KPI "Charges by DOS" → NEEDS_MINOR_EDIT (add location filter with smart matching)

### 3. NOT_RELEVANT
- **When**: KPI doesn't match the user's request at all
- **Action**: Proceed with full metadata retrieval and SQL generation
- **Path**: llm_checker → metadata_join → sql_generator → sql_checker → END
- **Example**: User asks "patient demographics" → KPI "Payments By DOS" → NOT_RELEVANT

## Key Improvements

1. **No Fixed Threshold**: The LLM makes contextual decisions based on the specific user request and KPI content
2. **Intelligent Editing**: New KPI editor node can make targeted modifications using processed metadata
3. **Proper Metadata Flow**: KPI editor waits for metadata join to complete before using processed metadata
4. **Column Validation**: KPI editor validates that only columns from available metadata are used
5. **Smart Value Matching**: KPI editor intelligently matches user values to actual data using exact and partial matching
6. **Better User Experience**: More accurate matching between user requests and available KPIs
7. **Flexible Routing**: Three distinct paths based on the quality of the KPI match

## SQL Execution Flow

After the subgraph completes, the main graph routes to either Redshift or Snowflake execution nodes. These nodes check for SQL in the following order:

1. **`nl_to_sql_state.sql_query`** - From normal SQL generation path
2. **`nl_to_sql_state.kpi_editor_result.edited_sql`** - From KPI editor (needs_minor_edit path)
3. **`nl_to_sql_state.llm_check_result.kpi_sql`** - From perfect match (perfect_match path)

The execution nodes also track the source of the SQL for debugging and analytics:
- `"kpi_editor"` - SQL was edited by the KPI editor
- `"kpi_perfect_match"` - SQL came from a perfect KPI match
- `"nl_to_sql_subgraph"` - SQL was generated from scratch

## Benefits

- **Accuracy**: LLM can understand context and nuance better than fixed thresholds
- **Efficiency**: Perfect matches use KPI directly, minor edits avoid full SQL generation
- **Flexibility**: Can handle edge cases and complex user requests more intelligently
- **Maintainability**: No need to tune threshold values, LLM adapts to each situation
- **Complete Integration**: Edited SQL properly flows through to execution nodes
