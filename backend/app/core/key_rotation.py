"""Zero-Downtime Fernet Key Rotation Protocol & CLI Utility.

Usage:
    python -m app.core.key_rotation --old-key <OLD_KEY> --new-key <NEW_KEY> [--dry-run]
"""

import argparse
import asyncio
import sys
from typing import Optional, Tuple

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.logging import logger
from app.core.security import decrypt_secret, encrypt_secret
from app.models.ai_provider import AIProvider


async def rotate_encryption_keys(
    old_key: str,
    new_key: str,
    session: Optional[AsyncSession] = None,
    dry_run: bool = False,
) -> Tuple[int, int]:
    """Safely decrypt with old_key and re-encrypt with new_key inside a single database transaction.

    Rolls back cleanly without data loss if any record fails decryption.
    Returns:
        (total_processed, total_rotated)
    """
    if not old_key or not new_key:
        raise ValueError("Both old_key and new_key must be provided.")

    if old_key == new_key:
        raise ValueError("old_key and new_key must be different.")

    async def _execute_rotation(db: AsyncSession) -> Tuple[int, int]:
        total_processed = 0
        total_rotated = 0

        # 1. Rotate AIProvider.encrypted_api_key
        # Use raw select to bypass SQLAlchemy TypeDecorator auto-decryption with settings.ENCRYPTION_KEY
        stmt = select(AIProvider.id, AIProvider.encrypted_api_key).where(
            AIProvider.encrypted_api_key.isnot(None)
        )
        result = await db.execute(stmt)
        records = result.all()

        for provider_id, current_ciphertext in records:
            total_processed += 1
            if not current_ciphertext:
                continue

            try:
                plaintext = decrypt_secret(current_ciphertext, key=old_key)
            except Exception as exc:
                logger.error(
                    f"Decryption failed for AIProvider record {provider_id} with provided old_key: {exc}"
                )
                raise ValueError(
                    f"Decryption failure on AIProvider record {provider_id}. Transaction aborted and rolled back."
                ) from exc

            new_ciphertext = encrypt_secret(plaintext, key=new_key)

            if not dry_run:
                upd_stmt = (
                    update(AIProvider)
                    .where(AIProvider.id == provider_id)
                    .values(encrypted_api_key=new_ciphertext)
                )
                await db.execute(upd_stmt)

            total_rotated += 1

        if dry_run:
            logger.info(f"[DRY RUN] Verified rotation for {total_rotated}/{total_processed} records.")
        else:
            await db.commit()
            logger.info(
                f"Key rotation successful: {total_rotated} records re-encrypted and committed."
            )

        return total_processed, total_rotated

    if session:
        return await _execute_rotation(session)
    else:
        async with AsyncSessionLocal() as db:
            return await _execute_rotation(db)


def main():
    parser = argparse.ArgumentParser(
        description="REVORA Zero-Downtime Database Credential Encryption Key Rotation."
    )
    parser.add_argument("--old-key", required=True, help="Current/old Fernet encryption key.")
    parser.add_argument("--new-key", required=True, help="New Fernet encryption key to migrate to.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate decryption and re-encryption without committing to database.",
    )
    args = parser.parse_args()

    try:
        processed, rotated = asyncio.run(
            rotate_encryption_keys(args.old_key, args.new_key, dry_run=args.dry_run)
        )
        print(f"SUCCESS: Processed {processed} records, rotated {rotated} secrets.")
        sys.exit(0)
    except Exception as e:
        print(f"ERROR: Key rotation failed: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
