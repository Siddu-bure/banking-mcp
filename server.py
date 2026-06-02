"""Self-contained Banking MCP server (5 tables, 5 tools) — runs in SSE mode on :8080/sse."""
import os, json, uuid
from datetime import date
from sqlalchemy import create_engine, select, String, Numeric, Date, ForeignKey
from sqlalchemy.orm import (DeclarativeBase, Mapped, mapped_column,
                            relationship, sessionmaker, Session)
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

# ── DB connection ────────────────────────────────────────────────────
DATABASE_URL = os.getenv("MCP_DATABASE_URL", "sqlite:///banking.db")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
def get_session() -> Session:
    return SessionLocal()

# ── Tables (5) ───────────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass

class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    customer_number: Mapped[str] = mapped_column(String(20), unique=True)
    full_name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255))
    segment: Mapped[str] = mapped_column(String(20), default="retail")
    kyc_status: Mapped[str] = mapped_column(String(20), default="verified")
    accounts = relationship("BankAccount", back_populates="customer")
    loans = relationship("Loan", back_populates="customer")
    cards = relationship("Card", back_populates="customer")

class BankAccount(Base):
    __tablename__ = "bank_accounts"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    account_number: Mapped[str] = mapped_column(String(50), unique=True)
    customer_id: Mapped[str] = mapped_column(String, ForeignKey("customers.id"))
    account_type: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="active")
    balance: Mapped[float] = mapped_column(Numeric(18, 2), default=0)
    opened_date: Mapped[date] = mapped_column(Date)
    customer = relationship("Customer", back_populates="accounts")
    transactions = relationship("Transaction", back_populates="account")

class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    account_id: Mapped[str] = mapped_column(String, ForeignKey("bank_accounts.id"))
    txn_date: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(255))
    txn_type: Mapped[str] = mapped_column(String(10))
    amount: Mapped[float] = mapped_column(Numeric(18, 2))
    balance_after: Mapped[float] = mapped_column(Numeric(18, 2))
    account = relationship("BankAccount", back_populates="transactions")

class Loan(Base):
    __tablename__ = "loans"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    loan_number: Mapped[str] = mapped_column(String(50), unique=True)
    customer_id: Mapped[str] = mapped_column(String, ForeignKey("customers.id"))
    loan_type: Mapped[str] = mapped_column(String(30))
    principal: Mapped[float] = mapped_column(Numeric(18, 2))
    outstanding: Mapped[float] = mapped_column(Numeric(18, 2))
    emi: Mapped[float] = mapped_column(Numeric(18, 2))
    status: Mapped[str] = mapped_column(String(20), default="active")
    customer = relationship("Customer", back_populates="loans")

class Card(Base):
    __tablename__ = "cards"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    card_number_masked: Mapped[str] = mapped_column(String(25), unique=True)
    customer_id: Mapped[str] = mapped_column(String, ForeignKey("customers.id"))
    card_type: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default="active")
    credit_limit: Mapped[float] = mapped_column(Numeric(18, 2), default=0)
    customer = relationship("Customer", back_populates="cards")

Base.metadata.create_all(engine)

# ── Seed demo data (idempotent) ──────────────────────────────────────
def _uid():
    return str(uuid.uuid4())

