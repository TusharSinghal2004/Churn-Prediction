import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, ForeignKey, UniqueConstraint, Text
from sqlalchemy.orm import relationship
from .database import Base
from sqlalchemy.sql import func

class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    users = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    stores = relationship("Store", back_populates="tenant", cascade="all, delete-orphan")

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    tenant = relationship("Tenant", back_populates="users")

class Store(Base):
    __tablename__ = "stores"
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    platform = Column(String, nullable=False) # shopify, woocommerce, csv
    shop_domain = Column(String, nullable=False)
    status = Column(String, default="disconnected") # connected, syncing, error, disconnected
    encrypted_credentials = Column(String, nullable=True)
    encrypted_refresh_token = Column(String, nullable=True)
    token_expires_at = Column(DateTime(timezone=True), nullable=True)
    refresh_expires_at = Column(DateTime(timezone=True), nullable=True)
    token_type = Column(String, default="legacy")
    error_code = Column(String, nullable=True)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    is_demo = Column(Boolean, default=False)
    churn_window_override = Column(Integer, nullable=True)
    
    tenant = relationship("Tenant", back_populates="stores")
    orders = relationship("Order", back_populates="store", cascade="all, delete-orphan")
    customers = relationship("Customer", back_populates="store", cascade="all, delete-orphan")
    model_runs = relationship("ModelRun", back_populates="store", cascade="all, delete-orphan")
    sync_jobs = relationship("SyncJob", back_populates="store", cascade="all, delete-orphan")

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    external_order_id = Column(String, nullable=False)
    customer_id = Column(String, nullable=False)
    order_date = Column(DateTime(timezone=True), nullable=False)
    order_value = Column(Float, nullable=False)
    discount_amount = Column(Float, default=0.0)
    raw_json = Column(Text, nullable=True)
    
    __table_args__ = (UniqueConstraint('store_id', 'external_order_id', name='uix_store_order'),)
    store = relationship("Store", back_populates="orders")

class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    external_customer_id = Column(String, nullable=False)
    first_order_date = Column(DateTime(timezone=True), nullable=True)
    email_hash = Column(String, nullable=True)
    
    __table_args__ = (UniqueConstraint('store_id', 'external_customer_id', name='uix_store_customer'),)
    store = relationship("Store", back_populates="customers")

class ModelRun(Base):
    __tablename__ = "model_runs"
    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    trained_at = Column(DateTime(timezone=True), server_default=func.now())
    churn_window_days = Column(Integer, nullable=False)
    n_customers = Column(Integer, nullable=False)
    churn_rate = Column(Float, nullable=False)
    metrics_json = Column(Text, nullable=True)
    artifact_path = Column(String, nullable=True)
    is_active = Column(Boolean, default=False)
    
    store = relationship("Store", back_populates="model_runs")
    predictions = relationship("Prediction", back_populates="model_run", cascade="all, delete-orphan")

class Prediction(Base):
    __tablename__ = "predictions"
    id = Column(Integer, primary_key=True, index=True)
    model_run_id = Column(Integer, ForeignKey("model_runs.id"), nullable=False)
    customer_id = Column(String, nullable=False)
    churn_probability = Column(Float, nullable=False)
    predicted_clv = Column(Float, nullable=True)
    expected_next_order_date = Column(DateTime(timezone=True), nullable=True)
    top_features_json = Column(Text, nullable=True)
    recommendation = Column(String, nullable=True)
    is_holdout = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    model_run = relationship("ModelRun", back_populates="predictions")

class SyncJob(Base):
    __tablename__ = "sync_jobs"
    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    type = Column(String, nullable=False) # full, incremental
    status = Column(String, default="pending") # pending, processing, completed, failed
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    error = Column(Text, nullable=True)
    progress_pct = Column(Integer, default=0)
    
    store = relationship("Store", back_populates="sync_jobs")
