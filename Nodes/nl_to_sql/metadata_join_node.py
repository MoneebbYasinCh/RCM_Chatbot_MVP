from typing import Dict, Any
from .state import NLToSQLState
from .metadata_retrieval_node import MetadataRetrievalNode

class MetadataJoinNode:
    """Join node that writes metadata results to state after KPI path completes"""
    
    def __init__(self, metadata_node: MetadataRetrievalNode):
        self.metadata_node = metadata_node
    
    def __call__(self, state: NLToSQLState) -> Dict[str, Any]:
        """Write locally stored metadata results to state"""
        # Get the locally stored metadata results
        metadata_results = self.metadata_node.get_local_results()
        
        print(f"[METADATA_JOIN] Writing metadata results to state: {len(metadata_results.get('metadata_rag_results', []))} columns")
        
        return metadata_results

def create_metadata_join_node(metadata_node: MetadataRetrievalNode) -> MetadataJoinNode:
    """Factory function to create a metadata join node"""
    return MetadataJoinNode(metadata_node)