def seed():
    s = get_session()
    try:
        if s.scalar(select(Customer).where(Customer.full_name == "Amit Sharma")):
            return
        c1, c2, c3 = _uid(), _uid(), _uid()
        s.add_all([
            Customer(id=c1, customer_number="CUST-1001", full_name="Amit Sharma",  email="amit@example.com",   segment="HNI",    kyc_status="verified"),
            Customer(id=c2, customer_number="CUST-1002", full_name="Priya Nair",    email="priya@example.com",  segment="retail", kyc_status="verified"),
            Customer(id=c3, customer_number="CUST-1003", full_name="Suresh Patil",  email="suresh@example.com", segment="NRI",    kyc_status="pending"),
        ])
        a1, a2, a3, a4 = _uid(), _uid(), _uid(), _uid()
        s.add_all([
            BankAccount(id=a1, account_number="ACC-2022-0001", customer_id=c1, account_type="savings", status="active", balance=250000.00, opened_date=date(2022,1,15)),
            BankAccount(id=a2, account_number="ACC-2023-0002", customer_id=c1, account_type="current", status="active", balance=80000.00,  opened_date=date(2023,6,10)),
            BankAccount(id=a3, account_number="ACC-2021-0003", customer_id=c2, account_type="salary",  status="active", balance=84000.00,  opened_date=date(2021,3,1)),
            BankAccount(id=a4, account_number="ACC-2018-0014", customer_id=c3, account_type="savings", status="active", balance=512000.00, opened_date=date(2018,11,20)),
        ])
        s.add_all([
            Transaction(id=_uid(), account_id=a1, txn_date=date(2026,4,2), description="Salary credit",       txn_type="credit", amount=120000.00, balance_after=250000.00),
            Transaction(id=_uid(), account_id=a1, txn_date=date(2026,4,5), description="Rent payment",        txn_type="debit",  amount=35000.00,  balance_after=215000.00),
            Transaction(id=_uid(), account_id=a1, txn_date=date(2026,4,9), description="UPI - groceries",     txn_type="debit",  amount=4200.00,   balance_after=210800.00),
            Transaction(id=_uid(), account_id=a3, txn_date=date(2026,4,1), description="Salary credit",       txn_type="credit", amount=84000.00,  balance_after=84000.00),
            Transaction(id=_uid(), account_id=a3, txn_date=date(2026,4,7), description="EMI - personal loan", txn_type="debit",  amount=9500.00,   balance_after=74500.00),
            Transaction(id=_uid(), account_id=a4, txn_date=date(2026,4,4), description="Inward remittance",   txn_type="credit", amount=200000.00, balance_after=512000.00),
        ])
        s.add_all([
            Loan(id=_uid(), loan_number="LOAN-2022-0001", customer_id=c1, loan_type="home",     principal=5000000.00, outstanding=3200000.00, emi=42000.00, status="active"),
            Loan(id=_uid(), loan_number="LOAN-2023-0002", customer_id=c2, loan_type="personal", principal=300000.00,  outstanding=180000.00,  emi=9500.00,  status="active"),
        ])
        s.add_all([
            Card(id=_uid(), card_number_masked="XXXX-XXXX-XXXX-1234", customer_id=c1, card_type="credit", status="active",  credit_limit=500000.00),
            Card(id=_uid(), card_number_masked="XXXX-XXXX-XXXX-5678", customer_id=c2, card_type="debit",  status="active",  credit_limit=0.00),
            Card(id=_uid(), card_number_masked="XXXX-XXXX-XXXX-3456", customer_id=c3, card_type="credit", status="blocked", credit_limit=800000.00),
        ])
        s.commit()
    finally:
        s.close()

# ── Tool functions ───────────────────────────────────────────────────
def _find_customer(s, customer_name=None, customer_id=None):
    if customer_id:
        return s.get(Customer, customer_id)
    if customer_name:
        return s.scalar(select(Customer).where(Customer.full_name.ilike(f"%{customer_name}%")))
    return None

def get_customer_accounts(customer_name=None, customer_id=None) -> dict:
    s = get_session()
    try:
        c = _find_customer(s, customer_name, customer_id)
        if not c:
            return {"error": f"Customer not found: {customer_name or customer_id}"}
        accts = s.scalars(select(BankAccount).where(BankAccount.customer_id == c.id)).all()
        return {"customer": c.full_name, "kyc_status": c.kyc_status,
                "accounts": [{"account_number": a.account_number, "account_type": a.account_type,
                              "status": a.status, "balance": float(a.balance)} for a in accts]}
    finally:
        s.close()

def get_account_transactions(account_number, limit=10) -> dict:
    s = get_session()
    try:
        acc = s.scalar(select(BankAccount).where(BankAccount.account_number == account_number))
        if not acc:
            return {"error": f"Account not found: {account_number}"}
        txns = s.scalars(select(Transaction).where(Transaction.account_id == acc.id)
                         .order_by(Transaction.txn_date.desc()).limit(limit)).all()
        return {"account_number": account_number,
                "transactions": [{"date": str(t.txn_date), "description": t.description,
                                  "type": t.txn_type, "amount": float(t.amount)} for t in txns]}
    finally:
        s.close()

