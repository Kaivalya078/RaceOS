from sqlalchemy import Column, Float, ForeignKey, Integer, String

from app.database import Base


class Result(Base):
    __tablename__ = "results"

    result_id           = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("sessions.session_id", ondelete="CASCADE"), nullable=False)
    driver_id           = Column(String(10), nullable=False)
    full_name           = Column(String(100))
    team                = Column(String(100))
    team_color          = Column(String(7))
    position            = Column(Integer)
    classified_position = Column(String(10))
    grid                = Column(Integer)
    status              = Column(String(50))
    points              = Column(Float)
    time_s              = Column(Float)
    q1_s                = Column(Float)
    q2_s                = Column(Float)
    q3_s                = Column(Float)
