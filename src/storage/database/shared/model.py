from sqlalchemy import BigInteger, Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, String, Text, JSON, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from typing import Optional
import datetime

class Base(DeclarativeBase):
    pass

class Listing(Base):
    __tablename__ = "listings"
    
    id = Column(Integer, primary_key=True)
    landlord_id = Column(String(255), nullable=False, comment="房东标识")
    title = Column(String(255), nullable=False, comment="房源标题")
    description = Column(Text, nullable=True, comment="房源描述")
    location = Column(String(255), nullable=False, comment="位置")
    price_per_month = Column(Float, nullable=False, comment="月租金")
    property_type = Column(String(100), nullable=True, comment="房屋类型")
    room_count = Column(Integer, nullable=True, comment="房间数")
    bathroom_count = Column(Integer, nullable=True, comment="卫生间数")
    area_sqm = Column(Float, nullable=True, comment="面积（平方米）")
    amenities = Column(JSON, nullable=True, comment="设施")
    available_from = Column(DateTime(timezone=True), nullable=True, comment="可入住日期")
    available_to = Column(DateTime(timezone=True), nullable=True, comment="可租到日期")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # 关系
    matches = relationship("Match", back_populates="listing")
    
    # 索引
    __table_args__ = (
        Index("ix_listings_landlord_id", "landlord_id"),
        Index("ix_listings_location", "location"),
        Index("ix_listings_price_per_month", "price_per_month"),
    )

class RentalRequest(Base):
    __tablename__ = "rental_requests"
    
    id = Column(Integer, primary_key=True)
    seeker_id = Column(String(255), nullable=False, comment="求租人标识")
    budget_min = Column(Float, nullable=False, comment="最低预算")
    budget_max = Column(Float, nullable=False, comment="最高预算")
    desired_location = Column(String(255), nullable=False, comment="期望位置")
    desired_property_type = Column(String(100), nullable=True, comment="期望房屋类型")
    min_room_count = Column(Integer, nullable=True, comment="最小房间数")
    min_bathroom_count = Column(Integer, nullable=True, comment="最小卫生间数")
    min_area_sqm = Column(Float, nullable=True, comment="最小面积")
    required_amenities = Column(JSON, nullable=True, comment="必需设施")
    move_in_date = Column(DateTime(timezone=True), nullable=True, comment="期望入住日期")
    move_out_date = Column(DateTime(timezone=True), nullable=True, comment="期望退租日期")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # 关系
    matches = relationship("Match", back_populates="rental_request")
    
    # 索引
    __table_args__ = (
        Index("ix_rental_requests_seeker_id", "seeker_id"),
        Index("ix_rental_requests_desired_location", "desired_location"),
        Index("ix_rental_requests_budget_min", "budget_min"),
        Index("ix_rental_requests_budget_max", "budget_max"),
    )

class Match(Base):
    __tablename__ = "matches"
    
    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    request_id = Column(Integer, ForeignKey("rental_requests.id"), nullable=False)
    match_score = Column(Float, nullable=False, comment="匹配分数（0-1）")
    matched_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    status = Column(String(50), nullable=False, server_default="pending", comment="状态：pending, accepted, rejected")
    
    # 关系
    listing = relationship("Listing", back_populates="matches")
    rental_request = relationship("RentalRequest", back_populates="matches")
    
    # 索引
    __table_args__ = (
        Index("ix_matches_listing_id", "listing_id"),
        Index("ix_matches_request_id", "request_id"),
        Index("ix_matches_status", "status"),
    )


class Document(Base):
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True)
    source_type = Column(String(50), nullable=False, comment="来源类型: listing, rental_request, knowledge")
    source_id = Column(Integer, nullable=True, comment="来源ID")
    content = Column(Text, nullable=False, comment="文档内容")
    doc_metadata = Column(JSON, nullable=True, comment="元数据")
    embedding = Column(JSON, nullable=True, comment="向量嵌入")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # 索引
    __table_args__ = (
        Index("ix_documents_source_type", "source_type"),
        Index("ix_documents_source_id", "source_id"),
    )