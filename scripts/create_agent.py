#!/usr/bin/env python3
"""
Agent Scaffolding CLI — Generate new agent packages.

Usage:
    python scripts/create_agent.py --name "Travel" --description "Book flights and hotels"

Generates:
    app/client/agents/travel/
    ├── __init__.py
    ├── agent.py     # Agent with SDK boilerplate
    └── tools.py     # Empty toolset with example
"""
import argparse
import os
import sys
from pathlib import Path

# Resolve project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = PROJECT_ROOT / "app" / "client" / "agents"


def slugify(name: str) -> str:
    """Convert 'Travel Agent' → 'travel_agent'."""
    return name.lower().replace(" ", "_").replace("-", "_")


def class_name(name: str) -> str:
    """Convert 'travel_agent' or 'Travel' → 'TravelAgent'."""
    parts = name.replace("_", " ").replace("-", " ").title().split()
    result = "".join(parts)
    if not result.endswith("Agent"):
        result += "Agent"
    return result


# =============================================================================
# Templates
# =============================================================================

INIT_TEMPLATE = '''"""
{display_name} agent package.
"""
'''

AGENT_TEMPLATE = '''"""
{display_name} — {description}
"""
from core.sdk import agent, BaseAgent
# from .tools import MyCustomTool  # Uncomment when you add tools


@agent(
    name="{slug}",
    description="{description}",
)
class {cls_name}(BaseAgent):
    """
    {description}

    Override ``configure()`` to add tools and set the system prompt.
    """

    def configure(self):
        # Add your tools here:
        # self.add_tool(MyCustomTool())

        self.set_system_prompt(
            "You are a helpful assistant specialized in {display_name_lower}. "
            "Use your tools to help the user accomplish their goals."
        )

        # Optional: override the default model
        # self.set_model("gpt-4o")
'''

TOOLS_TEMPLATE = '''"""
Tools for the {display_name} agent.

Define your LangChain StructuredTool instances here.
Example:

    from langchain_core.tools import StructuredTool

    async def search_flights(origin: str, destination: str, date: str) -> str:
        \\"\\"\\"Search for available flights.\\"\\"\\"
        # Your implementation here
        return f"Found 3 flights from {{origin}} to {{destination}} on {{date}}"

    search_flights_tool = StructuredTool.from_function(
        func=None,
        coroutine=search_flights,
        name="search_flights",
        description="Search for available flights between two cities on a given date.",
    )
"""
'''


def create_agent(name: str, description: str) -> Path:
    """Create the agent package directory and files."""
    slug = slugify(name)
    cls = class_name(name)
    display_name = name.replace("_", " ").title()

    agent_dir = AGENTS_DIR / slug

    if agent_dir.exists():
        print(f"❌ Error: Directory already exists: {agent_dir}")
        sys.exit(1)

    # Create directories
    agent_dir.mkdir(parents=True, exist_ok=True)

    # Write files
    (agent_dir / "__init__.py").write_text(
        INIT_TEMPLATE.format(display_name=display_name),
        encoding="utf-8",
    )

    (agent_dir / "agent.py").write_text(
        AGENT_TEMPLATE.format(
            display_name=display_name,
            display_name_lower=display_name.lower(),
            description=description,
            slug=slug,
            cls_name=cls,
        ),
        encoding="utf-8",
    )

    (agent_dir / "tools.py").write_text(
        TOOLS_TEMPLATE.format(display_name=display_name),
        encoding="utf-8",
    )

    return agent_dir


def main():
    parser = argparse.ArgumentParser(
        description="Create a new agent package using the Agent SDK.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            '  python scripts/create_agent.py --name "Travel" --description "Book flights and hotels"\n'
            '  python scripts/create_agent.py --name "Support" --description "Handle customer support tickets"\n'
        ),
    )
    parser.add_argument(
        "--name",
        required=True,
        help='Agent name (e.g., "Travel", "Customer Support")',
    )
    parser.add_argument(
        "--description",
        required=True,
        help='Short description of what the agent does',
    )

    args = parser.parse_args()

    print(f"🚀 Creating agent: {args.name}")
    print(f"   Description: {args.description}")
    print()

    agent_dir = create_agent(args.name, args.description)

    print(f"✅ Agent created successfully!")
    print(f"   Directory: {agent_dir}")
    print(f"   Files:")
    for f in sorted(agent_dir.iterdir()):
        print(f"     - {f.name}")
    print()
    print(f"📝 Next steps:")
    print(f"   1. Edit {agent_dir / 'tools.py'} to define your tools")
    print(f"   2. Edit {agent_dir / 'agent.py'} to configure your agent")
    print(f"   3. Import your agent module in app/client/graph/__init__.py")
    print(f"      or use discover_agents() for auto-discovery")


if __name__ == "__main__":
    main()
