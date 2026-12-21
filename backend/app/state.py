"""Process-wide singletons (wired in main.lifespan)."""
from .agent import ConversationService
from .db import SessionLocal
from .intake import Intake
from .tms.ops import OperationManager
from .worker import Workers

ops = OperationManager(SessionLocal)
svc = ConversationService(SessionLocal, ops)
intake = Intake(SessionLocal, svc)
workers = Workers(SessionLocal, svc, ops, intake)
