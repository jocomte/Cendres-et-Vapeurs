# Importer tous les modèles ici : Alembic en a besoin pour générer les migrations.
from app.models.user import AccessLog, OtpCode, User
from app.models.shop import Order, OrderItem, Product, ProductVote, PromoCode
from app.models.colony import ActivityLog, CalendarEvent, ChatMessage, ContactMessage, ShiftNote

__all__ = ["AccessLog", "OtpCode", "User", "Order", "OrderItem", "Product", "ProductVote", "PromoCode",
           "ActivityLog", "CalendarEvent", "ChatMessage", "ContactMessage", "ShiftNote"]
