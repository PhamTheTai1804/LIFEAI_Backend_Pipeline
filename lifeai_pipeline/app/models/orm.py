from sqlalchemy import Column, Integer, String, JSON, Float, ForeignKey, DateTime, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime

from .db import Base


class Run(Base):
    __tablename__ = "runs"
    id = Column(Integer, primary_key=True, index=True)
    status = Column(String, default="queued")  
    plan = Column(JSON)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    trace = relationship("TraceEntry", back_populates="run")
    molecules = relationship("Molecule", back_populates="run")


class Molecule(Base):
    __tablename__ = "molecules"
    __table_args__ = (UniqueConstraint("run_id", "canonical_smiles", name="uix_run_canonical"),)
    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("runs.id"))
    smiles = Column(String, index=True)
    canonical_smiles = Column(String)
    descriptors = Column(JSON)
    score = Column(Float)
    passed_filters = Column(Integer)
    violations = Column(Integer)

    run = relationship("Run", back_populates="molecules")


class TraceEntry(Base):
    __tablename__ = "trace"
    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("runs.id"))
    timestamp = Column(DateTime, default=datetime.utcnow)
    actor = Column(String)
    action = Column(String)
    data = Column(JSON)

    run = relationship("Run", back_populates="trace")
