import logging
import os
from datetime import datetime, timezone

from azure.identity import DefaultAzureCredential
from azure.mgmt.network import NetworkManagementClient

from app.models import CreateVNetRequest, VNetRecord

logger = logging.getLogger(__name__)


class VNetService:
    """Wraps the Azure Network Management SDK for VNet operations."""

    def __init__(self) -> None:
        self.subscription_id = os.environ["AZURE_SUBSCRIPTION_ID"]
        self.resource_group = os.environ["AZURE_RESOURCE_GROUP"]
        self._client = NetworkManagementClient(
            credential=DefaultAzureCredential(),
            subscription_id=self.subscription_id,
        )
        logger.info(
            "VNetService ready (subscription=%s, resource_group=%s).",
            self.subscription_id,
            self.resource_group,
        )

    def create_vnet(self, payload: CreateVNetRequest) -> VNetRecord:
        """Create-or-update a VNet and block until provisioning completes."""
        vnet_params = {
            "location": payload.location,
            "address_space": {"address_prefixes": [payload.address_prefix]},
            "subnets": [
                {"name": s.name, "address_prefix": s.address_prefix}
                for s in payload.subnets
            ],
        }
        logger.debug(
            "Submitting VNet '%s' to Azure (subnets=%d).",
            payload.vnet_name, len(payload.subnets),
        )
        poller = self._client.virtual_networks.begin_create_or_update(
            resource_group_name=self.resource_group,
            virtual_network_name=payload.vnet_name,
            parameters=vnet_params,
        )
        result = poller.result()
        logger.debug(
            "VNet '%s' provisioning state: %s.", result.name, result.provisioning_state
        )

        return VNetRecord(
            vnet_name=result.name,
            resource_group=self.resource_group,
            location=result.location,
            address_prefix=payload.address_prefix,
            azure_resource_id=result.id,
            provisioning_state=result.provisioning_state,
            subnets=[
                {"name": s.name, "address_prefix": s.address_prefix, "id": s.id}
                for s in (result.subnets or [])
            ],
            created_at=datetime.now(timezone.utc).isoformat(),
        )
