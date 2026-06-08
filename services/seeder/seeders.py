import random
from datetime import datetime, timezone
from typing import Any, Optional

from bson import ObjectId
from faker import Faker

from database import DatabaseContext, TierCollections
from tiny_logger import tiny_logger


"""
Loghive admin and upvote seeding steps.

Admins are seeded into both replica sets so upvote resolution works regardless
of which tier a log lives in. Upvotes are distributed across both tiers
proportional to log volume per tier.
"""


def seed_admins(ctx: DatabaseContext, n_admins: int) -> int:
    """
    Generate and insert synthetic administrators into both replica sets.

    Skips insertion if admins already exist in the strong tier.

    :param ctx: DatabaseContext with both tier connections.
    :param n_admins: Number of administrators to generate.
    :return: int
    """
    existing = ctx.strong.admins.count_documents({})
    if existing > 0:
        tiny_logger(f"[SEED][ADMINS] Already exist ({existing}). Skipping.")
        return 0

    fake = Faker()
    docs = []
    for _ in range(n_admins):
        docs.append({
            "username": fake.unique.user_name(),
            "email": fake.unique.email(),
            "phone": fake.phone_number(),
            "totalUpvotes": 0,
            "createdAt": datetime.now(timezone.utc),
        })

    ctx.strong.admins.insert_many(docs)
    ctx.eventual.admins.insert_many(docs)

    tiny_logger(f"[SEED][ADMINS] Inserted {len(docs)} admins into both tiers.")
    return len(docs)


def seed_upvotes(
    ctx: DatabaseContext,
    extra_vote_frac: float,
    admin_cap: int,
    batch_size: int,
) -> int:
    """
    Generate upvotes distributed across both tier log collections.

    Each upvote references an existing admin and log. The admin counters
    and log upvoteCount fields are updated in bulk after insertion.

    :param ctx: DatabaseContext with both tier connections.
    :param extra_vote_frac: Fraction of logs that receive extra upvotes.
    :param admin_cap: Maximum upvotes allowed per admin.
    :param batch_size: Number of upvote documents to insert per batch.
    :return: int
    """
    existing = ctx.strong.upvotes.count_documents({})
    if existing > 0:
        tiny_logger(f"[SEED][UPVOTES] Already exist ({existing}). Skipping.")
        return 0

    admin_ids = [doc["_id"] for doc in ctx.strong.admins.find({}, {"_id": 1})]
    if not admin_ids:
        tiny_logger("[SEED][UPVOTES] No admins found. Skipping upvotes.")
        return 0

    counters: dict[Any, int] = {aid: 0 for aid in admin_ids}
    total_inserted = 0

    for tier_col, tier_name in ((ctx.strong, "strong"), (ctx.eventual, "eventual")):
        total_inserted += _seed_tier_upvotes(
            tier_col=tier_col,
            tier_name=tier_name,
            admin_ids=admin_ids,
            counters=counters,
            extra_vote_frac=extra_vote_frac,
            admin_cap=admin_cap,
            batch_size=batch_size,
        )

    return total_inserted


def _pick_admin(
    admin_ids: list,
    counters: dict,
    cap: int,
) -> Optional[Any]:
    """
    Pick a random admin whose vote count is below cap.

    :param admin_ids: List of available admin ObjectIds.
    :param counters: Current vote count per admin.
    :param cap: Maximum allowed votes per admin.
    :return: Optional[Any]
    """
    for _ in range(100):
        candidate = random.choice(admin_ids)
        if counters.get(candidate, 0) < cap:
            return candidate
    return None


def _seed_tier_upvotes(
    tier_col: TierCollections,
    tier_name: str,
    admin_ids: list,
    counters: dict,
    extra_vote_frac: float,
    admin_cap: int,
    batch_size: int,
) -> int:
    """
    Seed upvotes for a single consistency tier.

    :param tier_col: TierCollections for the target tier.
    :param tier_name: Tier name string for logging.
    :param admin_ids: List of available admin ObjectIds.
    :param counters: Shared vote counters across tiers.
    :param extra_vote_frac: Fraction of logs receiving extra upvotes.
    :param admin_cap: Maximum votes per admin.
    :param batch_size: Insert batch size.
    :return: int
    """
    log_ids = [doc["_id"] for doc in tier_col.logs.find({}, {"_id": 1, "day": 1, "sourceIp": 1, "blockId": 1})]
    if not log_ids:
        tiny_logger(f"[SEED][UPVOTES][{tier_name.upper()}] No logs found. Skipping.")
        return 0

    n_extra = int(len(log_ids) * extra_vote_frac)
    extra_pool = random.sample(log_ids, min(n_extra, len(log_ids)))
    vote_targets = log_ids + extra_pool

    tiny_logger(f"[SEED][UPVOTES][{tier_name.upper()}] Generating {len(vote_targets)} upvotes...")

    batch = []
    inserted = 0
    seen_pairs: set = set()

    for log_id in vote_targets:
        admin_id = _pick_admin(admin_ids, counters, admin_cap)
        if admin_id is None:
            continue

        pair = (admin_id, log_id)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)

        log_doc = tier_col.logs.find_one({"_id": log_id}, {"day": 1, "sourceIp": 1, "blockId": 1})
        if not log_doc:
            continue

        admin_doc = tier_col.admins.find_one({"_id": admin_id}, {"email": 1, "username": 1})
        if not admin_doc:
            continue

        block_ids = [log_doc["blockId"]] if isinstance(log_doc.get("blockId"), int) else []

        batch.append({
            "adminId": admin_id,
            "logId": log_id,
            "ts": datetime.now(timezone.utc),
            "day": log_doc.get("day"),
            "emailUsed": admin_doc.get("email"),
            "usernameUsed": admin_doc.get("username"),
            "sourceIp": log_doc.get("sourceIp"),
            "blockIds": block_ids,
            "logTier": tier_name,
        })

        counters[admin_id] = counters.get(admin_id, 0) + 1

        if len(batch) >= batch_size:
            tier_col.upvotes.insert_many(batch)
            inserted += len(batch)
            batch = []
            tiny_logger(f"[SEED][UPVOTES][{tier_name.upper()}] Inserted {inserted} so far...")

    if batch:
        tier_col.upvotes.insert_many(batch)
        inserted += len(batch)

    tiny_logger(f"[SEED][UPVOTES][{tier_name.upper()}] Total inserted: {inserted}")
    return inserted

