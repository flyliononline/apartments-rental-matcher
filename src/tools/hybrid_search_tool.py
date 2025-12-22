"""
Hybrid search tool combining BM25 keyword search and vector similarity.
Currently implements BM25 for listings and rental requests.
"""
import jieba
from typing import List, Optional, Tuple, Dict, Any
from langchain.tools import tool, ToolRuntime
from rank_bm25 import BM25Okapi
import datetime

from storage.database.db import get_session
from storage.database.listing_manager import ListingManager, ListingSearch
from storage.database.rental_request_manager import RentalRequestManager, RentalRequestSearch

# Tokenizer for Chinese text
def tokenize_chinese(text: str) -> List[str]:
    """Tokenize Chinese text using jieba."""
    if not text:
        return []
    return list(jieba.cut(text))

class BM25Index:
    """Simple BM25 index for a collection of documents."""
    
    def __init__(self, documents: List[str], doc_metas: List[Dict[str, Any]]):
        """
        Args:
            documents: List of document texts.
            doc_metas: List of metadata dicts for each document.
        """
        self.documents = documents
        self.doc_metas = doc_metas
        self.tokenized_docs = [tokenize_chinese(doc) for doc in documents]
        self.bm25 = BM25Okapi(self.tokenized_docs)
    
    def search(self, query: str, top_k: int = 10) -> List[Tuple[Dict[str, Any], float]]:
        """Search and return (metadata, score) pairs."""
        tokenized_query = tokenize_chinese(query)
        scores = self.bm25.get_scores(tokenized_query)
        # Pair scores with metadata
        scored = list(zip(self.doc_metas, scores))
        # Sort by score descending
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

def build_listing_index(db) -> BM25Index:
    """Build BM25 index for all listings."""
    manager = ListingManager()
    listings = manager.get_all_listings(db)
    
    documents = []
    doc_metas = []
    
    for listing in listings:
        # Create document text from relevant fields
        doc_text = f"{listing.title} {listing.description or ''} {listing.location} {listing.property_type or ''}"
        documents.append(doc_text)
        doc_metas.append({
            "type": "listing",
            "id": listing.id,
            "title": listing.title,
            "location": listing.location,
            "price": listing.price_per_month,
            "property_type": listing.property_type,
            "room_count": listing.room_count,
            "bathroom_count": listing.bathroom_count,
            "area_sqm": listing.area_sqm,
            "amenities": listing.amenities,
            "available_from": listing.available_from,
            "available_to": listing.available_to
        })
    
    return BM25Index(documents, doc_metas)

def build_request_index(db) -> BM25Index:
    """Build BM25 index for all rental requests."""
    manager = RentalRequestManager()
    requests = manager.get_all_rental_requests(db)
    
    documents = []
    doc_metas = []
    
    for req in requests:
        doc_text = f"{req.desired_location} {req.desired_property_type or ''} {req.budget_min} {req.budget_max}"
        documents.append(doc_text)
        doc_metas.append({
            "type": "rental_request",
            "id": req.id,
            "seeker_id": req.seeker_id,
            "budget_min": req.budget_min,
            "budget_max": req.budget_max,
            "desired_location": req.desired_location,
            "desired_property_type": req.desired_property_type,
            "min_room_count": req.min_room_count,
            "min_bathroom_count": req.min_bathroom_count,
            "min_area_sqm": req.min_area_sqm,
            "required_amenities": req.required_amenities,
            "move_in_date": req.move_in_date,
            "move_out_date": req.move_out_date
        })
    
    return BM25Index(documents, doc_metas)

@tool
def hybrid_search(
    query: str,
    search_type: Optional[str] = "both",
    top_k: int = 10,
    runtime: ToolRuntime = None
) -> str:
    """
    Hybrid search combining BM25 keyword matching.
    
    Args:
        query: Search query text.
        search_type: "listings", "requests", or "both" (default).
        top_k: Maximum number of results per type.
    
    Returns:
        Formatted search results.
    """
    db = get_session()
    try:
        results = []
        
        if search_type in ["listings", "both"]:
            listing_index = build_listing_index(db)
            listing_results = listing_index.search(query, top_k=top_k)
            for meta, score in listing_results:
                results.append({
                    "type": "listing",
                    "score": float(score),
                    "data": meta
                })
        
        if search_type in ["requests", "both"]:
            request_index = build_request_index(db)
            request_results = request_index.search(query, top_k=top_k)
            for meta, score in request_results:
                results.append({
                    "type": "rental_request",
                    "score": float(score),
                    "data": meta
                })
        
        # Sort all results by score
        results.sort(key=lambda x: x["score"], reverse=True)
        
        if not results:
            return "No results found for your query."
        
        # Format output
        output = f"Found {len(results)} result(s) for query: '{query}'\n\n"
        for i, res in enumerate(results[:top_k], 1):
            output += f"--- Result {i} (Type: {res['type']}, Score: {res['score']:.4f}) ---\n"
            if res["type"] == "listing":
                data = res["data"]
                output += f"ID: {data['id']}\n"
                output += f"Title: {data['title']}\n"
                output += f"Location: {data['location']}\n"
                output += f"Price: {data['price']} per month\n"
                output += f"Property Type: {data['property_type'] or 'Not specified'}\n"
                output += f"Rooms: {data['room_count'] or 'Not specified'}\n"
                output += f"Bathrooms: {data['bathroom_count'] or 'Not specified'}\n"
                output += f"Area: {data['area_sqm'] or 'Not specified'} sqm\n"
            else:
                data = res["data"]
                output += f"ID: {data['id']}\n"
                output += f"Seeker ID: {data['seeker_id']}\n"
                output += f"Desired Location: {data['desired_location']}\n"
                output += f"Budget: {data['budget_min']} - {data['budget_max']}\n"
                output += f"Property Type: {data['desired_property_type'] or 'Not specified'}\n"
                output += f"Min Rooms: {data['min_room_count'] or 'Not specified'}\n"
                output += f"Min Bathrooms: {data['min_bathroom_count'] or 'Not specified'}\n"
                output += f"Min Area: {data['min_area_sqm'] or 'Not specified'} sqm\n"
            output += "\n"
        
        return output
    
    except Exception as e:
        return f"Error during hybrid search: {str(e)}"
    finally:
        db.close()