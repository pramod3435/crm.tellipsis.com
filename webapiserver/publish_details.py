#!/usr/bin/env python3
import redis
import json
from datetime import datetime

current_date_time = datetime.now()
print("Current date and time:", current_date_time)

# Connect to Redis
r = redis.Redis(host='10.1.0.2', port=56379, db=0)

# Example updated data
updated_call_data = {
          "324234234.341" : {
                            'UserId' : 4,
                            'Username': "Lalit",
                            'CallUUid': "sdf123-432324-ssdf2323-sfdsf",
                            'Channel':"PJSIP/my-peer-trunk-00000068", 
                            'DIDNumber':'18446771399',
                            'CallerId':'+32198899123',
                            'ServiceType': 'MANAGE',
                            'Details': '11002',
                            'TimeStamp':'2024-02-26 04:00:01',
                            'Duration': '45',
                            'Status' : 'Dialing',
                            'Info' : 'extra info'
                             },
          "324234234.351" : {
                            'UserId' : 4,
                            'Username': "Lalit",
                            'CallUUid': "sdf123-432324-ssdf231-sfdsf",
                            'Channel':"PJSIP/my-peer-trunk-00000068", 
                            'DIDNumber':'18446771399',
                            'CallerId':'+32198899123',
                            'ServiceType': 'MANAGE',
                            'Details': '11002',
                            'TimeStamp':'2024-02-26 04:00:01',
                            'Duration': '45',
                            'Status' : 'Ringing',
                            'Info' : 'extra info'
                             },
          "324234234.345" : {
                            'UserId' : 5,
                            'Username': "Ankit",
                            'CallUUid': "sdf123-432324-ssdf2333-sfdsf",
                            'DIDNumber':'18446771399',
                            'Channel':"PJSIP/my-peer-trunk-00000068", 
                            'CallerId':'+32198899123',
                            'ServiceType': 'MANAGE',
                            'Details': '11002',
                            'TimeStamp':'2024-02-26 04:00:01',
                            'Duration': '45',
                            'Status' : 'ANSWER',
                            'Info' : 'extra info'
                             }
}

# Publish updated_call_data to the same channel in Redis
channel = 'call_data_channel'
r.publish(channel,'There is an update')
r.set('call_data_channel',json.dumps(updated_call_data))
data_str = r.get('call_data_channel')
print(data_str)
print(f"Published updated_call_data to channel '{channel}'")
channel = 'cps_channel'
r.publish(channel,'There is an update')

