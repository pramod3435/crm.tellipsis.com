#!/usr/bin/env python3
import redis
import json
import os
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

# Connect to Redis
r = redis.Redis(host=os.getenv('REDIS_HOST'), port=os.getenv('REDIS_PORT'), decode_responses=True)

CALL_DETAIL_HASH = 'call_detail_hash'

def delete_all_keys(hash_name):
    """
    Deletes all keys from the specified hash.
    """
    # Get all keys in the hash
    keys = r.hkeys(hash_name)
    print(f"Keys in {hash_name}: {keys}")

    # Loop through and delete each key
    for key in keys:
        r.hdel(hash_name, key)
        print(f"Deleted key: {key}")

    print(f"All keys in {hash_name} have been deleted.")

# Delete all keys from call_detail_hash
delete_all_keys(CALL_DETAIL_HASH)

# Verify the hash is empty
remaining_keys = r.hkeys(CALL_DETAIL_HASH)
print(f"Remaining keys in {CALL_DETAIL_HASH}: {remaining_keys}")

