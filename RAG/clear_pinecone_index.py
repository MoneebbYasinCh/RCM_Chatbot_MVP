import os
from pinecone import Pinecone
from dotenv import load_dotenv
from pathlib import Path

def clear_pinecone_index(index_name: str):
    """
    Clear all vectors from a Pinecone index given its name.
    
    Args:
        index_name (str): Name of the Pinecone index to clear
    """
    # Load environment variables
    load_dotenv()
    
    # Initialize Pinecone with latest API
    pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
    
    try:
        # Get the index
        index = pc.Index(index_name)
        
        # Delete all vectors from the index
        # This deletes all vectors but keeps the index structure
        index.delete(delete_all=True)
        
        print(f"✅ Successfully cleared all vectors from index: {index_name}")
        print(f"📊 Index '{index_name}' is now empty but still exists")
        
    except Exception as e:
        print(f"❌ Error clearing index '{index_name}': {e}")
        raise

def main():
    """Main function to clear a specific index"""
    # You can change this to the index name you want to clear
    index_name = input("Enter the Pinecone index name to clear: ").strip()
    
    if not index_name:
        print("❌ No index name provided")
        return
    
    print(f"🗑️  Clearing index: {index_name}")
    clear_pinecone_index(index_name)

if __name__ == "__main__":
    main() 