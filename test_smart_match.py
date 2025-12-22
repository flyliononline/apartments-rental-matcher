import sys
sys.path.append('/workspace/projects/src')

from storage.database.db import get_session
from storage.database.listing_manager import ListingManager
from storage.database.rental_request_manager import RentalRequestManager
from storage.database.match_manager import MatchManager

db = get_session()
try:
    listing_manager = ListingManager()
    request_manager = RentalRequestManager()
    match_manager = MatchManager()
    
    # Check if listing ID 2 exists
    listing = listing_manager.get_listing_by_id(db, 2)
    print("Listing:", listing)
    
    # Check if request ID 1 exists
    request = request_manager.get_rental_request_by_id(db, 1)
    print("Request:", request)
    
    # Try to create a match
    from tools.rental_matching_tools import calculate_match_score
    score = calculate_match_score(listing, request)
    print("Match score:", score)
    
    # Create match record
    from storage.database.match_manager import MatchCreate
    match_in = MatchCreate(listing_id=2, request_id=1, match_score=score, status="pending")
    match = match_manager.create_match(db, match_in)
    print("Match created:", match.id)
    
except Exception as e:
    print("Error:", e)
    import traceback
    traceback.print_exc()
finally:
    db.close()