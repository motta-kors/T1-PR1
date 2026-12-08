"""Destination-specific credentials, mounted only in approved callers."""
from pathlib import Path

def outbound_key(service):
    if service not in ["auth","clients","inventory","orders","payments","graphql","analytics"]:
        raise ValueError("Unknown internal service")
    key=Path("/run/secrets") .joinpath("key_"+service).read_text().strip()
    if len(key)<32:
        raise RuntimeError("Invalid internal credential")
    return key

def inbound_key(service):
    return outbound_key(service)
