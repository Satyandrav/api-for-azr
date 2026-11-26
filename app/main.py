import logging
from datetime import datetime, timezone

from azure.core.exceptions import HttpResponseError
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, status

from app.dependencies import get_storage_service, get_vnet_service, lifespan
from app.models import CreateVNetRequest, VNetRecord
from app.storage_service import StorageService
from app.vnet_service import VNetService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Azure VNet Provisioning API",
    version="1.0.0",
    description=(
        "Provision Azure VNets with subnets via the Azure SDK and "
        "persist the results in Azure Table Storage."
    ),
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Background task
# ---------------------------------------------------------------------------

def _provision_vnet_task(
    payload: CreateVNetRequest,
    initial_record: VNetRecord,
    vnet_svc: VNetService,
    storage_svc: StorageService,
) -> None:
    """Run Azure VNet provisioning in the background and update Table Storage."""
    try:
        record = vnet_svc.create_vnet(payload)
        record.created_at = initial_record.created_at
        storage_svc.save_record(record)
        logger.info(
            "VNet '%s' provisioned. Resource ID: %s",
            record.vnet_name,
            record.azure_resource_id,
        )
    except HttpResponseError as exc:
        logger.error(
            "Azure API error creating VNet '%s': [%s] %s",
            payload.vnet_name,
            exc.status_code,
            exc.message,
        )
        initial_record.provisioning_state = "Failed"
        initial_record.error = exc.message or str(exc)
        storage_svc.save_record(initial_record)
    except Exception as exc:
        logger.exception("Unexpected error creating VNet '%s'.", payload.vnet_name)
        initial_record.provisioning_state = "Failed"
        initial_record.error = str(exc)
        storage_svc.save_record(initial_record)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.post(
    "/vnets",
    response_model=VNetRecord,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["vnets"],
    summary="Start VNet provisioning (async)",
)
def create_vnet(
    payload: CreateVNetRequest,
    background_tasks: BackgroundTasks,
    vnet_svc: VNetService = Depends(get_vnet_service),
    storage_svc: StorageService = Depends(get_storage_service),
) -> VNetRecord:
    """Accept a VNet request, queue provisioning in the background, and return 202."""
    logger.info("Requested VNet '%s' in '%s'.", payload.vnet_name, payload.location)

    initial_record = VNetRecord(
        vnet_name=payload.vnet_name,
        resource_group=vnet_svc.resource_group,
        location=payload.location,
        address_prefix=payload.address_prefix,
        azure_resource_id=None,
        provisioning_state="Provisioning",
        subnets=[
            {"name": s.name, "address_prefix": s.address_prefix}
            for s in payload.subnets
        ],
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    storage_svc.save_record(initial_record)

    background_tasks.add_task(
        _provision_vnet_task,
        payload,
        initial_record,
        vnet_svc,
        storage_svc,
    )
    return initial_record


@app.get(
    "/vnets",
    response_model=list[VNetRecord],
    tags=["vnets"],
    summary="List all provisioned VNets",
)
def list_vnets(
    storage_svc: StorageService = Depends(get_storage_service),
) -> list[VNetRecord]:
    """Return all VNet records stored in Azure Table Storage."""
    logger.info("Listing all VNet records.")
    return storage_svc.list_records()


@app.get(
    "/vnets/{vnet_name}",
    response_model=VNetRecord,
    tags=["vnets"],
    summary="Get a single VNet by name",
)
def get_vnet(
    vnet_name: str,
    vnet_svc: VNetService = Depends(get_vnet_service),
    storage_svc: StorageService = Depends(get_storage_service),
) -> VNetRecord:
    """Retrieve a stored VNet record by its name."""
    logger.info("Fetching VNet '%s'.", vnet_name)
    record = storage_svc.get_record(vnet_svc.resource_group, vnet_name)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"VNet '{vnet_name}' not found.",
        )
    return record
