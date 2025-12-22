#!/usr/bin/env python3
"""
Test the enhanced matching algorithm.
"""

import sys
sys.path.append('/workspace/projects/src')

from tools.matching_algorithm import (
    calculate_location_similarity,
    calculate_price_suitability,
    calculate_property_type_match,
    calculate_room_count_match,
    calculate_bathroom_count_match,
    calculate_area_match,
    calculate_amenities_overlap,
    calculate_date_overlap,
    calculate_enhanced_match_score,
    get_match_score_breakdown
)
import datetime

# Mock objects simulating SQLAlchemy models
class MockListing:
    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

class MockRequest:
    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

def test_location_similarity():
    print("Testing location similarity...")
    # Exact match
    assert calculate_location_similarity("New York", "New York") == 1.0
    # Partial match
    assert calculate_location_similarity("New York City", "New York") == 0.7
    # Token overlap
    score = calculate_location_similarity("New York Downtown", "Downtown New York")
    assert score > 0.0
    # No match
    assert calculate_location_similarity("London", "Paris") == 0.0
    print("  Passed")

def test_price_suitability():
    print("Testing price suitability...")
    # Within budget
    assert calculate_price_suitability(1000, 800, 1200) == 1.0
    # Below minimum
    score = calculate_price_suitability(500, 800, 1200)
    assert 0.3 <= score < 1.0
    # Above maximum but within tolerance
    score = calculate_price_suitability(1300, 800, 1200, tolerance_percent=0.2)
    assert 0.5 <= score <= 1.0
    # Beyond tolerance
    score = calculate_price_suitability(1500, 800, 1200, tolerance_percent=0.2)
    assert score == 0.3
    print("  Passed")

def test_amenities_overlap():
    print("Testing amenities overlap...")
    listing_amenities = {"wifi": True, "parking": False, "pool": True}
    request_amenities = {"wifi": True, "parking": True}
    score = calculate_amenities_overlap(listing_amenities, request_amenities)
    # Only wifi matches (parking is false in listing, true in request)
    # intersection {wifi}, union {wifi, parking, pool} = 1/3 ≈ 0.333
    assert abs(score - 0.333) < 0.001
    print("  Passed")

def test_date_overlap():
    print("Testing date overlap...")
    base = datetime.datetime(2024, 1, 1)
    listing_from = base
    listing_to = base + datetime.timedelta(days=30)
    request_from = base + datetime.timedelta(days=5)
    request_to = base + datetime.timedelta(days=25)
    score = calculate_date_overlap(listing_from, listing_to, request_from, request_to)
    # Overlap 20 days out of 20 requested days = 1.0
    assert score == 1.0
    print("  Passed")

def test_enhanced_match_score():
    print("Testing enhanced match score...")
    # Create mock listing and request
    listing = MockListing(
        id=1,
        location="New York",
        price_per_month=1000.0,
        property_type="apartment",
        room_count=2,
        bathroom_count=1,
        area_sqm=60.0,
        amenities={"wifi": True, "parking": True},
        available_from=datetime.datetime(2024, 1, 1),
        available_to=datetime.datetime(2024, 12, 31)
    )
    
    request = MockRequest(
        id=1,
        desired_location="New York",
        budget_min=800.0,
        budget_max=1200.0,
        desired_property_type="apartment",
        min_room_count=2,
        min_bathroom_count=1,
        min_area_sqm=50.0,
        required_amenities={"wifi": True},
        move_in_date=datetime.datetime(2024, 2, 1),
        move_out_date=datetime.datetime(2024, 8, 31)
    )
    
    score = calculate_enhanced_match_score(listing, request)
    print(f"  Match score: {score}")
    assert 0.0 <= score <= 1.0
    
    # Get breakdown
    breakdown = get_match_score_breakdown(listing, request)
    print(f"  Breakdown: {breakdown}")
    assert "features" in breakdown
    assert "final_score" in breakdown
    assert breakdown["final_score"] == score
    print("  Passed")

def main():
    print("Running enhanced matching algorithm tests...")
    try:
        test_location_similarity()
        test_price_suitability()
        test_amenities_overlap()
        test_date_overlap()
        test_enhanced_match_score()
        print("\nAll tests passed!")
        return 0
    except AssertionError as e:
        print(f"\nTest failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    except Exception as e:
        print(f"\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())