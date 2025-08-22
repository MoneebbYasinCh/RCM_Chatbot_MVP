# RCM Chatbot MVP

A Revenue Cycle Management (RCM) chatbot that uses natural language processing to generate SQL queries and provide insights from healthcare data.

## 🚀 Key Features

- **Natural Language to SQL**: Convert user questions into SQL queries
- **Parallel Metadata Retrieval**: Fast, parallel processing of metadata searches
- **KPI Analysis**: Automated KPI retrieval and analysis
- **Vector Search**: Pinecone-powered semantic search for metadata and KPIs
- **Workflow Orchestration**: Intelligent task routing and execution

## 🔧 Architecture

### Core Components

- **Metadata Retrieval Node**: Parallel metadata search using Pinecone
- **KPI Retrieval Node**: KPI data retrieval and analysis
- **SQL Generator Node**: LLM-driven SQL query generation
- **Orchestrator**: Workflow management and task routing
- **Redshift Node**: Data warehouse integration

### Parallel Processing

The metadata retrieval system now runs **5 iterations in parallel** instead of sequentially, providing significant performance improvements:

- **LLM Workers**: Parallel generation of search descriptions
- **Search Workers**: Concurrent Pinecone vector searches
- **Dynamic Scaling**: Automatic worker count optimization based on system resources
- **Timeout Handling**: Robust error handling with retry logic
- **Performance Monitoring**: Real-time metrics and success rates

## 🛠️ Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd RCM_Chatbot_MVP
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env with your API keys
   ```

4. **Required Environment Variables**:
   ```
   OPENAI_API_KEY=your_openai_api_key
   PINECONE_API_KEY=your_pinecone_api_key
   PINECONE_INDEX_NAME=your_kpi_index_name
   PINECONE_INDEX_NAME_2=your_metadata_index_name
   ```

## 🚀 Usage

### Running the Application

```bash
python app.py
```

### Testing Parallel Metadata Retrieval

```bash
python test_parallel_metadata.py
```

### Pushing Data to Pinecone

```bash
# Push KPI data
python RAG/kpi_rag_push.py

# Push metadata
python RAG/metadata_rag_push.py
```

## 📊 Performance Improvements

### Before (Sequential)
- 5 iterations run one after another
- Total time: Sum of all iteration times
- Blocking operations slow down the entire process

### After (Parallel)
- All 5 iterations run simultaneously
- Total time: Max of iteration times (not sum)
- Non-blocking operations with concurrent execution
- **Expected 3-5x performance improvement**

## 🔍 Technical Details

### Pinecone Integration
- Uses latest Pinecone Python client
- Serverless index configuration
- Cosine similarity for vector search
- Metadata-rich results with scores

### Parallel Execution
- `ThreadPoolExecutor` for concurrent operations
- Dynamic worker count based on CPU cores
- Timeout handling (30s for LLM, 45s for searches)
- Retry logic with exponential backoff

### Error Handling
- Graceful degradation on failures
- Fallback to basic metadata retrieval
- Comprehensive logging and monitoring
- Performance metrics and success rates

## 📁 Project Structure

```
RCM_Chatbot_MVP/
├── app.py                          # Main application entry point
├── Nodes/                          # Core processing nodes
│   ├── nl_to_sql/                 # Natural language to SQL pipeline
│   │   ├── metadata_retrieval_node.py  # Parallel metadata retrieval
│   │   ├── kpi_retrieval_node.py       # KPI retrieval
│   │   └── ...
│   └── orchestrator.py            # Workflow orchestration
├── RAG/                           # Vector database operations
├── Data/                          # CSV data files
├── WorkFlow/                      # Workflow definitions
└── Documentation/                 # Project documentation
```

## 🧪 Testing

Run the test suite to verify parallel functionality:

```bash
python test_parallel_metadata.py
```

The test will demonstrate:
- Parallel execution of 5 iterations
- Performance metrics and timing
- Success rates and error handling
- Column retrieval results

## 🔄 Workflow

1. **User Input**: Natural language question
2. **Parallel Metadata Retrieval**: 5 iterations run simultaneously
3. **KPI Retrieval**: Relevant KPIs identified
4. **SQL Generation**: LLM creates SQL query
5. **Execution**: Query runs against Redshift
6. **Insights**: Automated analysis and reporting

## 📈 Monitoring

The system provides real-time performance metrics:

- Execution time per operation
- Success rates for searches
- Columns retrieved per second
- Worker utilization statistics
- Error rates and retry attempts

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Support

For issues and questions:
1. Check the documentation
2. Review existing issues
3. Create a new issue with detailed information

## 🔮 Future Enhancements

- **Async/Await**: Full async implementation
- **Distributed Processing**: Multi-node parallel execution
- **Caching**: Redis-based result caching
- **Monitoring**: Prometheus metrics integration
- **API**: RESTful API endpoints
