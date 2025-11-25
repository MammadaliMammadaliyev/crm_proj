import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.database import Base
from app.db.models import Operator, Source, SourceOperatorConfig, Lead, Contact
from app.services import (
    get_operator_current_load,
    get_available_operators,
    select_operator_by_weight,
    find_or_create_lead,
    distribute_contact
)
from app.schemas import LeadCreate


SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    yield db
    db.close()
    Base.metadata.drop_all(bind=engine)


def test_operator_load_calculation(db):
    operator = Operator(name="Test Op", is_active=True, max_load=5)
    db.add(operator)
    db.commit()
    db.refresh(operator)
    
    assert get_operator_current_load(db, operator.id) == 0
    
    lead = Lead(external_id="test_lead", name="Test")
    source = Source(name="Test Source")
    db.add(lead)
    db.add(source)
    db.commit()
    
    contact1 = Contact(lead_id=lead.id, source_id=source.id, operator_id=operator.id, is_active=True)
    db.add(contact1)
    db.commit()
    
    assert get_operator_current_load(db, operator.id) == 1
    
    contact2 = Contact(lead_id=lead.id, source_id=source.id, operator_id=operator.id, is_active=False)
    db.add(contact2)
    db.commit()
    
    assert get_operator_current_load(db, operator.id) == 1


def test_available_operators_filters_inactive(db):
    source = Source(name="Test Source")
    db.add(source)
    db.commit()
    
    op1 = Operator(name="Active Op", is_active=True, max_load=5)
    op2 = Operator(name="Inactive Op", is_active=False, max_load=5)
    db.add_all([op1, op2])
    db.commit()
    
    config1 = SourceOperatorConfig(source_id=source.id, operator_id=op1.id, weight=10)
    config2 = SourceOperatorConfig(source_id=source.id, operator_id=op2.id, weight=20)
    db.add_all([config1, config2])
    db.commit()
    
    available = get_available_operators(db, source.id)
    
    assert len(available) == 1
    assert available[0][0].id == op1.id


def test_available_operators_filters_by_load(db):
    source = Source(name="Test Source")
    lead = Lead(external_id="test_lead", name="Test")
    db.add_all([source, lead])
    db.commit()
    
    op1 = Operator(name="Op1", is_active=True, max_load=1)
    op2 = Operator(name="Op2", is_active=True, max_load=5)
    db.add_all([op1, op2])
    db.commit()
    
    contact = Contact(lead_id=lead.id, source_id=source.id, operator_id=op1.id, is_active=True)
    db.add(contact)
    db.commit()
    
    config1 = SourceOperatorConfig(source_id=source.id, operator_id=op1.id, weight=10)
    config2 = SourceOperatorConfig(source_id=source.id, operator_id=op2.id, weight=20)
    db.add_all([config1, config2])
    db.commit()
    
    available = get_available_operators(db, source.id)
    
    assert len(available) == 1
    assert available[0][0].id == op2.id


def test_weighted_selection(db):
    op1 = Operator(name="Op1", is_active=True, max_load=100)
    op2 = Operator(name="Op2", is_active=True, max_load=100)
    db.add_all([op1, op2])
    db.commit()
    
    operators_weights = [(op1, 10), (op2, 90)]
    
    selections = {"op1": 0, "op2": 0}
    
    for _ in range(100):
        selected = select_operator_by_weight(operators_weights)
        assert selected is not None
        if selected.id == op1.id:
            selections["op1"] += 1
        else:
            selections["op2"] += 1
    
    assert selections["op1"] < 30
    assert selections["op2"] > 70


def test_find_or_create_lead(db):
    lead_data = LeadCreate(external_id="test123", name="John Doe", phone="+123456")
    
    lead1 = find_or_create_lead(db, lead_data)
    assert lead1.external_id == "test123"
    assert lead1.name == "John Doe"
    
    lead2 = find_or_create_lead(db, lead_data)
    assert lead1.id == lead2.id
    
    count = db.query(Lead).filter(Lead.external_id == "test123").count()
    assert count == 1


def test_distribute_contact(db):
    source = Source(name="Test Source")
    db.add(source)
    db.commit()
    
    operator = Operator(name="Test Op", is_active=True, max_load=5)
    db.add(operator)
    db.commit()
    
    config = SourceOperatorConfig(source_id=source.id, operator_id=operator.id, weight=100)
    db.add(config)
    db.commit()
    
    lead = Lead(external_id="lead1", name="Test Lead")
    db.add(lead)
    db.commit()
    
    contact = distribute_contact(db, lead.id, source.id, "Test message")
    
    assert contact.lead_id == lead.id
    assert contact.source_id == source.id
    assert contact.operator_id == operator.id
    assert contact.message == "Test message"
    assert contact.is_active is True


def test_distribute_contact_no_operators(db):
    source = Source(name="Test Source")
    db.add(source)
    db.commit()
    
    lead = Lead(external_id="lead1", name="Test Lead")
    db.add(lead)
    db.commit()
    
    contact = distribute_contact(db, lead.id, source.id, "Test message")
    
    assert contact.operator_id is None

