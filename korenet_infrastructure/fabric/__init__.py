"""Fabric data access layer client.

Every module reaches the database through Fabric. Nothing here opens its own
database connection.
"""

from korenet_infrastructure.fabric.client import (
    FabricClientError,
    FabricDataClient,
    FabricUnavailable,
    fabric_client,
)

__all__ = [
    "FabricClientError",
    "FabricDataClient",
    "FabricUnavailable",
    "fabric_client",
]