def get_customer_loans(customer_name=None, customer_id=None) -> dict:
    s = get_session()
    try:
        c = _find_customer(s, customer_name, customer_id)
        if not c:
            return {"error": f"Customer not found: {customer_name or customer_id}"}
        loans = s.scalars(select(Loan).where(Loan.customer_id == c.id)).all()
        return {"customer": c.full_name,
                "loans": [{"loan_number": l.loan_number, "type": l.loan_type, "status": l.status,
                           "outstanding": float(l.outstanding), "emi": float(l.emi)} for l in loans]}
    finally:
        s.close()

def get_customer_cards(customer_name=None, customer_id=None) -> dict:
    s = get_session()
    try:
        c = _find_customer(s, customer_name, customer_id)
        if not c:
            return {"error": f"Customer not found: {customer_name or customer_id}"}
        cards = s.scalars(select(Card).where(Card.customer_id == c.id)).all()
        return {"customer": c.full_name,
                "cards": [{"card": cd.card_number_masked, "type": cd.card_type,
                           "status": cd.status, "credit_limit": float(cd.credit_limit)} for cd in cards]}
    finally:
        s.close()

def get_customer_360(customer_name=None, customer_id=None) -> dict:
    accounts = get_customer_accounts(customer_name, customer_id)
    if "error" in accounts:
        return accounts
    return {"customer": accounts["customer"], "kyc_status": accounts["kyc_status"],
            "accounts": accounts["accounts"],
            "loans": get_customer_loans(customer_name, customer_id)["loans"],
            "cards": get_customer_cards(customer_name, customer_id)["cards"]}

# ── MCP server (SSE on 0.0.0.0:8080) ─────────────────────────────────
# Allowed Host headers — defaults to localhost; override with MCP_ALLOWED_HOSTS (comma-separated)
# e.g. MCP_ALLOWED_HOSTS="banking.internal:8080,10.0.0.5:8080" for non-local deployments.
_allowed = os.getenv("MCP_ALLOWED_HOSTS", "localhost:8080,127.0.0.1:8080").split(",")

mcp = FastMCP(
    "Banking Server",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", 8080)),
    instructions="AI-powered core banking backend — accounts, transactions, loans, cards.",
    transport_security=TransportSecuritySettings(
        # NOTE: this mcp version has no bare "*" allow-all. Use exact hosts or a
        # ":*" port wildcard (e.g. "localhost:*"). For local testing we just
        # disable DNS-rebinding protection; re-enable + list hosts in production.
        allowed_hosts=["localhost:*", "127.0.0.1:*"],
        enable_dns_rebinding_protection=False,
    ),
)

@mcp.tool()
def tool_get_customer_accounts(customer_name: str = None, customer_id: str = None) -> str:
    """List all bank accounts for a customer with balances and status."""
    return json.dumps(get_customer_accounts(customer_name, customer_id), default=str)

@mcp.tool()
def tool_get_account_transactions(account_number: str, limit: int = 10) -> str:
    """List recent transactions for an account. Example: ACC-2022-0001"""
    return json.dumps(get_account_transactions(account_number, limit), default=str)

@mcp.tool()
def tool_get_customer_loans(customer_name: str = None, customer_id: str = None) -> str:
    """List all loans for a customer with EMI and outstanding amounts."""
    return json.dumps(get_customer_loans(customer_name, customer_id), default=str)

@mcp.tool()
def tool_get_customer_cards(customer_name: str = None, customer_id: str = None) -> str:
    """List all debit and credit cards for a customer with status."""
    return json.dumps(get_customer_cards(customer_name, customer_id), default=str)

@mcp.tool()
def tool_get_customer_360(customer_name: str = None, customer_id: str = None) -> str:
    """Full 360 overview — accounts, loans, and cards in one call."""
    return json.dumps(get_customer_360(customer_name, customer_id), default=str)

if __name__ == "__main__":
    seed()
    mcp.run(transport="sse")
