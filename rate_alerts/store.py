"""
A tiny in-memory stand-in for a MongoDB database, so this project runs with no setup.

It supports a small subset of the pymongo API:
    db = Database()
    db["rates"].insert_one({...})
    db["rates"].find_one({"_id": "USD/INR"})
    db["rates"].find({"pair": "USD/INR", "recorded_at": {"$gte": t1, "$lte": t2}}, sort=("recorded_at", -1))
    db["rates"].replace_one({"_id": "USD/INR"}, {...}, upsert=True)

This file is NOT where the bugs are. You can treat it like the real database.
"""

import copy
import threading
import uuid

_OPS = {
    "$gte": lambda v, x: v is not None and v >= x,
    "$gt": lambda v, x: v is not None and v > x,
    "$lte": lambda v, x: v is not None and v <= x,
    "$lt": lambda v, x: v is not None and v < x,
    "$in": lambda v, x: v in x,
    "$ne": lambda v, x: v != x,
}


def _match(doc, query):
    for field, cond in (query or {}).items():
        value = doc.get(field)
        if isinstance(cond, dict) and cond and all(k.startswith("$") for k in cond):
            for op, arg in cond.items():
                if not _OPS[op](value, arg):
                    return False
        elif value != cond:
            return False
    return True


class Collection:
    def __init__(self, name):
        self.name = name
        self._docs = []
        self._lock = threading.Lock()

    def insert_one(self, doc):
        doc = copy.deepcopy(doc)
        doc.setdefault("_id", uuid.uuid4().hex)
        with self._lock:
            if any(d["_id"] == doc["_id"] for d in self._docs):
                raise ValueError("duplicate key _id=%r" % doc["_id"])
            self._docs.append(doc)
        return doc["_id"]

    def find(self, query=None, sort=None):
        with self._lock:
            out = [copy.deepcopy(d) for d in self._docs if _match(d, query)]
        if sort:
            field, direction = sort
            out.sort(key=lambda d: d.get(field), reverse=direction < 0)
        return out

    def find_one(self, query=None):
        found = self.find(query)
        return found[0] if found else None

    def replace_one(self, query, doc, upsert=False):
        doc = copy.deepcopy(doc)
        with self._lock:
            for i, existing in enumerate(self._docs):
                if _match(existing, query):
                    doc.setdefault("_id", existing["_id"])
                    self._docs[i] = doc
                    return 1
            if upsert:
                if "_id" not in doc and "_id" in (query or {}):
                    doc["_id"] = query["_id"]
                doc.setdefault("_id", uuid.uuid4().hex)
                self._docs.append(doc)
                return 1
        return 0

    def count(self, query=None):
        return len(self.find(query))


class Database:
    def __init__(self):
        self._collections = {}

    def __getitem__(self, name):
        if name not in self._collections:
            self._collections[name] = Collection(name)
        return self._collections[name]
