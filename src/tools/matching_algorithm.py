"""
Enhanced matching algorithm for rental listings and requests.
Features include location similarity, price suitability, amenities overlap, date overlap, etc.
"""

import os
import json
from typing import Dict, Any, Optional
import datetime

# Load configuration
def load_matching_config():
    """Load matching weights and parameters from config file."""
    workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    config_path = os.path.join(workspace_path, "config/matching_weights.json")
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        return config
    except FileNotFoundError:
        # Return default configuration if file not found
        default_config = {
            "weights": {
                "location_similarity": 0.25,
                "price_suitability": 0.20,
                "property_type_match": 0.10,
                "room_count_match": 0.08,
                "bathroom_count_match": 0.07,
                "area_match": 0.05,
                "amenities_overlap": 0.15,
                "date_overlap": 0.10
            },
            "parameters": {
                "price_tolerance_percent": 0.2,
                "min_date_overlap_days": 7,
                "location_exact_match_bonus": 0.1,
                "use_semantic_similarity": False,
                "semantic_similarity_weight": 0.0
            }
        }
        # Create the config file with default values
        os.makedirs(os.path.dirname(config_path), exist_ok=True)
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(default_config, f, indent=2)
        return default_config


# Feature calculation functions
def calculate_location_similarity(listing_location: str, request_location: str, exact_match_bonus: float = 0.1) -> float:
    """
    Calculate location similarity score.
    
    Args:
        listing_location: Location from listing
        request_location: Desired location from request
        exact_match_bonus: Bonus score for exact match
    
    Returns:
        Similarity score between 0 and 1
    """
    if not listing_location or not request_location:
        return 0.0
    
    listing_loc = listing_location.lower().strip()
    request_loc = request_location.lower().strip()
    
    # Exact match
    if listing_loc == request_loc:
        return 1.0
    
    # Partial match (request location contains in listing location or vice versa)
    if request_loc in listing_loc or listing_loc in request_loc:
        return 0.7
    
    # Token overlap (simple word matching)
    listing_words = set(listing_loc.split())
    request_words = set(request_loc.split())
    if listing_words and request_words:
        overlap = len(listing_words.intersection(request_words))
        total = len(listing_words.union(request_words))
        if total > 0:
            return overlap / total
    
    return 0.0


def calculate_price_suitability(listing_price: float, request_min: float, request_max: float, 
                                tolerance_percent: float = 0.2) -> float:
    """
    Calculate price suitability score.
    
    Args:
        listing_price: Monthly rent from listing
        request_min: Minimum budget from request
        request_max: Maximum budget from request
        tolerance_percent: Allowable percentage over budget (0-1)
    
    Returns:
        Score between 0 and 1
    """
    if not listing_price or not request_min or not request_max:
        return 0.0
    
    # Within budget range
    if request_min <= listing_price <= request_max:
        return 1.0
    
    # Below minimum budget (too cheap) - might indicate lower quality
    if listing_price < request_min:
        # Normalize: the closer to request_min, the better
        diff = request_min - listing_price
        # If price is much lower, score lower
        if request_min > 0:
            ratio = 1.0 - (diff / request_min)
            return max(0.3, ratio)  # At least 0.3
    
    # Above maximum budget
    if listing_price > request_max:
        # Allow some tolerance
        allowed_max = request_max * (1 + tolerance_percent)
        if listing_price <= allowed_max:
            # Linear decay from 1.0 to 0.5 within tolerance
            excess = listing_price - request_max
            tolerance_range = request_max * tolerance_percent
            if tolerance_range > 0:
                decay = 1.0 - (excess / tolerance_range) * 0.5
                return max(0.5, decay)
        
        # Beyond tolerance
        return 0.3
    
    return 0.5


def calculate_property_type_match(listing_type: Optional[str], request_type: Optional[str]) -> float:
    """Calculate property type match score (exact match)."""
    if not listing_type or not request_type:
        return 0.0
    
    if listing_type.lower() == request_type.lower():
        return 1.0
    
    # Could add hierarchical matching (e.g., "apartment" matches "condo")
    return 0.0


