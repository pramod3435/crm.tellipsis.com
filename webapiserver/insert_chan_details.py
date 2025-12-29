#!/usr/bin/env python3
import redis
import json
import os
import sys
from datetime import datetime
from libs.app_helper import AppHelper
from dotenv import load_dotenv
load_dotenv()

import socket
import time

def check_port(ip, port, timeout=3):
    """
    Check if a port is open on a given IP address.

    :param ip: The IP address to check.
    :param port: The port number to check.
    :param timeout: Timeout in seconds for the connection attempt.
    :return: True if the port is open, False otherwise.
    """
    try:
        # Create a socket object
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        
        # Attempt to connect to the given IP and port
        result = sock.connect_ex((ip, port))
        sock.close()
        
        # Return True if the connection was successful (result is 0)
        return result == 0
    except socket.error as err:
        print(f"Socket error: {err}")
        return False

def timediff(date1_str,date2_str):

    # Define the date format
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # Convert the date strings to datetime objects
    date1 = datetime.strptime(date1_str, date_format)
    date2 = datetime.strptime(date2_str, date_format)
    
    # Calculate the difference
    difference = date2 - date1
    
    # Convert the difference to seconds
    difference_in_seconds = difference.total_seconds()
    return difference_in_seconds


db = AppHelper.get_db()
# Connect to Redis
r = redis.Redis(host=os.getenv('REDIS_HOST'),port=os.getenv('REDIS_PORT'),db=0)
current_datetime = datetime.now()
formatted_datetime = current_datetime.strftime('%Y-%m-%d %H:%M:%S')

def insert_details(detail):
    query = """INSERT INTO cdr(tfn_number,service_type,user_uuid,call_direction,src,dst,clid,channel,start_at,answer_at,end_at,
               duration,billsec,disposition,hangup_reason,uniqueid,call_uuid,destination_type,destination,answered_by)
               values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """
    if 'answered_by' not in detail:
           detail['answered_by'] = ""

    call_duration =  timediff(detail['TimeStamp'],formatted_datetime)
    values = [detail['DIDNumber'],detail['ServiceType'],detail['UserId'],detail['CallDirection'],
              detail['CallerID'],detail['Details'],detail['CallerID'],detail['Channel'],detail['TimeStamp'],
              detail['TimeStamp'],formatted_datetime,call_duration,call_duration,'SERVER_DOWN','SERVER_DOWN',detail['Uniqueid'],detail['CallUUid'],
              detail['SubType'],detail['Details'],detail['answered_by']]
    response = db.execute_query(query,values)
    
def fetch_call_details(aname):
        
    # Publish updated_call_data to the same channel in Redis
    channel = 'call_data_channel'
    data = r.get(channel)
    data_str = data.decode('utf-8')
    calldict = json.loads(data_str)

    calls = list(calldict.keys())
    for uniqueid in calls: 
        parts = uniqueid.split('-')
        sysname = parts[0]
        if aname != sysname:
           continue
        insert_details(calldict[uniqueid])
        del calldict[uniqueid]

    call_details = json.dumps(calldict)
    r.set(channel,call_details)
    r.publish(channel,"There is an update")
     
   
servers  = [ [ 'as1',os.getenv('AMI_HOST'),os.getenv('AMI_PORT') ] ]
while True:
      for server in servers:
          if check_port(server[1],int(server[2])):
             print("Asterisk is running") 
          else:
             print("Asterisk is not running running scripts")
             fetch_call_details(server[0])
      time.sleep(60)

db.close_connection()

"""
b'{"as1-1717841501.8": {"UserId": 4, "Username": "lalit", "CallUUid": "af93cdc2-e4c8-4143-8aa8-60eb26b03b5z", "DIDNumber": "10003", "CallerID": "10002", "ServiceType": "OUTBOUND", "SubType": "INTERNAL", "Details": "10003", "TimeStamp": "2024-06-08 15:41:41", "Duration": 2, "Status": "ANSWER", "Info": "", "CallDirection": "Outbound", "Extensions": {"10003": "Answered"}, "AnsweredBy": "10003", "Uniqueid": "as1-1717841501.8", "Channel": "PJSIP/my-peer-trunk-00000003"}}'

b'{"as1-1717841744.11": {"UserId": 4, "Username": "lalit", "CallUUid": "ad285917-1fcd-4d48-b684-e7775b4f961z",
 "DIDNumber": "18446771399", "CallerID": "+13037656543", "ServiceType": "MANAGE", 
 "SubType": "QUEUE", "Details": "Support_4", "TimeStamp": "2024-06-08 15:45:44", "Duration": 2, 
 "Status": "ANSWER", "Info": "", "CallDirection": "Inbound", "Extensions": {"10003": "Answered"}, 
 "AnsweredBy": "10003", "Uniqueid": "as1-1717841744.11", "Channel": "PJSIP/my-peer-trunk-00000006"}}'

accountcode      |
tfn_number       | 10002
extension        |
service_type     |
user_uuid        | 4
call_direction   | Outbound
src              | 10003
dst              | 10002
dcontext         | kam_outbound_call
clid             | "10003" <10003>
channel          | PJSIP/my-peer-trunk-00000007
dstchannel       |
lastapp          | Dial
lastdata         | PJSIP/my-peer-trunk/sip:10002@5.78.87.173:5090,60,Ttb(pre_dial_handler^addheade
start_at         | 2024-06-08 15:48:48
answer_at        | 2024-06-08 15:48:51
end_at           | 2024-06-08 15:58:14
duration         | 565
billsec          | 562
disposition      | ANSWERED
amaflags         | DOCUMENTATION
userfield        |
uniqueid         | as1-1717841928.17
linkedid         | as1-1717841928.17
peeraccount      |
sequence         | 13
hangup_reason    |
call_uuid        | a0d958ef-6e8e-460e-a5d0-1791225408bz
rate             |
carrier          |
recording_path   | /call_recordings/2024/06/08/10003_10002_as1-1717841928.17.wav
destination_type | INTERNAL
destination      | 10002
answered_by      | 10002
transfered_to    |

"""
