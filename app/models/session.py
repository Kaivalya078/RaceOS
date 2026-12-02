from sqlalchemy import JSON, Column, DateTime, Float, Integer, String, UniqueConstraint

from app.database import Base


class F1Session(Base):
    __tablename__ = "sessions"
    __table_args__ = (UniqueConstraint("year", "round_number", "session_type"),)

    session_id   = Column(Integer, primary_key=True, autoincrement=True)
    year         = Column(Integer, nullable=False)
    round_number = Column(Integer, nullable=False)
    event_name   = Column(String(100), nullable=False)
    location     = Column(String(100))
    country      = Column(String(100))
    session_type = Column(String(10), nullable=False)   # slug: fp1 fp2 fp3 sq sprint q race
    session_name = Column(String(50))
    session_date = Column(DateTime)
    rotation     = Column(Float)
    corners      = Column(JSON)   # [{"n": "6", "x": .., "y": .., "d": ..}]
