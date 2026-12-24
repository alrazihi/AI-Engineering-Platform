"""Provision default Organization + Workspace for existing users lacking them."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.db.database import db
from app.models.models import (
    User,
    Organization,
    OrganizationMember,
    Workspace,
    WorkspaceMember,
)
from sqlalchemy import select
from datetime import datetime, timezone


async def main():
    provisioned = 0
    async with db.session() as session:
        users = (
            await session.execute(select(User).order_by(User.id))
        ).scalars().all()

        for user in users:
            has_org = (
                await session.execute(
                    select(1).select_from(OrganizationMember).where(
                        OrganizationMember.user_id == user.id
                    )
                )
            ).scalar()
            if has_org:
                continue
            print("provisioning user %s (%s)" % (user.username, user.email))

            org = Organization(
                name="%s's Organization" % user.username,
                slug="%s-org-%s" % (user.username, user.id.hex[:8]),
                description="Default personal organization",
            )
            session.add(org)
            await session.flush()
            session.add(
                OrganizationMember(
                    organization_id=org.id,
                    user_id=user.id,
                    role="owner",
                    joined_at=datetime.now(timezone.utc),
                )
            )
            await session.flush()

            workspace = Workspace(
                organization_id=org.id,
                name="General",
                slug="general",
                description="Default workspace",
            )
            session.add(workspace)
            await session.flush()
            session.add(
                WorkspaceMember(
                    workspace_id=workspace.id,
                    user_id=user.id,
                    role="owner",
                )
            )
            await session.flush()
            provisioned += 1

    print("provisioned %d users" % provisioned)


import asyncio

asyncio.run(main())
