from typing import Optional, Dict, Any, List
from langchain.tools import tool, ToolRuntime
from pydantic import BaseModel, Field
import datetime

from storage.database.db import get_session
from storage.database.listing_manager import ListingManager, ListingCreate, ListingSearch
from storage.database.rental_request_manager import RentalRequestManager, RentalRequestCreate, RentalRequestSearch
from storage.database.match_manager import MatchManager, MatchCreate, MatchSearch
from .matching_algorithm import calculate_enhanced_match_score

# --- Helper functions ---
def dict_to_str(data: Dict[str, Any]) -> str:
    """Convert dictionary to readable string."""
    if not data:
        return "None"
    lines = []
    for key, value in data.items():
        if isinstance(value, dict):
            value = dict_to_str(value)
        lines.append(f"  {key}: {value}")
    return "\n".join(lines)

def listing_to_str(listing) -> str:
    """Convert Listing object to readable string (detailed)."""
    if not listing:
        return "Not found"
    return f"""
ID: {listing.id}
Landlord ID: {listing.landlord_id}
Title: {listing.title}
Description: {listing.description}
Location: {listing.location}
Price per month: {listing.price_per_month}
Property type: {listing.property_type}
Room count: {listing.room_count}
Bathroom count: {listing.bathroom_count}
Area (sqm): {listing.area_sqm}
Amenities: {dict_to_str(listing.amenities) if listing.amenities else 'None'}
Available from: {listing.available_from}
Available to: {listing.available_to}
Created at: {listing.created_at}
"""

def listing_to_summary(listing) -> str:
    """Convert Listing object to concise summary."""
    if not listing:
        return "Not found"
    # Extract key amenities if available
    amenities_summary = ""
    if listing.amenities:
        key_amenities = [k for k, v in listing.amenities.items() if v]
        if key_amenities:
            amenities_summary = f", 设施: {', '.join(key_amenities[:3])}"
            if len(key_amenities) > 3:
                amenities_summary += " 等"
    
    return f"🏠 房源 {listing.id}: {listing.title} | 📍 {listing.location} | 💰 ${listing.price_per_month}/月 | 🏡 {listing.property_type or '未指定'}{amenities_summary}"

def rental_request_to_str(request) -> str:
    """Convert RentalRequest object to readable string."""
    if not request:
        return "Not found"
    return f"""
ID: {request.id}
Seeker ID: {request.seeker_id}
Budget min: {request.budget_min}
Budget max: {request.budget_max}
Desired location: {request.desired_location}
Desired property type: {request.desired_property_type}
Min room count: {request.min_room_count}
Min bathroom count: {request.min_bathroom_count}
Min area (sqm): {request.min_area_sqm}
Required amenities: {dict_to_str(request.required_amenities) if request.required_amenities else 'None'}
Move-in date: {request.move_in_date}
Move-out date: {request.move_out_date}
Created at: {request.created_at}
"""

