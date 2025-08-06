import os
import pandas as pd
from pinecone import Pinecone, ServerlessSpec
from openai import OpenAI
from dotenv import load_dotenv
import json
from typing import List, Dict, Any

# Load environment variables
load_dotenv()

class KPIRAGPusher:
    """Standalone script to push KPI data to Pinecone vector database"""
    
    def __init__(self):
        # Initialize OpenAI client
        self.openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        # Initialize Pinecone with new API
        self.pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
        
        # Get index name from environment or use default
        self.index_name = os.getenv("PINECONE_INDEX_NAME", "kpis-activityfact")
        self.index = self._get_or_create_index()
        
    def _get_or_create_index(self):
        """Get existing index or create new one"""
        if self.index_name not in self.pc.list_indexes().names():
            self.pc.create_index(
                name=self.index_name,
                dimension=1536,  # OpenAI text-embedding-3-small dimension
                metric="cosine",
                spec=ServerlessSpec(
                    cloud="aws",
                    region="us-east-1"
                )
            )
            print(f"Created new index: {self.index_name}")
        
        return self.pc.Index(self.index_name)
    
    def _create_embedding(self, text: str) -> List[float]:
        """Create embedding for text using OpenAI"""
        response = self.openai_client.embeddings.create(
            input=text,
            model="text-embedding-3-small"
        )
        return response.data[0].embedding
    
    def _create_kpi_text(self, row: pd.Series) -> str:
        """Create a comprehensive text representation of the KPI row"""
        # Parse table and columns information
        table_columns = row['Table : Columns']
        parsed_tables = self._parse_table_columns(table_columns)
        
        text_parts = [
            f"Report: {row['Report']}",
            f"Metric: {row['Metric']}",
            f"Tables and Columns: {parsed_tables}",
            f"SQL Query: {row['SQL Query']}",
            f"Description: {row['Description']}"
        ]
        return "\n\n".join(text_parts)
    
    def _parse_table_columns(self, table_columns_str: str) -> str:
        """Parse table and columns string into a structured format"""
        if not table_columns_str or pd.isna(table_columns_str):
            return "No table information available"
        
        # Split by semicolon to get multiple tables
        tables = table_columns_str.split(';')
        parsed_tables = []
        
        for table in tables:
            table = table.strip()
            if ':' in table:
                # Split by colon to separate table name and columns
                parts = table.split(':', 1)
                if len(parts) == 2:
                    table_name = parts[0].strip()
                    columns = parts[1].strip()
                    
                    # Clean up column names (remove extra spaces, split by comma)
                    column_list = [col.strip() for col in columns.split(',')]
                    formatted_columns = ', '.join(column_list)
                    
                    parsed_tables.append(f"Table '{table_name}' with columns: {formatted_columns}")
                else:
                    parsed_tables.append(table)
            else:
                parsed_tables.append(table)
        
        return "; ".join(parsed_tables)
    
    def _create_metadata(self, row: pd.Series) -> Dict[str, Any]:
        """Create metadata for the KPI"""
        return {
            "report": row['Report'],
            "metric": row['Metric'],
            "table_columns": row['Table : Columns'],
            "sql_query": row['SQL Query'],
            "description": row['Description']
        }
    
    def process_csv_and_push(self, csv_path: str):
        """Read CSV file and push each row to Pinecone"""
        print(f"Reading CSV file: {csv_path}")
        
        # Read CSV file
        df = pd.read_csv(csv_path)
        print(f"Found {len(df)} KPI records")
        
        # Process each row
        vectors_to_upsert = []
        
        for index, row in df.iterrows():
            try:
                # Create text representation
                kpi_text = self._create_kpi_text(row)
                
                # Create embedding
                embedding = self._create_embedding(kpi_text)
                
                # Create metadata
                metadata = self._create_metadata(row)
                
                # Create vector record
                vector_record = {
                    "id": f"kpi_{index}",
                    "values": embedding,
                    "metadata": metadata
                }
                
                vectors_to_upsert.append(vector_record)
                print(f"Processed KPI {index + 1}/{len(df)}: {row['Metric']}")
                
            except Exception as e:
                print(f"Error processing row {index}: {e}")
                continue
        
        # Upsert vectors to Pinecone
        if vectors_to_upsert:
            print(f"Upserting {len(vectors_to_upsert)} vectors to Pinecone...")
            self.index.upsert(vectors=vectors_to_upsert)
            print("Successfully pushed all KPI vectors to Pinecone!")
        else:
            print("No vectors to upsert")
    
    def get_index_stats(self):
        """Get statistics about the Pinecone index"""
        stats = self.index.describe_index_stats()
        print(f"Index Statistics:")
        print(f"Total vectors: {stats.total_vector_count}")
        print(f"Dimension: {stats.dimension}")
        print(f"Index type: {stats.index_type}")
        return stats

def main():
    """Main function to run the KPI RAG pusher"""
    try:
        # Initialize pusher
        pusher = KPIRAGPusher()
        
        # Process CSV file - use correct relative path from RAG directory
        csv_path = "../Data/KPIs_ACTIVITYFACT.csv"
        pusher.process_csv_and_push(csv_path)
        
        # Get index statistics
        pusher.get_index_stats()
        
        print("KPI RAG push completed successfully!")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
