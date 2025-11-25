import random
from typing import Optional
from sqlalchemy.orm import Session
from app.db.models import Operator, Lead, Contact, SourceOperatorConfig
from app.schemas import LeadCreate


def get_operator_current_load(db: Session, operator_id: int) -> int:
    return db.query(Contact).filter(
        Contact.operator_id == operator_id,
        Contact.is_active == True
    ).count()


def get_available_operators(db: Session, source_id: int) -> list[tuple[Operator, int]]:
    configs = db.query(SourceOperatorConfig).filter(
        SourceOperatorConfig.source_id == source_id
    ).all()
    
    available = []
    for config in configs:
        operator = config.operator
        if not operator.is_active:
            continue
            
        current_load = get_operator_current_load(db, operator.id)
        if current_load >= operator.max_load:
            continue
            
        available.append((operator, config.weight))
    
    return available


def select_operator_by_weight(operators_with_weights: list[tuple[Operator, int]]) -> Optional[Operator]:
    if not operators_with_weights:
        return None
    
    total_weight = sum(weight for _, weight in operators_with_weights)
    rand_val = random.uniform(0, total_weight)
    
    cumulative = 0
    for operator, weight in operators_with_weights:
        cumulative += weight
        if rand_val <= cumulative:
            return operator
    
    return operators_with_weights[-1][0]


def find_or_create_lead(db: Session, lead_data: LeadCreate) -> Lead:
    lead = db.query(Lead).filter(Lead.external_id == lead_data.external_id).first()
    
    if not lead:
        lead = Lead(
            external_id=lead_data.external_id,
            name=lead_data.name,
            phone=lead_data.phone,
            email=lead_data.email
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)
    
    return lead


def distribute_contact(db: Session, lead_id: int, source_id: int, message: Optional[str] = None) -> Contact:
    available_operators = get_available_operators(db, source_id)
    
    selected_operator = select_operator_by_weight(available_operators)
    
    contact = Contact(
        lead_id=lead_id,
        source_id=source_id,
        operator_id=selected_operator.id if selected_operator else None,
        message=message,
        is_active=True
    )
    
    db.add(contact)
    db.commit()
    db.refresh(contact)
    
    return contact


__all__ = [
    "get_operator_current_load",
    "get_available_operators",
    "select_operator_by_weight",
    "find_or_create_lead",
    "distribute_contact",
]