# --- Tool 1: Publish Listing ---
@tool
def publish_listing(
    landlord_id: str,
    title: str,
    location: str,
    price_per_month: float,
    description: Optional[str] = None,
    property_type: Optional[str] = None,
    room_count: Optional[int] = None,
    bathroom_count: Optional[int] = None,
    area_sqm: Optional[float] = None,
    amenities: Optional[Dict[str, Any]] = None,
    available_from: Optional[datetime.datetime] = None,
    available_to: Optional[datetime.datetime] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    Publish a new rental listing for landlords.
    
    Args:
        landlord_id: Identifier of the landlord (e.g., user ID).
        title: Title of the listing.
        location: Location of the property.
        price_per_month: Monthly rent price.
        description: Optional description.
        property_type: Type of property (e.g., apartment, house).
        room_count: Number of rooms.
        bathroom_count: Number of bathrooms.
        area_sqm: Area in square meters.
        amenities: Dictionary of amenities (e.g., {"wifi": true, "parking": false}).
        available_from: Date when property becomes available.
        available_to: Date until property is available.
    
    Returns:
        A string confirmation with listing details.
    """
    db = get_session()
    try:
        manager = ListingManager()
        listing_in = ListingCreate(
            landlord_id=landlord_id,
            title=title,
            description=description,
            location=location,
            price_per_month=price_per_month,
            property_type=property_type,
            room_count=room_count,
            bathroom_count=bathroom_count,
            area_sqm=area_sqm,
            amenities=amenities,
            available_from=available_from,
            available_to=available_to
        )
        listing = manager.create_listing(db, listing_in)
        return f"Listing published successfully!\n{listing_to_str(listing)}"
    except Exception as e:
        return f"Error publishing listing: {str(e)}"
    finally:
        db.close()

# --- Tool 2: Search Listings ---
@tool
def search_listings(
    location: Optional[str] = None,
    price_min: Optional[float] = None,
    price_max: Optional[float] = None,
    property_type: Optional[str] = None,
    min_room_count: Optional[int] = None,
    min_bathroom_count: Optional[int] = None,
    min_area_sqm: Optional[float] = None,
    amenities_required: Optional[List[str]] = None,
    available_from: Optional[datetime.datetime] = None,
    available_to: Optional[datetime.datetime] = None,
    skip: int = 0,
    limit: int = 20,
    runtime: ToolRuntime = None
) -> str:
    """
    Search rental listings based on various criteria.
    
    Args:
        location: Partial location match (case-insensitive).
        price_min: Minimum price per month.
        price_max: Maximum price per month.
        property_type: Exact property type.
        min_room_count: Minimum number of rooms.
        min_bathroom_count: Minimum number of bathrooms.
        min_area_sqm: Minimum area in square meters.
        amenities_required: List of amenities that must be present (e.g., ["wifi", "parking"]).
        available_from: Property must be available from this date.
        available_to: Property must be available until this date.
        skip: Number of results to skip (pagination).
        limit: Maximum number of results.
    
    Returns:
        A string with search results.
    """
    db = get_session()
    try:
        manager = ListingManager()
        search = ListingSearch(
            location=location,
            price_min=price_min,
            price_max=price_max,
            property_type=property_type,
            min_room_count=min_room_count,
            min_bathroom_count=min_bathroom_count,
            min_area_sqm=min_area_sqm,
            amenities_required=amenities_required,
            available_from=available_from,
            available_to=available_to
        )
        listings = manager.search_listings(db, search, skip=skip, limit=limit)
        if not listings:
            return "No listings found matching your criteria."
        
        result = f"🔍 找到 {len(listings)} 个房源：\n"
        for idx, listing in enumerate(listings, start=1):
            result += f"\n{idx}. {listing_to_summary(listing)}"
        
        # Add instruction for viewing details
        result += "\n\n💡 **提示**：要查看某个房源的详细信息，请说“查看房源 [ID]”，例如“查看房源 123”。"
        return result
    except Exception as e:
        return f"Error searching listings: {str(e)}"
    finally:
        db.close()

# --- Tool 3: Publish Rental Request ---
@tool
def publish_rental_request(
    seeker_id: str,
    budget_min: float,
    budget_max: float,
    desired_location: str,
    desired_property_type: Optional[str] = None,
    min_room_count: Optional[int] = None,
    min_bathroom_count: Optional[int] = None,
    min_area_sqm: Optional[float] = None,
    required_amenities: Optional[Dict[str, Any]] = None,
    move_in_date: Optional[datetime.datetime] = None,
    move_out_date: Optional[datetime.datetime] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    Publish a rental request for seekers.
    
    Args:
        seeker_id: Identifier of the seeker (e.g., user ID).
        budget_min: Minimum budget.
        budget_max: Maximum budget.
        desired_location: Desired location.
        desired_property_type: Desired property type.
        min_room_count: Minimum number of rooms.
        min_bathroom_count: Minimum number of bathrooms.
        min_area_sqm: Minimum area in square meters.
        required_amenities: Dictionary of required amenities.
        move_in_date: Desired move-in date.
        move_out_date: Desired move-out date.
    
    Returns:
        A string confirmation with request details.
    """
    db = get_session()
    try:
        manager = RentalRequestManager()
        request_in = RentalRequestCreate(
            seeker_id=seeker_id,
            budget_min=budget_min,
            budget_max=budget_max,
            desired_location=desired_location,
            desired_property_type=desired_property_type,
            min_room_count=min_room_count,
            min_bathroom_count=min_bathroom_count,
            min_area_sqm=min_area_sqm,
            required_amenities=required_amenities,
            move_in_date=move_in_date,
            move_out_date=move_out_date
        )
        request = manager.create_rental_request(db, request_in)
        return f"Rental request published successfully!\n{rental_request_to_str(request)}"
    except Exception as e:
        return f"Error publishing rental request: {str(e)}"
    finally:
        db.close()

# --- Tool 4: Search Rental Requests ---
@tool
def search_rental_requests(
    desired_location: Optional[str] = None,
    budget_min: Optional[float] = None,
    budget_max: Optional[float] = None,
    desired_property_type: Optional[str] = None,
    min_room_count: Optional[int] = None,
    min_bathroom_count: Optional[int] = None,
    min_area_sqm: Optional[float] = None,
    required_amenities: Optional[List[str]] = None,
    move_in_date: Optional[datetime.datetime] = None,
    move_out_date: Optional[datetime.datetime] = None,
    skip: int = 0,
    limit: int = 20,
    runtime: ToolRuntime = None
) -> str:
    """
    Search rental requests based on various criteria.
    
    Args:
        desired_location: Partial location match (case-insensitive).
        budget_min: Minimum budget.
        budget_max: Maximum budget.
        desired_property_type: Exact property type.
        min_room_count: Minimum number of rooms.
        min_bathroom_count: Minimum number of bathrooms.
        min_area_sqm: Minimum area in square meters.
        required_amenities: List of amenities that must be present.
        move_in_date: Request must have move-in date before or equal to this.
        move_out_date: Request must have move-out date after or equal to this.
    
    Returns:
        A string with search results.
    """
    db = get_session()
    try:
        manager = RentalRequestManager()
        search = RentalRequestSearch(
            desired_location=desired_location,
            budget_min=budget_min,
            budget_max=budget_max,
            desired_property_type=desired_property_type,
            min_room_count=min_room_count,
            min_bathroom_count=min_bathroom_count,
            min_area_sqm=min_area_sqm,
            required_amenities=required_amenities,
            move_in_date=move_in_date,
            move_out_date=move_out_date
        )
        requests = manager.search_rental_requests(db, search, skip=skip, limit=limit)
        if not requests:
            return "No rental requests found matching your criteria."
        
        result = f"Found {len(requests)} request(s):\n"
        for idx, request in enumerate(requests, start=1):
            result += f"\n--- Request {idx} ---\n"
            result += rental_request_to_str(request)
        return result
    except Exception as e:
        return f"Error searching rental requests: {str(e)}"
    finally:
        db.close()

# --- Tool 5: Smart Match ---
@tool
def smart_match(
    request_id: Optional[int] = None,
    listing_id: Optional[int] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    Perform smart matching between rental requests and listings.
    
    Either provide a request_id to find matching listings, or a listing_id to find matching requests.
    The matching algorithm considers location, price, property type, room count, amenities, and dates.
    
    Args:
        request_id: ID of a rental request to find matching listings.
        listing_id: ID of a listing to find matching rental requests.
    
    Returns:
        A string with matching results and match scores.
    """
    db = get_session()
    try:
        listing_manager = ListingManager()
        request_manager = RentalRequestManager()
        match_manager = MatchManager()
        
        if request_id and listing_id:
            return "Please provide only one of request_id or listing_id, not both."
        elif request_id:
            # Find matching listings for a request
            request = request_manager.get_rental_request_by_id(db, request_id)
            if not request:
                return f"Rental request with ID {request_id} not found."
            
            # Build search criteria from request
            search = ListingSearch(
                location=request.desired_location,
                price_min=request.budget_min,
                price_max=request.budget_max,
                property_type=request.desired_property_type,
                min_room_count=request.min_room_count,
                min_bathroom_count=request.min_bathroom_count,
                min_area_sqm=request.min_area_sqm,
                amenities_required=list(request.required_amenities.keys()) if request.required_amenities else None,
                available_from=request.move_in_date,
                available_to=request.move_out_date
            )
            listings = listing_manager.search_listings(db, search, limit=50)
            
            if not listings:
                return f"No matching listings found for request ID {request_id}."
            
            # Calculate match scores (simplified)
            matches = []
            for listing in listings:
                score = calculate_enhanced_match_score(listing, request)
                matches.append((listing, score))
            
            # Sort by score descending
            matches.sort(key=lambda x: x[1], reverse=True)
            
            result = f"Found {len(matches)} potential matches for request ID {request_id}:\n"
            for idx, (listing, score) in enumerate(matches[:10], start=1):
                result += f"\n--- Match {idx} (Score: {score:.2f}) ---\n"
                result += listing_to_str(listing)
                # Create match record
                match_in = MatchCreate(
                    listing_id=listing.id,
                    request_id=request_id,
                    match_score=score,
                    status="pending"
                )
                match_manager.create_match(db, match_in)
            
            return result
        
        elif listing_id:
            # Find matching requests for a listing
            listing = listing_manager.get_listing_by_id(db, listing_id)
            if not listing:
                return f"Listing with ID {listing_id} not found."
            
            # Build search criteria from listing
            search = RentalRequestSearch(
                desired_location=listing.location,
                budget_min=0,
                budget_max=listing.price_per_month * 1.5,  # Allow some flexibility
                desired_property_type=listing.property_type,
                min_room_count=listing.room_count,
                min_bathroom_count=listing.bathroom_count,
                min_area_sqm=listing.area_sqm,
                required_amenities=list(listing.amenities.keys()) if listing.amenities else None,
                move_in_date=listing.available_from,
                move_out_date=listing.available_to
            )
            requests = request_manager.search_rental_requests(db, search, limit=50)
            
            if not requests:
                return f"No matching rental requests found for listing ID {listing_id}."
            
            # Calculate match scores
            matches = []
            for request in requests:
                score = calculate_enhanced_match_score(listing, request)
                matches.append((request, score))
            
            matches.sort(key=lambda x: x[1], reverse=True)
            
            result = f"Found {len(matches)} potential matches for listing ID {listing_id}:\n"
            for idx, (request, score) in enumerate(matches[:10], start=1):
                result += f"\n--- Match {idx} (Score: {score:.2f}) ---\n"
                result += rental_request_to_str(request)
                # Create match record
                match_in = MatchCreate(
                    listing_id=listing_id,
                    request_id=request.id,
                    match_score=score,
                    status="pending"
                )
                match_manager.create_match(db, match_in)
            
            return result
        
        else:
            return "Please provide either request_id or listing_id."
    
    except Exception as e:
        return f"Error performing smart match: {str(e)}"
    finally:
        db.close()

def calculate_match_score(listing, request) -> float:
    """
    Calculate a match score between a listing and a request.
    Uses enhanced matching algorithm with configurable weights.
    """
    return calculate_enhanced_match_score(listing, request)

# --- Tool 6: Get Listing Details ---
@tool
def get_listing_details(
    listing_id: int,
    runtime: ToolRuntime = None
) -> str:
    """
    Get detailed information for a specific listing by ID.
    
    Args:
        listing_id: The ID of the listing to retrieve.
    
    Returns:
        A string with detailed listing information.
    """
    db = get_session()
    try:
        manager = ListingManager()
        listing = manager.get_listing_by_id(db, listing_id)
        if not listing:
            return f"❌ 房源 ID {listing_id} 未找到。"
        
        result = f"📋 **房源详情 (ID: {listing.id})**\n"
        result += listing_to_str(listing)
        
        # Add image hint if applicable
        if listing.amenities and "image_urls" in listing.amenities:
            urls = listing.amenities["image_urls"]
            if urls:
                result += f"\n🖼️ **图片链接**：{urls[0] if isinstance(urls, list) else urls}"
                result += "\n（当前系统暂不支持直接查看图片，请复制链接到浏览器打开）"
        
        return result
    except Exception as e:
        return f"Error retrieving listing details: {str(e)}"
    finally:
        db.close()