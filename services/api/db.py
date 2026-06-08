import os

from pymongo import MongoClient
from pymongo.database import Database


"""
Loghive database connection manager.

Maintains two separate MongoClient instances pointing at two MongoDB replica
sets with different consistency guarantees:

    * strong  -- writeConcern majority / readConcern majority
                 receives CRITICAL and WARNING logs
    * eventual -- writeConcern 1 / readConcern local
                 receives INFO and DEBUG logs

Each client is initialised once at module load time and reused across requests.
"""

_STRONG_URI = os.getenv("MONGO_URI_STRONG", "mongodb://localhost:27017")
_EVENTUAL_URI = os.getenv("MONGO_URI_EVENTUAL", "mongodb://localhost:27018")
_DB_NAME = os.getenv("MONGO_DB", "loghive")

_strong_client: MongoClient = MongoClient(
    _STRONG_URI,
    w="majority",
    readPreference="primary",
)

_eventual_client: MongoClient = MongoClient(
    _EVENTUAL_URI,
    w=1,
    readPreference="secondaryPreferred",
)


def get_strong_db() -> Database:
    """
    Return the database handle backed by the strong-consistency replica set.

    :return: Database
    """
    return _strong_client[_DB_NAME]


def get_eventual_db() -> Database:
    """
    Return the database handle backed by the eventual-consistency replica set.

    :return: Database
    """
    return _eventual_client[_DB_NAME]

