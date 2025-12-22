from typing import List, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import datetime

from storage.database.shared.model import Match, Listing, RentalRequest

# --- Pydantic Models ---
class MatchCreate(BaseModel):
    listing_id: int = Field(..., description="房源ID")
    request_id: int = Field(..., description="求租需求ID")
    match_score: float = Field(..., ge=0, le=1, description="匹配分数（0-1）")
    status: str = Field(default="pending", description="状态：pending, accepted, rejected")

class MatchUpdate(BaseModel):
    match_score: Optional[float] = None
    status: Optional[str] = None

class MatchSearch(BaseModel):
    listing_id: Optional[int] = None
    request_id: Optional[int] = None
    status: Optional[str] = None
    min_score: Optional[float] = None
    max_score: Optional[float] = None

# --- Manager Class ---
class MatchManager:
    """Manager class for Match operations using Pydantic models for validation."""

    def create_match(self, db: Session, match_in: MatchCreate) -> Match:
        match_data = match_in.model_dump()
        db_match = Match(**match_data)
        db.add(db_match)
        try:
            db.commit()
            db.refresh(db_match)
            return db_match
        except Exception:
            db.rollback()
            raise

    def get_matches(self, db: Session, skip: int = 0, limit: int = 100, **filters) -> List[Match]:
        query = db.query(Match)
        for attr, value in filters.items():
            if hasattr(Match, attr):
                query = query.filter(getattr(Match, attr) == value)
        return query.offset(skip).limit(limit).all()

    def get_match_by_id(self, db: Session, match_id: int) -> Optional[Match]:
        return db.query(Match).filter(Match.id == match_id).first()

    def update_match(self, db: Session, match_id: int, match_in: MatchUpdate) -> Optional[Match]:
        db_match = self.get_match_by_id(db, match_id)
        if not db_match:
            return None
        update_data = match_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if hasattr(db_match, field):
                setattr(db_match, field, value)
        db.add(db_match)
        try:
            db.commit()
            db.refresh(db_match)
            return db_match
        except Exception:
            db.rollback()
            raise

    def delete_match(self, db: Session, match_id: int) -> bool:
        db_match = self.get_match_by_id(db, match_id)
        if not db_match:
            return False
        db.delete(db_match)
        try:
            db.commit()
            return True
        except Exception:
            db.rollback()
            raise

    def search_matches(self, db: Session, search: MatchSearch, skip: int = 0, limit: int = 100) -> List[Match]:
        query = db.query(Match)
        
        if search.listing_id:
            query = query.filter(Match.listing_id == search.listing_id)
        if search.request_id:
            query = query.filter(Match.request_id == search.request_id)
        if search.status:
            query = query.filter(Match.status == search.status)
        if search.min_score is not None:
            query = query.filter(Match.match_score >= search.min_score)
        if search.max_score is not None:
            query = query.filter(Match.match_score <= search.max_score)
        
        return query.offset(skip).limit(limit).all()

    def find_matches_for_request(self, db: Session, request_id: int, limit: int = 10) -> List[Match]:
        """查找指定求租需求的所有匹配记录"""
        return db.query(Match).filter(Match.request_id == request_id).order_by(Match.match_score.desc()).limit(limit).all()

    def find_matches_for_listing(self, db: Session, listing_id: int, limit: int = 10) -> List[Match]:
        """查找指定房源的所有匹配记录"""
        return db.query(Match).filter(Match.listing_id == listing_id).order_by(Match.match_score.desc()).limit(limit).all()