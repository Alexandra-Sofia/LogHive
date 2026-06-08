import os
from dataclasses import dataclass


"""
Loghive seeder configuration.

All parameters are loaded from environment variables so the seeder Job is
fully configurable via Helm values without rebuilding the image.
"""


@dataclass(frozen=True)
class MongoConfig:
    """
    MongoDB connection URIs for both replica sets.

    :param strong_uri: Connection string for the strong replica set.
    :param eventual_uri: Connection string for the eventual replica set.
    :param db_name: Target database name on both replica sets.
    """

    strong_uri: str
    eventual_uri: str
    db_name: str


@dataclass(frozen=True)
class SeederConfig:
    """
    Full seeder configuration.

    :param mongo: MongoDB connection configuration.
    :param n_logs: Total number of synthetic log documents to generate.
    :param n_admins: Number of synthetic administrators to generate.
    :param extra_vote_frac: Fraction of logs that receive additional upvotes.
    :param admin_cap: Maximum upvotes per administrator.
    :param seed: Random seed for reproducibility.
    :param mode: Seeding mode: fail (abort if data exists) or topup (add to existing).
    :param batch_size: Insert batch size for bulk operations.
    """

    mongo: MongoConfig
    n_logs: int
    n_admins: int
    extra_vote_frac: float
    admin_cap: int
    seed: int
    mode: str
    batch_size: int


def load_config() -> SeederConfig:
    """
    Load seeder configuration from environment variables.

    :return: SeederConfig
    """
    mongo = MongoConfig(
        strong_uri=os.getenv("MONGO_URI_STRONG", "mongodb://localhost:27017"),
        eventual_uri=os.getenv("MONGO_URI_EVENTUAL", "mongodb://localhost:27018"),
        db_name=os.getenv("MONGO_DB", "loghive"),
    )
    return SeederConfig(
        mongo=mongo,
        n_logs=int(os.getenv("N_LOGS", "50000")),
        n_admins=int(os.getenv("N_ADMINS", "500")),
        extra_vote_frac=float(os.getenv("EXTRA_VOTE_FRAC", "0.20")),
        admin_cap=int(os.getenv("ADMIN_CAP", "200")),
        seed=int(os.getenv("SEED", "42")),
        mode=os.getenv("MODE", "fail"),
        batch_size=int(os.getenv("BATCH_SIZE", "5000")),
    )

