from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.exceptions import ConflictError, NotFoundError
from app.infrastructure.database.models import Agent, AuditLog, Customer, Wallet


class AccountService:
    def __init__(self, db: Session):
        self.db = db

    def register_customer(self, full_name: str, email: str, phone: str) -> Customer:
        if self.db.scalar(select(Customer).where((Customer.email == email) | (Customer.phone == phone))):
            raise ConflictError("A customer with this email or phone already exists")
        customer = Customer(full_name=full_name, email=email, phone=phone, verification_level="basic")
        self.db.add(customer)
        self.db.flush()
        self.db.add(Wallet(owner_type="customer", owner_id=customer.id))
        self.db.add(AuditLog(
            actor_type="customer", actor_id=customer.id, action="customer.registered",
            entity_type="customer", entity_id=str(customer.id), reason="Customer account created",
        ))
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def register_agent(self, full_name: str, email: str, phone: str) -> Agent:
        if self.db.scalar(select(Agent).where((Agent.email == email) | (Agent.phone == phone))):
            raise ConflictError("An agent with this email or phone already exists")
        agent = Agent(full_name=full_name, email=email, phone=phone)
        self.db.add(agent)
        self.db.flush()
        self.db.add(Wallet(owner_type="agent", owner_id=agent.id))
        self.db.add(AuditLog(
            actor_type="admin", actor_id=None, action="agent.registered", entity_type="agent",
            entity_id=str(agent.id), reason="Agent account created",
        ))
        self.db.commit()
        self.db.refresh(agent)
        return agent

    def get_customer(self, customer_id: int) -> Customer:
        customer = self.db.get(Customer, customer_id)
        if not customer:
            raise NotFoundError("Customer not found")
        return customer

    def upgrade_verification(self, customer_id: int) -> Customer:
        customer = self.get_customer(customer_id)
        if customer.verification_level == "verified":
            return customer
        customer.verification_level = "verified"
        self.db.add(AuditLog(
            actor_type="admin", actor_id=None, action="customer.verification_upgraded",
            entity_type="customer", entity_id=str(customer.id),
            reason="Customer verification level upgraded to verified",
        ))
        self.db.commit()
        self.db.refresh(customer)
        return customer
