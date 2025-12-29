from flask import Flask, request, jsonify,Response,send_file
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from datetime import datetime

import requests
import io
import os
import math

class GetAllCDR(Resource):
    @jwt_required()
    def post(self):
      try:
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_cdr", db):
          db.close_connection()
          return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
        data = request.get_json() 
   
        caller_id = data.get('caller_id')
        user_id = data.get('user_id')
        from_date = data.get('from_date')
        to_date = data.get('to_date')
        didnumber = data.get('didnumber')
        destination = data.get('destination')
        call_status = data.get('call_status')
        forwarded_number = data.get('forward_number')
        request_type = data.get('request_type')

        if not from_date:
               from_date = datetime.now().date()
               from_date = f"{from_date} 00:00:00"
        if not to_date:
               to_date = datetime.now().date()
               to_date = f"{to_date} 23:59:00"

        table_name = "cdr_backup" if request_type == "old" else "cdr"
        
        #(regexp_match(channel, '/(.*?)-'))[1] AS extracted_channel,
        query = f"""SELECT accountcode, did_number, src, dst, clid, 
                               start_at, answer_at, end_at, duration, billsec, disposition as call_status, 
                               uniqueid, recording_path, user_id, campaign_name, forwarded_number, 
                               buyer_name, 
                               (select username from rc_users where id=user_id) as username,status,
                               channel,dialstring,hangupsource
                     FROM {table_name}
                     WHERE ( user_id is not null or did_number is not null )
                  """
        
        if caller_id:
            caller_id_with_plus = f"+{caller_id.lstrip('+')}"
            query += f" AND ((src like '%{caller_id}%' OR src like '%{caller_id_with_plus}%') OR (clid like '%{caller_id}%' OR clid like '%{caller_id_with_plus}%'))"

        if user_id:
          query += f" AND user_id={user_id}"

        if from_date and to_date:
          query += f" AND start_at BETWEEN '{from_date}' AND '{to_date}'"
    
        if didnumber:
           didnumber_with_plus = f"+{didnumber.lstrip('+')}"
           query += f" AND (did_number LIKE '%{didnumber}%' OR did_number LIKE '%{didnumber_with_plus}%')"

        if call_status:
          query += f" AND disposition LIKE '%{call_status}%'"

        if forwarded_number:
           forwarded_with_plus = f"+{forwarded_number.lstrip('+')}"
           query += f" AND (forwarded_number LIKE '%{forwarded_number}%' OR forwarded_number LIKE '%{forwarded_with_plus}%')"
    
        query = query + " ORDER BY start_at DESC"
        logwrite(f"CDR List: {query}")
        cdrs = db.fetch_query(query)
        #logwrite(cdrs)
        new_date_query = "SELECT date(start_at) FROM cdr ORDER BY start_at ASC LIMIT 1;"
        new_date = db.fetch_query(new_date_query)
        new_date_value = new_date[0][0] if new_date else None
        
        base_url = "https://forwarding.tellipsis.com/api/getcallrecording"
        res = []
        for cdr in cdrs:
            used_minutes = 0
            if cdr[9] > 2 and cdr[10] == 'ANSWERED':
               billable_seconds = cdr[9]
               billable_minutes = math.ceil(billable_seconds/60)
               used_minutes = 2 * billable_minutes
            hangup_by = ""
            if cdr[21]:  
              if cdr[21].startswith('dialplan'):
                 hangup_by='APP'
              elif cdr[21] == cdr[19]:
                 hangup_by = 'CALLER'
              elif cdr[20] and cdr[21].split('/')[1].split('-')[0] == cdr[20].split('@')[1].split(',')[0]:
                 hangup_by = 'BUYER'
            
            res.append({
                        'accountcode': cdr[0],
                        'did_number': cdr[1],
                        'src': cdr[2],
                        'dst': cdr[3],
                        'clid': cdr[4],
                        'start_at': cdr[5],
                        'answer_at': cdr[6],
                        'end_at': cdr[7],
                        'duration': cdr[8],
                        'billsec': cdr[9],
                        'used_minutes':used_minutes,
                        'call_status': cdr[10],
                        'uniqueid': cdr[11],
                        'recording_path': f"{base_url}{cdr[12]}" if cdr[13] else None,
                        'user_id': cdr[13],
                        'campaign_name': cdr[14],
                        'forwarded_number':cdr[15],
                        'buyer_name':cdr[16],
                        'username':cdr[17],
                        'status' : cdr[18],
                        'incoming': cdr[19],
                        'outgoing': cdr[20],
                        'hangupsource': cdr[21],
                        'hangupby':hangup_by
                })
        return AppHelper.add_status_code({"status": 200, "data": res, "new": str(new_date_value) })
      except Exception as e:
        logwrite(f"Failed to fetch cdr record(s). Error: {str(e)}")
        return AppHelper.add_status_code({"status": 400, "message": "Failed to Fetch cdr record(s)"})
