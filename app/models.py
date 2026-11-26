import ipaddress

from pydantic import BaseModel, Field, field_validator


def _validate_cidr(value: str) -> str:
    """Raise ValueError if *value* is not a valid IPv4/IPv6 CIDR block."""
    try:
        ipaddress.ip_network(value, strict=False)
    except ValueError as exc:
        raise ValueError(f"'{value}' is not a valid CIDR block.") from exc
    return value


class SubnetRequest(BaseModel):
    name: str = Field(..., examples=["web-subnet"])
    address_prefix: str = Field(..., examples=["10.0.1.0/24"])

    @field_validator("address_prefix")
    @classmethod
    def validate_cidr(cls, v: str) -> str:
        return _validate_cidr(v)


class CreateVNetRequest(BaseModel):
    vnet_name: str = Field(..., examples=["demo-vnet-01"])
    location: str = Field(default="centralindia", examples=["centralindia"])
    address_prefix: str = Field(..., examples=["10.0.0.0/16"])
    subnets: list[SubnetRequest] = Field(..., min_length=1)

    @field_validator("address_prefix")
    @classmethod
    def validate_cidr(cls, v: str) -> str:
        return _validate_cidr(v)


class VNetRecord(BaseModel):
    vnet_name: str
    resource_group: str
    location: str
    address_prefix: str
    azure_resource_id: str | None = None
    provisioning_state: str
    subnets: list[dict]
    created_at: str
    error: str | None = None
