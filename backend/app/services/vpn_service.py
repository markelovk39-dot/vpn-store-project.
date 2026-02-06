# backend/app/services/vpn_service.py
"""
VPN Key management service.

Responsibilities:
- Generate new UUID for each key
- Select least loaded server
- Create VPN keys in inactive state (until payment confirmed)
- Generate VLESS configs
"""

import random
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.users import User
from app.models.servers import Server
from app.models.vpn_keys import VPNKey
from app.services.config_gen import VLESSParams, ConfigGenerator


class VPNService:
    """Service for VPN key operations."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_user_keys(self, user_id: int) -> list[VPNKey]:
        """Get all VPN keys for a user."""
        stmt = (
            select(VPNKey)
            .where(VPNKey.user_id == user_id)
            .order_by(VPNKey.created_at.desc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_key_by_id(self, key_id: str, user_id: int) -> Optional[VPNKey]:
        """Get specific key by ID, owned by user."""
        stmt = (
            select(VPNKey)
            .where(VPNKey.id == key_id, VPNKey.user_id == user_id)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def select_best_server(self) -> Optional[Server]:
        """
        Select the least loaded server.
        
        Criteria:
        - is_online = True
        - current_users < max_users
        - Lowest current_users / max_users ratio
        """
        stmt = (
            select(Server)
            .where(
                Server.is_online == True,
                Server.current_users < Server.max_users
            )
            .order_by(
                (Server.current_users * 100 / Server.max_users).asc()
            )
            .limit(1)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_key(
        self,
        user_id: int,
        name: str,
        duration_days: int = 30,
        traffic_limit_gb: Optional[int] = None,
        is_active: bool = False  # Inactive until payment!
    ) -> VPNKey:
        """
        Create a new VPN key.
        
        Key is created in INACTIVE state by default.
        It should be activated after successful payment.
        
        Args:
            user_id: Telegram user ID
            name: Human-readable key name
            duration_days: Validity period in days
            traffic_limit_gb: Traffic limit in GB (None = unlimited)
            is_active: Whether key is active (default: False)
            
        Returns:
            Created VPNKey instance
        """
        # Select server
        server = await self.select_best_server()
        if not server:
            raise ValueError("No available servers")
        
        # Generate unique UUID for VLESS
        client_uuid = uuid4()
        
        # Parse short_ids from server and pick one randomly
        short_ids = server.short_ids.split(",") if server.short_ids else [""]
        short_id = random.choice(short_ids).strip()
        
        # Calculate expiration
        expires_at = datetime.now(timezone.utc) + timedelta(days=duration_days)
        
        # Convert traffic limit to bytes
        traffic_limit = traffic_limit_gb * 1024 * 1024 * 1024 if traffic_limit_gb else None
        
        # Create key
        key = VPNKey(
            user_id=user_id,
            server_id=server.id,
            uuid=client_uuid,
            protocol="vless",
            flow="xtls-rprx-vision",
            short_id=short_id,
            sni=server.sni,
            fingerprint="chrome",
            name=name,
            traffic_limit=traffic_limit,
            expires_at=expires_at,
            is_active=is_active,  # INACTIVE by default!
        )
        
        self.db.add(key)
        
        # Increment server user count
        server.current_users += 1
        
        await self.db.commit()
        await self.db.refresh(key)
        
        return key

    async def activate_key(self, key: VPNKey) -> VPNKey:
        """Activate a key after successful payment."""
        key.is_active = True
        key.updated_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(key)
        return key

    async def deactivate_key(self, key: VPNKey) -> VPNKey:
        """Deactivate a key."""
        key.is_active = False
        key.updated_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(key)
        return key

    async def get_key_config(self, key: VPNKey, format: str = "uri") -> dict:
        """
        Generate configuration for a VPN key.
        
        Args:
            key: VPNKey instance
            format: 'uri', 'json', 'yaml', or 'all'
            
        Returns:
            Dict with requested config format(s)
        """
        # Need server data
        stmt = select(Server).where(Server.id == key.server_id)
        result = await self.db.execute(stmt)
        server = result.scalar_one_or_none()
        
        if not server:
            raise ValueError("Server not found for key")
        
        params = VLESSParams(
            uuid=str(key.uuid),
            address=server.address,
            port=server.port,
            flow=key.flow,
            public_key=server.public_key,
            short_id=key.short_id or "",
            sni=key.sni,
            fingerprint=key.fingerprint,
            name=key.name,
        )
        
        if format == "all":
            return ConfigGenerator.generate_all(params)
        elif format == "uri":
            return {"uri": ConfigGenerator.generate_uri(params)}
        elif format == "json":
            return {"json": ConfigGenerator.generate_json(params)}
        elif format == "yaml":
            return {"yaml": ConfigGenerator.generate_yaml(params)}
        else:
            raise ValueError(f"Unknown format: {format}")