############  User CDR List ##############      
class UserAllCDR(Resource):
      @jwt_required()
      def post(self): #Fetch one record or multiple record
        #try:
             db = AppHelper.get_db()
             if not AppHelper.has_permission("list_usercdr",db):
                db.close_connection()
                return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
             user_id = get_jwt_identity() 
             #for serching
             data = request.get_json()

             caller_id = data.get('caller_id')
             from_date = data.get('from_date')
             to_date = data.get('to_date')
             didnumber = data.get('did_number')
             destination = data.get('destination')
             call_status = data.get('call_status')
             forwarded_number = data.get('forward_number')
             
             if not from_date:
                    from_date = datetime.now().date()
                    from_date = f"{from_date} 00:00:00"
             if not to_date:
                    to_date = datetime.now().date()
                    to_date = f"{to_date} 23:59:00"

             query = """SELECT accountcode, did_number, src, dst, clid, 
                               start_at, answer_at, end_at, duration, billsec, disposition as call_status, 
                               uniqueid, recording_path, user_id, campaign_name, forwarded_number, 
                               status, buyer_name,hangupsource,channel,dialstring
                        FROM cdr 
             """
             query = query + f" WHERE user_id='{user_id}' AND status != 'DID_SUSPENDED' "
             
             if caller_id:
                 caller_id_with_plus = f"+{caller_id.lstrip('+')}"
                 query += f" AND ((src like '%{caller_id}%' OR src like '%{caller_id_with_plus}%') OR (clid like '%{caller_id}%' OR clid like '%{caller_id_with_plus}%'))"
      
             if from_date and to_date:
                query += f" AND start_at BETWEEN '{from_date}' AND '{to_date}'"
    
             if didnumber:
                didnumber_with_plus = f"+{didnumber.lstrip('+')}"
                query += f" AND (did_number LIKE '%{didnumber}%' OR did_number LIKE '%{didnumber_with_plus}%')"
    
             if destination:
                query += f" AND dst = '{destination}'"
             
             if call_status:
                query += f" AND disposition = '{call_status}'"

             if forwarded_number:
                forwarded_with_plus = f"+{forwarded_number.lstrip('+')}"
                query += f" AND (forwarded_number LIKE '%{forwarded_number}%' OR forwarded_number LIKE '%{forwarded_with_plus}%')"

             query = query + " ORDER BY start_at DESC"
             logwrite(f"User CDR List: {query}")
             cdrs = db.fetch_query(query)
             #logwrite(cdrs)
             base_url = "https://forwarding.tellipsis.com/api/getcallrecording"
             res = []
             for cdr in cdrs:
                 hangup_by = ""
                 if cdr[18]:  
                   if cdr[18].startswith('dialplan'):
                      hangup_by='APP'
                   elif cdr[18] == cdr[19]:
                      hangup_by = 'CALLER'
                   elif cdr[20] and cdr[18].split('/')[1].split('-')[0] == cdr[20].split('@')[1].split(',')[0]:
                      hangup_by = 'BUYER'

                 res.append({
                               'accountcode': cdr[0],
                               'did_number': cdr[1],
                               'src': cdr[2],
                               'dst': cdr[3],
                               'clid': cdr[4],
                               'start_at': cdr[5],
                               'answer_at': cdr[6],
                               'end_at': cdr[7],
                               'duration': cdr[8],
                               'billsec': cdr[9],
                               'call_status': cdr[10],
                               'uniqueid': cdr[11],
                               'recording_path': f"{base_url}{cdr[12]}" if cdr[12] else None,
                               'user_id': cdr[13],
                               'campaign_name': cdr[14],
                               'forwarded_number':cdr[15],
                               'status': cdr[16],
                               'buyer_name':cdr[17],
                               'hangupby': hangup_by
                             })
             return AppHelper.add_status_code({"status":200,"data":res})
        #except Exception as e:
             logwrite(f"Failed to list cdr. Error: {str(e)}") 
             return AppHelper.add_status_code({"status":400, "message": "Failed to list user cdr record"})
class GetCallRecording(Resource):
      @jwt_required()
      def get(self,call_recording_path):

          file_path = os.path.join("/",call_recording_path)

          # Check if the file exists
          if os.path.exists(file_path) and os.path.isfile(file_path):
              return send_file(file_path, mimetype="audio/wav", as_attachment=True) 

          # URL of the file to download
          url = f'https://u427756.your-storagebox.de/{call_recording_path}'
          filename = os.path.basename(url) 
      
          # Username and password for HTTP Basic Authentication
          username = 'u427756'
          password = 'w642rdEUn3JwWUbd'
      
          # Make a GET request with HTTP Basic Authentication
          response = requests.get(url, auth=(username, password))
      
          # Check if the request was successful
          if response.status_code == 200:
             return send_file(
                io.BytesIO(response.content),
                mimetype='audio/wav',
                as_attachment=True,
                download_name=filename
            ) 
          else:
              return 'Failed to download file.', response.status_code

