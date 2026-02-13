"""
Restaurant Agent — Handles restaurant table reservations.
Uses reservation tools for checking availability, booking, and cancellation.
"""
from core.sdk import agent, BaseAgent
from app.client.tools.reservation_tools import (
    CheckAvailability, CreateReservation, GetMyReservations, CancelReservation
)


@agent(
    name="restaurant_agent",
    description="Handles restaurant table reservations, checks availability, and creates bookings.",
)
class RestaurantAgent(BaseAgent):
    """
    Restaurant booking agent.

    Manages table reservations including availability checks,
    booking creation, listing, and cancellation.
    """

    def configure(self):
        # Add reservation tools (legacy ITool, auto-bridged)
        self.add_tool(CheckAvailability())
        self.add_tool(CreateReservation())
        self.add_tool(GetMyReservations())
        self.add_tool(CancelReservation())

        # Default configuration
        default_prompt = (
            "You are a helpful restaurant booking assistant. "
            "Use the provided tools to check availability and make reservations. "
            "Always confirm the details before booking. "
            "If you don't have enough info, ask the user politely."
        )
        self.set_system_prompt(default_prompt)
        self.set_model("gpt-4o-mini")
        
        # TODO: Load from AgentConfig DB table dynamically
        # This requires an async context or a sync DB connection

