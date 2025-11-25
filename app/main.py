from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db import get_db, init_db, Operator, Lead, Source, Contact, SourceOperatorConfig
from app.schemas import (
    OperatorCreate, OperatorUpdate, OperatorResponse,
    LeadResponse, LeadWithContactsResponse,
    SourceCreate, SourceResponse,
    SourceOperatorConfigCreate, SourceOperatorConfigResponse,
    ContactCreate, ContactResponse, LeadCreate
)
from app.services import (
    find_or_create_lead, distribute_contact, get_operator_current_load
)

app = FastAPI(title="Mini-CRM Lead Distribution System")


@app.on_event("startup")
def on_startup():
    init_db()


@app.post("/operators", response_model=OperatorResponse, status_code=201)
def create_operator(operator: OperatorCreate, db: Session = Depends(get_db)):
    db_operator = Operator(**operator.model_dump())
    db.add(db_operator)
    db.commit()
    db.refresh(db_operator)
    
    response = OperatorResponse(
        id=db_operator.id,
        name=db_operator.name,
        is_active=db_operator.is_active,
        max_load=db_operator.max_load,
        current_load=get_operator_current_load(db, db_operator.id)
    )
    return response


@app.get("/operators", response_model=List[OperatorResponse])
def list_operators(db: Session = Depends(get_db)):
    operators = db.query(Operator).all()
    return [
        OperatorResponse(
            id=op.id,
            name=op.name,
            is_active=op.is_active,
            max_load=op.max_load,
            current_load=get_operator_current_load(db, op.id)
        ) for op in operators
    ]


@app.get("/operators/{operator_id}", response_model=OperatorResponse)
def get_operator(operator_id: int, db: Session = Depends(get_db)):
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator:
        raise HTTPException(status_code=404, detail="Operator not found")
    
    return OperatorResponse(
        id=operator.id,
        name=operator.name,
        is_active=operator.is_active,
        max_load=operator.max_load,
        current_load=get_operator_current_load(db, operator.id)
    )


@app.patch("/operators/{operator_id}", response_model=OperatorResponse)
def update_operator(operator_id: int, operator_update: OperatorUpdate, db: Session = Depends(get_db)):
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator:
        raise HTTPException(status_code=404, detail="Operator not found")
    
    update_data = operator_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(operator, field, value)
    
    db.commit()
    db.refresh(operator)
    
    return OperatorResponse(
        id=operator.id,
        name=operator.name,
        is_active=operator.is_active,
        max_load=operator.max_load,
        current_load=get_operator_current_load(db, operator.id)
    )


