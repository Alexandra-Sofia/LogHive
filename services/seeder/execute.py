import random
import sys

from config import load_config
from database import connect, ensure_indexes
from generator import generate_log, is_strong_tier
from seeders import seed_admins, seed_upvotes
from tiny_logger import tiny_logger


"""
Loghive seeder entrypoint.

Runs the full synthetic data pipeline in order:

    1. Connect to both MongoDB replica sets
    2. Ensure indexes on both tiers
    3. Guard against re-seeding when MODE=fail
    4. Generate and insert synthetic log documents routed by tier
    5. Seed administrators into both replica sets
    6. Seed upvotes distributed across both tiers
"""

_STRONG_LEVELS = {"CRITICAL", "WARNING"}


def main() -> None:
    """
    Execute the full Loghive seeding pipeline.

    :return: None
    """
    cfg = load_config()
    tiny_logger(f"[SEED] START | n_logs={cfg.n_logs} n_admins={cfg.n_admins} seed={cfg.seed} mode={cfg.mode}")

    random.seed(cfg.seed)
    ctx = connect(cfg.mongo)
    ensure_indexes(ctx)

    strong_existing = ctx.strong.logs.count_documents({})
    eventual_existing = ctx.eventual.logs.count_documents({})

    if cfg.mode == "fail" and (strong_existing > 0 or eventual_existing > 0):
        tiny_logger(
            f"[SEED] Data already exists (strong={strong_existing}, eventual={eventual_existing}). "
            "Set MODE=topup to add more. Exiting."
        )
        sys.exit(0)

    tiny_logger(f"[SEED][LOGS] Generating {cfg.n_logs} synthetic log documents...")

    from faker import Faker
    fake = Faker()

    strong_batch = []
    eventual_batch = []
    total_inserted = 0

    for i in range(cfg.n_logs):
        doc = generate_log(fake)

        if is_strong_tier(doc):
            strong_batch.append(doc)
        else:
            eventual_batch.append(doc)

        if len(strong_batch) >= cfg.batch_size:
            ctx.strong.logs.insert_many(strong_batch)
            total_inserted += len(strong_batch)
            tiny_logger(f"[SEED][LOGS][STRONG] Inserted batch. Total so far: {total_inserted}")
            strong_batch = []

        if len(eventual_batch) >= cfg.batch_size:
            ctx.eventual.logs.insert_many(eventual_batch)
            total_inserted += len(eventual_batch)
            tiny_logger(f"[SEED][LOGS][EVENTUAL] Inserted batch. Total so far: {total_inserted}")
            eventual_batch = []

    if strong_batch:
        ctx.strong.logs.insert_many(strong_batch)
        total_inserted += len(strong_batch)

    if eventual_batch:
        ctx.eventual.logs.insert_many(eventual_batch)
        total_inserted += len(eventual_batch)

    tiny_logger(f"[SEED][LOGS] Done. Total inserted: {total_inserted}")

    inserted_admins = seed_admins(ctx, cfg.n_admins)
    tiny_logger(f"[SEED][ADMINS] Done. Inserted: {inserted_admins}")

    inserted_votes = seed_upvotes(ctx, cfg.extra_vote_frac, cfg.admin_cap, cfg.batch_size)
    tiny_logger(f"[SEED][UPVOTES] Done. Inserted: {inserted_votes}")

    s_logs = ctx.strong.logs.count_documents({})
    e_logs = ctx.eventual.logs.count_documents({})
    s_admins = ctx.strong.admins.count_documents({})
    s_votes = ctx.strong.upvotes.count_documents({})
    e_votes = ctx.eventual.upvotes.count_documents({})

    tiny_logger(
        f"[SEED] END | strong_logs={s_logs} eventual_logs={e_logs} "
        f"admins={s_admins} strong_votes={s_votes} eventual_votes={e_votes}"
    )


if __name__ == "__main__":
    main()