def calculate_room_count_match(listing_rooms: Optional[int], request_min_rooms: Optional[int]) -> float:
    """Calculate room count match score."""
    if listing_rooms is None or request_min_rooms is None:
        return 0.0
    
    if listing_rooms >= request_min_rooms:
        return 1.0
    
    # Partial score based on how close
    if request_min_rooms > 0:
        ratio = listing_rooms / request_min_rooms
        return max(0.0, min(1.0, ratio))
    
    return 0.0


def calculate_bathroom_count_match(listing_bathrooms: Optional[int], request_min_bathrooms: Optional[int]) -> float:
    """Calculate bathroom count match score."""
    if listing_bathrooms is None or request_min_bathrooms is None:
        return 0.0
    
    if listing_bathrooms >= request_min_bathrooms:
        return 1.0
    
    if request_min_bathrooms > 0:
        ratio = listing_bathrooms / request_min_bathrooms
        return max(0.0, min(1.0, ratio))
    
    return 0.0


def calculate_area_match(listing_area: Optional[float], request_min_area: Optional[float]) -> float:
    """Calculate area match score."""
    if listing_area is None or request_min_area is None:
        return 0.0
    
    if listing_area >= request_min_area:
        return 1.0
    
    if request_min_area > 0:
        ratio = listing_area / request_min_area
        return max(0.0, min(1.0, ratio))
    
    return 0.0


def calculate_amenities_overlap(listing_amenities: Optional[Dict[str, Any]], 
                                request_required_amenities: Optional[Dict[str, Any]]) -> float:
    """
    Calculate amenities overlap using Jaccard similarity.
    
    Args:
        listing_amenities: Dictionary of amenities from listing (e.g., {"wifi": true, "parking": false})
        request_required_amenities: Dictionary of required amenities from request
    
    Returns:
        Jaccard similarity between 0 and 1
    """
    if not listing_amenities and not request_required_amenities:
        return 1.0  # Both empty means perfect match
    
    if not listing_amenities or not request_required_amenities:
        return 0.0
    
    # Extract keys where value is True (available/required)
    listing_keys = {key for key, value in listing_amenities.items() if value is True}
    request_keys = {key for key, value in request_required_amenities.items() if value is True}
    
    if not request_keys:
        return 1.0  # No requirements means perfect match
    
    # Jaccard similarity
    intersection = len(listing_keys.intersection(request_keys))
    union = len(listing_keys.union(request_keys))
    
    if union == 0:
        return 0.0
    
    return intersection / union


def calculate_date_overlap(listing_available_from: Optional[datetime.datetime],
                           listing_available_to: Optional[datetime.datetime],
                           request_move_in: Optional[datetime.datetime],
                           request_move_out: Optional[datetime.datetime],
                           min_overlap_days: int = 7) -> float:
    """
    Calculate date overlap score.
    
    Args:
        listing_available_from: When listing becomes available
        listing_available_to: When listing is available until
        request_move_in: Desired move-in date
        request_move_out: Desired move-out date
        min_overlap_days: Minimum required overlap in days
    
    Returns:
        Score between 0 and 1
    """
    # Handle None values
    if not listing_available_from or not listing_available_to or not request_move_in or not request_move_out:
        return 0.0
    
    # Ensure dates are timezone-aware or naive consistently
    # For simplicity, assume they are comparable
    
    # No overlap if listing ends before request starts or listing starts after request ends
    if listing_available_to < request_move_in or listing_available_from > request_move_out:
        return 0.0
    
    # Calculate overlap period
    overlap_start = max(listing_available_from, request_move_in)
    overlap_end = min(listing_available_to, request_move_out)
    
    if overlap_end <= overlap_start:
        return 0.0
    
    overlap_days = (overlap_end - overlap_start).days
    
    # Calculate total requested duration
    request_days = (request_move_out - request_move_in).days
    if request_days <= 0:
        return 0.0
    
    # Score based on proportion of overlap
    overlap_ratio = overlap_days / request_days
    
    # Apply minimum overlap requirement
    if overlap_days < min_overlap_days:
        # Reduce score if minimum not met
        return overlap_ratio * 0.5
    
    return overlap_ratio


