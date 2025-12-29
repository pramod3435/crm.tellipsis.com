#!/usr/bin/env python3
import redis
import json
import os
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

current_date_time = datetime.now()
print("Current date and time:", current_date_time)

# Connect to Redis
r = redis.Redis(host=os.getenv('REDIS_HOST'),port=os.getenv('REDIS_PORT'),decode_responses=True)

def get_all(hash_name):
    return r.hgetall(hash_name)


# Publish updated_call_data to the same channel in Redis
"""
{
 1744827615.1061041 => {"UserId": 33, "Username": "leadavailable", "CallUUid": "1744827615.1061041", "DIDNumber": "+18774154509", "CallerID": "+13019083710", "CompaignName": "Apple Ios Sms", "TimeStamp": "2025-04-16 23:50:15", "BuyerName": "Manish - 7842", "Number": "", "Status": "BUYER_ANSWERED", "ForwardedTo": "18555547842", "CallReference": "PJSIP/sipall8seriestp-00097d05"}
}
"""

channel = 'call_detail_hash'
call_hash = get_all(channel)
for key, value in call_hash.items():

    hasharray = json.loads(value)
    if hasharray["ForwardedTo"] == "18882018571":
       print(hasharray)

