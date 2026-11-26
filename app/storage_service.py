import json
import logging
import os

from azure.core.exceptions import ResourceNotFoundError
from azure.data.tables import TableServiceClient
from azure.identity import DefaultAzureCredential

from app.models import VNetRecord

logger = logging.getLogger(__name__)


class StorageService:
    """Persists and retrieves VNet records using Azure Table Storage."""

    def __init__(self) -> None:
        account_name = os.environ["AZURE_STORAGE_ACCOUNT"]
        self._table_name = os.environ.get("AZURE_TABLE_NAME", "VNetRecords")
        endpoint = f"https://{account_name}.table.core.windows.net"

        service_client = TableServiceClient(
            endpoint=endpoint,
            credential=DefaultAzureCredential(),
        )
        # Creates the table on first run
        self.table = service_client.create_table_if_not_exists(self._table_name)
        logger.info(
            "StorageService ready (table=%s, endpoint=%s).",
            self._table_name, endpoint,
        )

    def save_record(self, record: VNetRecord) -> None:
        """Upsert a VNet record.  PartitionKey=resource_group, RowKey=vnet_name."""
        entity = {
            "PartitionKey": record.resource_group,
            "RowKey": record.vnet_name,
            "location": record.location,
            "address_prefix": record.address_prefix,
            "azure_resource_id": record.azure_resource_id or "",
            "provisioning_state": record.provisioning_state,
            # Subnets is a list[dict]; Table Storage only stores scalar values,
            # so we serialise to JSON and deserialise on the way back out.
            "subnets_json": json.dumps(record.subnets),
            "created_at": record.created_at,
            "error": record.error or "",
        }
        self.table.upsert_entity(entity)
        logger.debug(
            "Saved record: partition='%s', row='%s'.",
            record.resource_group, record.vnet_name,
        )

    def list_records(self) -> list[VNetRecord]:
        records = [self._to_record(e) for e in self.table.list_entities()]
        logger.debug("Fetched %d record(s) from table '%s'.", len(records), self._table_name)
        return records

    def get_record(self, resource_group: str, vnet_name: str) -> VNetRecord | None:
        try:
            entity = self.table.get_entity(
                partition_key=resource_group, row_key=vnet_name
            )
            return self._to_record(entity)
        except ResourceNotFoundError:
            logger.debug(
                "No record for VNet '%s' in resource group '%s'.",
                vnet_name, resource_group,
            )
            return None

    @staticmethod
    def _to_record(entity: dict) -> VNetRecord:
        return VNetRecord(
            vnet_name=entity["RowKey"],
            resource_group=entity["PartitionKey"],
            location=entity["location"],
            address_prefix=entity["address_prefix"],
            azure_resource_id=entity.get("azure_resource_id") or None,
            provisioning_state=entity["provisioning_state"],
            subnets=json.loads(entity["subnets_json"]),
            created_at=entity["created_at"],
            error=entity.get("error") or None,
        )
