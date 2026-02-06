# backend/app/services/config_gen.py
"""
VPN configuration generator.
Generates VLESS+Reality connection strings for various clients.

Supported formats:
- URI (Universal): vless://uuid@host:port?params#name
- JSON (Way2Tunnel): Full JSON config
- YAML (Koala Clash): Proxies block format

Validation (from config_gen.md):
- flow: xtls-rprx-vision (required for Reality)
- port: 443 (for TLS imitation)
- client-fingerprint: chrome
"""

from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlencode, quote
import json
import yaml


@dataclass
class VLESSParams:
    """Parameters for VLESS+Reality connection."""
    uuid: str
    address: str
    port: int = 443
    flow: str = "xtls-rprx-vision"
    public_key: str = ""
    short_id: str = ""
    sni: str = ""
    fingerprint: str = "chrome"
    name: str = "VPN Key"


class ConfigGenerator:
    """
    Generates VPN configuration in various formats.
    
    Implements config_gen.md skill requirements:
    - Input: UserUUID, ServerNode, TransportParams
    - Output: JSON (Way2Tunnel), YAML (Koala Clash), URI (Universal)
    - Validation: flow=xtls-rprx-vision, port=443
    """

    @staticmethod
    def validate_params(params: VLESSParams) -> tuple[bool, Optional[str]]:
        """
        Validate VLESS params according to config_gen.md.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if params.flow != "xtls-rprx-vision":
            return False, f"Invalid flow: {params.flow}, must be xtls-rprx-vision"
        
        if params.port != 443:
            return False, f"Invalid port: {params.port}, must be 443 for Reality"
        
        if not params.public_key:
            return False, "Missing public_key for Reality"
        
        if not params.sni:
            return False, "Missing SNI for Reality"
        
        return True, None

    @staticmethod
    def generate_uri(params: VLESSParams) -> str:
        """
        Generate universal VLESS URI.
        
        Format: vless://uuid@host:port?params#name
        
        Compatible with most VLESS clients.
        """
        query_params = {
            "type": "tcp",
            "security": "reality",
            "flow": params.flow,
            "pbk": params.public_key,
            "sni": params.sni,
            "fp": params.fingerprint,
        }
        
        if params.short_id:
            query_params["sid"] = params.short_id
        
        query_string = urlencode(query_params)
        name_encoded = quote(params.name, safe="")
        
        return f"vless://{params.uuid}@{params.address}:{params.port}?{query_string}#{name_encoded}"

    @staticmethod
    def generate_json(params: VLESSParams) -> dict:
        """
        Generate JSON config for Way2Tunnel.
        
        Uses transport: grpc, security: reality as per config_gen.md.
        """
        return {
            "protocol": "vless",
            "settings": {
                "vnext": [{
                    "address": params.address,
                    "port": params.port,
                    "users": [{
                        "id": params.uuid,
                        "flow": params.flow,
                        "encryption": "none"
                    }]
                }]
            },
            "streamSettings": {
                "network": "tcp",
                "security": "reality",
                "realitySettings": {
                    "publicKey": params.public_key,
                    "shortId": params.short_id,
                    "serverName": params.sni,
                    "fingerprint": params.fingerprint
                }
            },
            "tag": params.name
        }

    @staticmethod
    def generate_yaml(params: VLESSParams) -> str:
        """
        Generate YAML config for Koala Clash.
        
        Required: client-fingerprint: chrome (from config_gen.md)
        """
        proxy = {
            "name": params.name,
            "type": "vless",
            "server": params.address,
            "port": params.port,
            "uuid": params.uuid,
            "flow": params.flow,
            "tls": True,
            "network": "tcp",
            "reality-opts": {
                "public-key": params.public_key,
                "short-id": params.short_id,
            },
            "servername": params.sni,
            "client-fingerprint": params.fingerprint,
            "skip-cert-verify": False,
        }
        
        return yaml.dump({"proxies": [proxy]}, allow_unicode=True, default_flow_style=False)

    @staticmethod
    def generate_all(params: VLESSParams) -> dict:
        """Generate all formats at once."""
        is_valid, error = ConfigGenerator.validate_params(params)
        if not is_valid:
            raise ValueError(f"Invalid params: {error}")
        
        return {
            "uri": ConfigGenerator.generate_uri(params),
            "json": ConfigGenerator.generate_json(params),
            "yaml": ConfigGenerator.generate_yaml(params),
        }


# Convenience functions
def generate_vless_uri(
    uuid: str,
    address: str,
    port: int,
    public_key: str,
    sni: str,
    short_id: str = "",
    name: str = "VPN Key",
    fingerprint: str = "chrome"
) -> str:
    """Convenience function to generate VLESS URI."""
    params = VLESSParams(
        uuid=uuid,
        address=address,
        port=port,
        public_key=public_key,
        sni=sni,
        short_id=short_id,
        name=name,
        fingerprint=fingerprint
    )
    return ConfigGenerator.generate_uri(params)
