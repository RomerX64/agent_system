"""
Purchase Agent — Handles product queries and order management.
Uses the Agent SDK with @agent decorator.
"""
from core.sdk import agent, BaseAgent
from app.client.tools.product_tools import (
    SearchProducts,
    GetProductDetails,
    CheckStock,
    CreateOrder,
)


@agent(
    name="purchase_agent",
    description=(
        "Handles product browsing, search, stock checking, and order creation. "
        "Can find products, show details, check availability, and place orders."
    ),
)
class PurchaseAgent(BaseAgent):
    """Purchase and product management agent."""

    def configure(self):
        self.add_tool(SearchProducts())
        self.add_tool(GetProductDetails())
        self.add_tool(CheckStock())
        self.add_tool(CreateOrder())

        self.set_system_prompt(
            "You are a helpful shopping assistant. "
            "Help customers find products, check availability, and place orders. "
            "Always confirm the order details with the customer before creating it. "
            "When searching for products, use natural language descriptions. "
            "Show prices clearly and check stock before confirming orders."
        )