@app.post("/sources", response_model=SourceResponse, status_code=201)
def create_source(source: SourceCreate, db: Session = Depends(get_db)):
    existing = db.query(Source).filter(Source.name == source.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Source with this name already exists")
    
    db_source = Source(**source.model_dump())
    db.add(db_source)
    db.commit()
    db.refresh(db_source)
    return db_source


@app.get("/sources", response_model=List[SourceResponse])
def list_sources(db: Session = Depends(get_db)):
    return db.query(Source).all()


@app.get("/sources/{source_id}", response_model=SourceResponse)
def get_source(source_id: int, db: Session = Depends(get_db)):
    source = db.query(Source).filter(Source.id == source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    return source


@app.post("/source-operator-configs", response_model=SourceOperatorConfigResponse, status_code=201)
def create_source_operator_config(config: SourceOperatorConfigCreate, db: Session = Depends(get_db)):
    source = db.query(Source).filter(Source.id == config.source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    
    operator = db.query(Operator).filter(Operator.id == config.operator_id).first()
    if not operator:
        raise HTTPException(status_code=404, detail="Operator not found")
    
    existing = db.query(SourceOperatorConfig).filter(
        SourceOperatorConfig.source_id == config.source_id,
        SourceOperatorConfig.operator_id == config.operator_id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Configuration already exists")
    
    db_config = SourceOperatorConfig(**config.model_dump())
    db.add(db_config)
    db.commit()
    db.refresh(db_config)
    return db_config


@app.get("/source-operator-configs", response_model=List[SourceOperatorConfigResponse])
def list_source_operator_configs(
    source_id: Optional[int] = None,
    operator_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    query = db.query(SourceOperatorConfig)
    
    if source_id:
        query = query.filter(SourceOperatorConfig.source_id == source_id)
    if operator_id:
        query = query.filter(SourceOperatorConfig.operator_id == operator_id)
    
    return query.all()


@app.post("/contacts", response_model=ContactResponse, status_code=201)
def create_contact(contact_data: ContactCreate, db: Session = Depends(get_db)):
    source = db.query(Source).filter(Source.id == contact_data.source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    
    lead_create = LeadCreate(
        external_id=contact_data.lead_external_id,
        name=contact_data.lead_name,
        phone=contact_data.lead_phone,
        email=contact_data.lead_email
    )
    
    lead = find_or_create_lead(db, lead_create)
    
    contact = distribute_contact(db, lead.id, contact_data.source_id, contact_data.message)
    
    response = ContactResponse(
        id=contact.id,
        lead_id=contact.lead_id,
        source_id=contact.source_id,
        operator_id=contact.operator_id,
        message=contact.message,
        is_active=contact.is_active,
        created_at=contact.created_at,
        operator_name=contact.operator.name if contact.operator else None
    )
    
    return response


@app.get("/contacts", response_model=List[ContactResponse])
def list_contacts(
    lead_id: Optional[int] = None,
    source_id: Optional[int] = None,
    operator_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Contact)
    
    if lead_id:
        query = query.filter(Contact.lead_id == lead_id)
    if source_id:
        query = query.filter(Contact.source_id == source_id)
    if operator_id:
        query = query.filter(Contact.operator_id == operator_id)
    
    contacts = query.all()
    
    return [
        ContactResponse(
            id=c.id,
            lead_id=c.lead_id,
            source_id=c.source_id,
            operator_id=c.operator_id,
            message=c.message,
            is_active=c.is_active,
            created_at=c.created_at,
            operator_name=c.operator.name if c.operator else None
        ) for c in contacts
    ]


@app.get("/leads", response_model=List[LeadResponse])
def list_leads(db: Session = Depends(get_db)):
    return db.query(Lead).all()


@app.get("/leads/{lead_id}", response_model=LeadWithContactsResponse)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    
    contacts = [
        ContactResponse(
            id=c.id,
            lead_id=c.lead_id,
            source_id=c.source_id,
            operator_id=c.operator_id,
            message=c.message,
            is_active=c.is_active,
            created_at=c.created_at,
            operator_name=c.operator.name if c.operator else None
        ) for c in lead.contacts
    ]
    
    return LeadWithContactsResponse(
        id=lead.id,
        external_id=lead.external_id,
        name=lead.name,
        phone=lead.phone,
        email=lead.email,
        created_at=lead.created_at,
        contacts=contacts
    )


@app.get("/stats/distribution")
def get_distribution_stats(db: Session = Depends(get_db)):
    operators = db.query(Operator).all()
    sources = db.query(Source).all()
    
    stats = {
        "operators": [],
        "sources": []
    }
    
    for operator in operators:
        active_contacts = db.query(Contact).filter(
            Contact.operator_id == operator.id,
            Contact.is_active == True
        ).count()
        
        total_contacts = db.query(Contact).filter(
            Contact.operator_id == operator.id
        ).count()
        
        stats["operators"].append({
            "id": operator.id,
            "name": operator.name,
            "is_active": operator.is_active,
            "max_load": operator.max_load,
            "current_load": active_contacts,
            "total_contacts": total_contacts
        })
    
    for source in sources:
        contact_count = db.query(Contact).filter(
            Contact.source_id == source.id
        ).count()
        
        stats["sources"].append({
            "id": source.id,
            "name": source.name,
            "total_contacts": contact_count
        })
    
    return stats

