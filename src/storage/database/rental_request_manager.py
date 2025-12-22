from typing import List, Optional, Dict, Any
from sqlalchemy import Boolean
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import datetime

from storage.database.shared.model import RentalRequest

# --- Pydantic Models ---
class RentalRequestCreate(BaseModel):
    seeker_id: str = Field(..., description="求租人标识")
    budget_min: float = Field(..., ge=0, description="最低预算")
    budget_max: float = Field(..., ge=0, description="最高预算")
    desired_location: str = Field(..., description="期望位置")
    desired_property_type: Optional[str] = Field(None, description="期望房屋类型")
    min_room_count: Optional[int] = Field(None, ge=0, description="最小房间数")
    min_bathroom_count: Optional[int] = Field(None, ge=0, description="最小卫生间数")
    min_area_sqm: Optional[float] = Field(None, ge=0, description="最小面积")
    required_amenities: Optional[Dict[str, Any]] = Field(None, description="必需设施")
    move_in_date: Optional[datetime.datetime] = Field(None, description="期望入住日期")
    move_out_date: Optional[datetime.datetime] = Field(None, description="期望退租日期")

class RentalRequestUpdate(BaseModel):
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    desired_location: Optional[str] = None
    desired_property_type: Optional[str] = None
    min_room_count: Optional[int] = None
    min_bathroom_count: Optional[int] = None
    min_area_sqm: Optional[float] = None
    required_amenities: Optional[Dict[str, Any]] = None
    move_in_date: Optional[datetime.datetime] = None
    move_out_date: Optional[datetime.datetime] = None

class RentalRequestSearch(BaseModel):
    seeker_id: Optional[str] = None
    desired_location: Optional[str] = None
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    desired_property_type: Optional[str] = None
    min_room_count: Optional[int] = None
    min_bathroom_count: Optional[int] = None
    min_area_sqm: Optional[float] = None
    required_amenities: Optional[List[str]] = None
    move_in_date: Optional[datetime.datetime] = None
    move_out_date: Optional[datetime.datetime] = None

# --- Manager Class ---
class RentalRequestManager:
    """Manager class for RentalRequest operations using Pydantic models for validation."""

    def create_rental_request(self, db: Session, request_in: RentalRequestCreate) -> RentalRequest:
        request_data = request_in.model_dump()
        db_request = RentalRequest(**request_data)
        db.add(db_request)
        try:
            db.commit()
            db.refresh(db_request)
            return db_request
        except Exception:
            db.rollback()
            raise

    def get_rental_requests(self, db: Session, skip: int = 0, limit: int = 100, **filters) -> List[RentalRequest]:
        query = db.query(RentalRequest)
        for attr, value in filters.items():
            if hasattr(RentalRequest, attr):
                query = query.filter(getattr(RentalRequest, attr) == value)
        return query.offset(skip).limit(limit).all()

    def get_rental_request_by_id(self, db: Session, request_id: int) -> Optional[RentalRequest]:
        return db.query(RentalRequest).filter(RentalRequest.id == request_id).first()

    def update_rental_request(self, db: Session, request_id: int, request_in: RentalRequestUpdate) -> Optional[RentalRequest]:
        db_request = self.get_rental_request_by_id(db, request_id)
        if not db_request:
            return None
        update_data = request_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if hasattr(db_request, field):
                setattr(db_request, field, value)
        db.add(db_request)
        try:
            db.commit()
            db.refresh(db_request)
            return db_request
        except Exception:
            db.rollback()
            raise

    def delete_rental_request(self, db: Session, request_id: int) -> bool:
        db_request = self.get_rental_request_by_id(db, request_id)
        if not db_request:
            return False
        db.delete(db_request)
        try:
            db.commit()
            return True
        except Exception:
            db.rollback()
            raise

    def search_rental_requests(self, db: Session, search: RentalRequestSearch, skip: int = 0, limit: int = 100) -> List[RentalRequest]:
        query = db.query(RentalRequest)
        
        if search.seeker_id:
            query = query.filter(RentalRequest.seeker_id == search.seeker_id)
        if search.desired_location:
            query = query.filter(RentalRequest.desired_location.ilike(f"%{search.desired_location}%"))
        if search.budget_min is not None:
            query = query.filter(RentalRequest.budget_min >= search.budget_min)
        if search.budget_max is not None:
            query = query.filter(RentalRequest.budget_max <= search.budget_max)
        if search.desired_property_type:
            query = query.filter(RentalRequest.desired_property_type == search.desired_property_type)
        if search.min_room_count is not None:
            query = query.filter(RentalRequest.min_room_count >= search.min_room_count)
        if search.min_bathroom_count is not None:
            query = query.filter(RentalRequest.min_bathroom_count >= search.min_bathroom_count)
        if search.min_area_sqm is not None:
            query = query.filter(RentalRequest.min_area_sqm >= search.min_area_sqm)
        if search.required_amenities:
            for amenity in search.required_amenities:
                query = query.filter(RentalRequest.required_amenities[amenity].as_boolean() == True)
        if search.move_in_date:
            query = query.filter(RentalRequest.move_in_date <= search.move_in_date)
        if search.move_out_date:
            query = query.filter(RentalRequest.move_out_date >= search.move_out_date)
        
        return query.offset(skip).limit(limit).all()

    def get_all_rental_requests(self, db: Session) -> List[RentalRequest]:
        """Get all rental requests."""
        return db.query(RentalRequest).all()