# Main matching function
def calculate_enhanced_match_score(listing, request, config: Optional[Dict[str, Any]] = None) -> float:
    """
    Calculate enhanced match score between a listing and a request.
    
    Args:
        listing: Listing SQLAlchemy model instance
        request: RentalRequest SQLAlchemy model instance
        config: Optional configuration dictionary
    
    Returns:
        Match score between 0 and 1
    """
    if config is None:
        config = load_matching_config()
    
    weights = config.get("weights", {})
    params = config.get("parameters", {})
    
    # Calculate individual feature scores
    features = {}
    
    # Location similarity
    features["location_similarity"] = calculate_location_similarity(
        listing.location, request.desired_location,
        exact_match_bonus=params.get("location_exact_match_bonus", 0.1)
    )
    
    # Price suitability
    features["price_suitability"] = calculate_price_suitability(
        listing.price_per_month, request.budget_min, request.budget_max,
        tolerance_percent=params.get("price_tolerance_percent", 0.2)
    )
    
    # Property type match
    features["property_type_match"] = calculate_property_type_match(
        listing.property_type, request.desired_property_type
    )
    
    # Room count match
    features["room_count_match"] = calculate_room_count_match(
        listing.room_count, request.min_room_count
    )
    
    # Bathroom count match
    features["bathroom_count_match"] = calculate_bathroom_count_match(
        listing.bathroom_count, request.min_bathroom_count
    )
    
    # Area match
    features["area_match"] = calculate_area_match(
        listing.area_sqm, request.min_area_sqm
    )
    
    # Amenities overlap
    features["amenities_overlap"] = calculate_amenities_overlap(
        listing.amenities, request.required_amenities
    )
    
    # Date overlap
    features["date_overlap"] = calculate_date_overlap(
        listing.available_from, listing.available_to,
        request.move_in_date, request.move_out_date,
        min_overlap_days=params.get("min_date_overlap_days", 7)
    )
    
    # Calculate weighted sum
    total_score = 0.0
    total_weight = 0.0
    
    for feature_name, weight in weights.items():
        if feature_name in features:
            feature_score = features[feature_name]
            total_score += feature_score * weight
            total_weight += weight
    
    # Normalize by total weight (if > 0)
    if total_weight > 0:
        final_score = total_score / total_weight
    else:
        final_score = 0.0
    
    # Ensure score is between 0 and 1
    return max(0.0, min(1.0, final_score))


# Utility function to get feature breakdown (for debugging/explanation)
def get_match_score_breakdown(listing, request, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Get detailed breakdown of match score calculation.
    
    Returns:
        Dictionary with feature scores, weights, and final score
    """
    if config is None:
        config = load_matching_config()
    
    weights = config.get("weights", {})
    params = config.get("parameters", {})
    
    # Calculate all features
    features = {}
    
    features["location_similarity"] = calculate_location_similarity(
        listing.location, request.desired_location,
        exact_match_bonus=params.get("location_exact_match_bonus", 0.1)
    )
    
    features["price_suitability"] = calculate_price_suitability(
        listing.price_per_month, request.budget_min, request.budget_max,
        tolerance_percent=params.get("price_tolerance_percent", 0.2)
    )
    
    features["property_type_match"] = calculate_property_type_match(
        listing.property_type, request.desired_property_type
    )
    
    features["room_count_match"] = calculate_room_count_match(
        listing.room_count, request.min_room_count
    )
    
    features["bathroom_count_match"] = calculate_bathroom_count_match(
        listing.bathroom_count, request.min_bathroom_count
    )
    
    features["area_match"] = calculate_area_match(
        listing.area_sqm, request.min_area_sqm
    )
    
    features["amenities_overlap"] = calculate_amenities_overlap(
        listing.amenities, request.required_amenities
    )
    
    features["date_overlap"] = calculate_date_overlap(
        listing.available_from, listing.available_to,
        request.move_in_date, request.move_out_date,
        min_overlap_days=params.get("min_date_overlap_days", 7)
    )
    
    # Calculate weighted score
    total_score = 0.0
    total_weight = 0.0
    
    for feature_name, weight in weights.items():
        if feature_name in features:
            feature_score = features[feature_name]
            total_score += feature_score * weight
            total_weight += weight
    
    final_score = total_score / total_weight if total_weight > 0 else 0.0
    
    return {
        "features": features,
        "weights": weights,
        "total_weight": total_weight,
        "weighted_score": total_score,
        "final_score": final_score
    }