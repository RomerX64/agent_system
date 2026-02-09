"""
Agent auto-discovery — Scans directories for agent modules and imports them.

The @agent decorator handles registration upon import, so this module
only needs to ensure the modules are loaded.
"""
import importlib
import logging
import os
import sys
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)


def discover_agents(
    base_path: str,
    module_prefix: str = "app.client.agents",
    filename: str = "agent.py",
) -> List[str]:
    """
    Discover and import agent modules from a directory tree.

    Scans ``base_path`` recursively for files named ``filename`` (default: agent.py)
    and imports them. The @agent decorator on each class handles registration.

    Args:
        base_path: Absolute path to the agents directory.
        module_prefix: Python module prefix for the base_path.
        filename: Filename pattern to look for (default: "agent.py").

    Returns:
        List of imported module names.
    """
    base = Path(base_path)
    if not base.exists():
        logger.warning(f"Agent discovery path does not exist: {base_path}")
        return []

    imported = []

    for root, dirs, files in os.walk(base):
        # Skip __pycache__ directories
        dirs[:] = [d for d in dirs if d != "__pycache__"]

        if filename in files:
            # Convert file path to module name
            rel_path = Path(root).relative_to(base)
            parts = list(rel_path.parts)
            module_name = f"{module_prefix}.{'.'.join(parts)}.{filename[:-3]}" if parts and parts != ['.'] else f"{module_prefix}.{filename[:-3]}"

            try:
                importlib.import_module(module_name)
                imported.append(module_name)
                logger.info(f"📦 Discovered agent module: {module_name}")
            except Exception as e:
                logger.error(f"❌ Failed to import agent module {module_name}: {e}")

    logger.info(f"Agent discovery complete: {len(imported)} module(s) loaded from {base_path}")
    return imported


def discover_legacy_agents(
    graph_path: str = "app.client.graph",
) -> List[str]:
    """
    Import legacy agent modules from app/client/graph/.

    This maintains backward compatibility with agents that use
    the old pattern (manual AgentRegistry.register at module level).

    Args:
        graph_path: Python module path to import from.

    Returns:
        List of imported module names.
    """
    imported = []

    try:
        importlib.import_module(graph_path)
        imported.append(graph_path)
        logger.info(f"📦 Loaded legacy agents from: {graph_path}")
    except Exception as e:
        logger.error(f"❌ Failed to import legacy agents from {graph_path}: {e}")

    return imported
