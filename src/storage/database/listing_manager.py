from typing import List, Optional, Dict, Any
from sqlalchemy import Boolean
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import datetime

from storage.database.shared.model import Listing

# --- Pydantic Models ---
class ListingCreate(BaseModel):
    landlord_id: str = Field(..., description="房东标识")
    title: str = Field(..., description="房源标题")
    description: Optional[str] = Field(None, description="房源描述")
    location: str = Field(..., description="位置")
    price_per_month: float = Field(..., ge=0, description="月租金")
    property_type: Optional[str] = Field(None, description="房屋类型")
    room_count: Optional[int] = Field(None, ge=0, description="房间数")
    bathroom_count: Optional[int] = Field(None, ge=0, description="卫生间数")
    area_sqm: Optional[float] = Field(None, ge=0, description="面积（平方米）")
    amenities: Optional[Dict[str, Any]] = Field(None, description="设施")
    available_from: Optional[datetime.datetime] = Field(None, description="可入住日期")
    available_to: Optional[datetime.datetime] = Field(None, description="可租到日期")

class ListingUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    price_per_month: Optional[float] = None
    property_type: Optional[str] = None
    room_count: Optional[int] = None
    bathroom_count: Optional[int] = None
    area_sqm: Optional[float] = None
    amenities: Optional[Dict[str, Any]] = None
    available_from: Optional[datetime.datetime] = None
    available_to: Optional[datetime.datetime] = None

class ListingSearch(BaseModel):
    landlord_id: Optional[str] = None
    location: Optional[str] = None
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    property_type: Optional[str] = None
    min_room_count: Optional[int] = None
    min_bathroom_count: Optional[int] = None
    min_area_sqm: Optional[float] = None
    amenities_required: Optional[List[str]] = None
    available_from: Optional[datetime.datetime] = None
    available_to: Optional[datetime.datetime] = None

# --- Manager Class ---
class ListingManager:
    """Manager class for Listing operations using Pydantic models for validation."""

    def create_listing(self, db: Session, listing_in: ListingCreate) -> Listing:
        listing_data = listing_in.model_dump()
        db_listing = Listing(**listing_data)
        db.add(db_listing)
        try:
            db.commit()
            db.refresh(db_listing)
            return db_listing
        except Exception:
            db.rollback()
            raise

    def get_listings(self, db: Session, skip: int = 0, limit: int = 100, **filters) -> List[Listing]:
        query = db.query(Listing)
        for attr, value in filters.items():
            if hasattr(Listing, attr):
                query = query.filter(getattr(Listing, attr) == value)
        return query.offset(skip).limit(limit).all()

    def get_listing_by_id(self, db: Session, listing_id: int) -> Optional[Listing]:
        return db.query(Listing).filter(Listing.id == listing_id).first()

    def update_listing(self, db: Session, listing_id: int, listing_in: ListingUpdate) -> Optional[Listing]:
        db_listing = self.get_listing_by_id(db, listing_id)
        if not db_listing:
            return None
        update_data = listing_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if hasattr(db_listing, field):
                setattr(db_listing, field, value)
        db.add(db_listing)
        try:
            db.commit()
            db.refresh(db_listing)
            return db_listing
        except Exception:
            db.rollback()
            raise

    def delete_listing(self, db: Session, listing_id: int) -> bool:
        db_listing = self.get_listing_by_id(db, listing_id)
        if not db_listing:
            return False
        db.delete(db_listing)
        try:
            db.commit()
            return True
        except Exception:
            db.rollback()
            raise

    def search_listings(self, db: Session, search: ListingSearch, skip: int = 0, limit: int = 100) -> List[Listing]:
        query = db.query(Listing)
        
        if search.landlord_id:
            query = query.filter(Listing.landlord_id == search.landlord_id)
        if search.location:
            query = query.filter(Listing.location.ilike(f"%{search.location}%"))
        if search.price_min is not None:
            query = query.filter(Listing.price_per_month >= search.price_min)
        if search.price_max is not None:
            query = query.filter(Listing.price_per_month <= search.price_max)
        if search.property_type:
            query = query.filter(Listing.property_type == search.property_type)
        if search.min_room_count is not None:
            query = query.filter(Listing.room_count >= search.min_room_count)
        if search.min_bathroom_count is not None:
            query = query.filter(Listing.bathroom_count >= search.min_bathroom_count)
        if search.min_area_sqm is not None:
            query = query.filter(Listing.area_sqm >= search.min_area_sqm)
        if search.amenities_required:
            for amenity in search.amenities_required:
                query = query.filter(Listing.amenities[amenity].as_boolean() == True)
        if search.available_from:
            query = query.filter(Listing.available_from <= search.available_from)
        if search.available_to:
            query = query.filter(Listing.available_to >= search.available_to)
        
        return query.offset(skip).limit(limit).all()

    def get_all_listings(self, db: Session) -> List[Listing]:
        """Get all listings."""
        return db.query(Listing).all()