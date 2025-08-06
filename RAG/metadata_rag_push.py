import os
import pandas as pd
from pinecone import Pinecone, ServerlessSpec
from openai import OpenAI
from dotenv import load_dotenv
import json
from typing import List, Dict, Any

# Load environment variables
load_dotenv()

class MetadataRAGPusher:
    """Standalone script to push metadata to Pinecone vector database"""
    
    def __init__(self):
        # Initialize OpenAI client
        self.openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        
        # Initialize Pinecone with new API
        self.pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
        
        # Get index name from environment or use default
        self.index_name = os.getenv("PINECONE_INDEX_NAME_2", "metadata-activityfact")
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
    
    def _create_metadata_text(self, row: pd.Series) -> str:
        """Create a comprehensive text representation of the metadata row"""
        def clean_text_value(value):
            """Clean NaN values for text representation"""
            if pd.isna(value):
                return "Not specified"
            else:
                return str(value)
        
        text_parts = [
            f"Table ID: {clean_text_value(row['TABLEID'])}",
            f"Schema: {clean_text_value(row['SCHEMANAME'])}",
            f"Table Description: {clean_text_value(row['TABLE DESCRIPTION'])}",
            f"Table Name: {clean_text_value(row['TABLE NAME'])}",
            f"Column Name: {clean_text_value(row['COLUMNNAME'])}",
            f"Data Type: {clean_text_value(row['DATATYPE'])}",
            f"Primary Key: {clean_text_value(row['PRIMARYKEY'])}",
            f"Foreign Key: {clean_text_value(row['FOREIGNKEY'])}",
            f"Description: {clean_text_value(row['DESCRIPTION'])}",
            f"Distinct Count: {clean_text_value(row['distinct_count'])}",
            f"Top 3 Values: {clean_text_value(row['top_3_values'])}",
            f"Unique Values: {clean_text_value(row['unique_values'])}",
            f"Min Value: {clean_text_value(row['min_value'])}",
            f"Max Value: {clean_text_value(row['max_value'])}",
            f"Has Negative Values: {clean_text_value(row['has_negative_values'])}"
        ]
        return "\n\n".join(text_parts)
    
    def _create_metadata_dict(self, row: pd.Series) -> Dict[str, Any]:
        """Create metadata dictionary for the vector"""
        def clean_value(value):
            """Clean NaN values and convert to appropriate type"""
            if pd.isna(value):
                return ""  # Return empty string instead of None
            elif isinstance(value, (int, float)) and pd.isna(value):
                return ""  # Return empty string instead of None
            else:
                return str(value) if value is not None else ""
        
        return {
            "table_id": clean_value(row['TABLEID']),
            "schema_name": clean_value(row['SCHEMANAME']),
            "table_description": clean_value(row['TABLE DESCRIPTION']),
            "table_name": clean_value(row['TABLE NAME']),
            "column_name": clean_value(row['COLUMNNAME']),
            "data_type": clean_value(row['DATATYPE']),
            "primary_key": clean_value(row['PRIMARYKEY']),
            "foreign_key": clean_value(row['FOREIGNKEY']),
            "description": clean_value(row['DESCRIPTION']),
            "distinct_count": clean_value(row['distinct_count']),
            "top_3_values": clean_value(row['top_3_values']),
            "unique_values": clean_value(row['unique_values']),
            "min_value": clean_value(row['min_value']),
            "max_value": clean_value(row['max_value']),
            "has_negative_values": clean_value(row['has_negative_values'])
        }
    
    def process_csv_and_push(self, csv_path: str):
        """Read CSV file and push each row to Pinecone"""
        print(f"Reading CSV file: {csv_path}")
        
        # Read CSV file
        df = pd.read_csv(csv_path)
        print(f"Found {len(df)} metadata records")
        
        # Process each row
        vectors_to_upsert = []
        
        for index, row in df.iterrows():
            try:
                # Create text representation
                metadata_text = self._create_metadata_text(row)
                
                # Create embedding
                embedding = self._create_embedding(metadata_text)
                
                # Create metadata
                metadata = self._create_metadata_dict(row)
                
                # Create vector record
                vector_record = {
                    "id": f"metadata_{index}",
                    "values": embedding,
                    "metadata": metadata
                }
                
                vectors_to_upsert.append(vector_record)
                print(f"Processed metadata {index + 1}/{len(df)}: {row['COLUMNNAME']} from {row['TABLE NAME']}")
                
            except Exception as e:
                print(f"Error processing row {index}: {e}")
                continue
        
        # Upsert vectors to Pinecone
        if vectors_to_upsert:
            print(f"Upserting {len(vectors_to_upsert)} vectors to Pinecone...")
            self.index.upsert(vectors=vectors_to_upsert)
            print("Successfully pushed all metadata vectors to Pinecone!")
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
    """Main function to run the metadata RAG pusher"""
    try:
        # Initialize pusher
        pusher = MetadataRAGPusher()
        
        # Process CSV file - use correct relative path from RAG directory
        csv_path = "../Data/MetaData_ACTIVITYFACT.csv"
        pusher.process_csv_and_push(csv_path)
        
        # Get index statistics
        pusher.get_index_stats()
        
        print("Metadata RAG push completed successfully!")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
