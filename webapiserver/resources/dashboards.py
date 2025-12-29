from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
import sys
sys.path.append('/usr/local/src/ringoncore/')   # TODO
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import psutil
import random
from datetime import datetime, timedelta

#api.add_resource(generate_ACD_ASR_chart, '/generate_ACD_ASR_chart')
'''
      start_at       | duration | disposition 
---------------------+----------+-------------
 2024-04-28 13:20:27 |        0 | NO ANSWER
 2024-04-29 10:01:47 |        0 | FAILED
 2024-04-29 10:02:03 |        8 | NO ANSWER
 2024-04-30 10:34:00 |       18 | ANSWERED
 2024-05-01 10:50:23 |       12 | ANSWERED

'''
class GenerateACDASRchart(Resource):
    @jwt_required()
    def get(self):
        try:
            # Obtain the database connection
            db = AppHelper.get_db()

            # Fetch user_id from JWT identity
            user_id = get_jwt_identity()
            
            # Calculate the date range for the past 30 days
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=60)
            
            start_date_str = start_date.strftime('%Y-%m-%d 00:00:00')
            end_date_str = end_date.strftime('%Y-%m-%d 00:00:00')
            
            logwrite(f"start_date : {start_date}")

            # Calculate the date range for the past 30 days using PostgreSQL's CURRENT_DATE
            '''query = f"""
                SELECT start_at, duration, disposition FROM cdr where user_id = '{user_id}' AND start_at >= '2024-03-18 00:00:00' AND start_at < '2024-05-19 00:00:00'
            """
            '''
            
            query = f"""
            SELECT start_at, duration, disposition
            FROM cdr
            WHERE user_uuid = '{user_id}'
              AND start_at >= '{start_date_str}'
              AND start_at < '{end_date_str}'
            """
        

            # Execute the query with parameters
            logwrite(f"Query for ACD ASR Chart : {query}")
            call_data = db.fetch_query(query)
            #logwrite(f"Data for ACD ASR Chart : {call_data}")
            

            # Dictionary to hold statistics by date
            stats_by_date = {}
            logwrite(f"TOTAL RECS : {len(call_data)}")    
            # Process each record
            for record in call_data:
                #logwrite(f"recordrecord : {record}")
                #(datetime.datetime(2024, 5, 7, 11, 43, 54), 0, 'ANSWERED')
                start_at, duration, disposition = record

                # Ensure start_at is converted to datetime if it's a string
                if isinstance(start_at, str):
                    start_at = datetime.strptime(start_at, '%Y-%m-%d %H:%M:%S')

                date = start_at.date()
                logwrite(f"date : {date}")
                if date not in stats_by_date:
                    stats_by_date[date] = {
                        'total_duration': 0,
                        'answered_calls': 0,
                        'total_calls': 0
                    }

                stats_by_date[date]['total_calls'] += 1
                if disposition == 'ANSWERED':
                    stats_by_date[date]['answered_calls'] += 1
                    stats_by_date[date]['total_duration'] += duration
            logwrite(f"stats_by_datestats_by_date : {stats_by_date}")
            # Prepare the result list
            data = []
            current_date = datetime.utcnow() - timedelta(days=60)
            logwrite(f"current_datecurrent_date : {current_date}")
            while current_date <= datetime.utcnow():
                stats = stats_by_date.get(current_date.date(), {
                    'total_duration': 0,
                    'answered_calls': 0,
                    'total_calls': 0
                })

                total_calls = stats['total_calls']
                answered_calls = stats['answered_calls']
                total_duration = stats['total_duration']
                logwrite(f"answered_callsanswered_calls : {answered_calls}")
                # Calculate ACD
                acd = (total_duration / answered_calls) if answered_calls > 0 else 0

                # Calculate ASR
                asr = (answered_calls / total_calls) * 100 if total_calls > 0 else 0
                logwrite(f"acdacdacd: {acd}")
                # Append to data list
                data.append({
                    'date': current_date.strftime('%Y-%m-%d'),
                    'total_duration': total_duration,
                    'answered_calls': answered_calls,
                    'total_calls': total_calls,
                    'acd': round(acd, 2),
                    'asr': round(asr, 2)
                })

                current_date += timedelta(days=1)

            return AppHelper.add_status_code({"status": 200, "data": data})

        except Exception as e:
            logwrite(f"Failed to compute ACD ASR stats. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to generate ACD ASR data"})



#api.add_resource(UserExtnLimitStat, '/user_extnlimit_stats')
class UserExtnLimitStat(Resource):
    @jwt_required()
    def get(self):
        try:
            db = AppHelper.get_db()
            user_id = get_jwt_identity()

            query = """SELECT username, extensions_limit, reseller_id 
                  FROM rc_users
                    """
            if AppHelper.is_reseller(db):
                user_id=get_jwt_identity()
                query = query + f" WHERE reseller_id={user_id}"
            logwrite(f"GET USER LIST QUERY : {query}")
            user_records = db.fetch_query(query)

            res = [{'username': record[0], 'extensions_limit': record[1]} for record in user_records]

            return AppHelper.add_status_code({"status": 200, "data": res})

        except Exception as e:
            logwrite(f"Failed to list users. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to list users"})

class BillingStats(Resource):
    @jwt_required()
    def get(self):
        try:
            db = AppHelper.get_db()
            #if not AppHelper.has_permission("list_billingstats", db):
            #    db.close_connection()
            #    return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            user_id = get_jwt_identity()
            billing_id = request.args.get('billing_id')
            query = """SELECT * FROM rc_billing"""
            query += f" WHERE user_id=4"

            if billing_id:
                query += f" AND id={billing_id}"

            query += " ORDER BY id"
            billing_records = db.fetch_query(query)

            res = [{'id': record[0], 'user_id': record[1], 'total_used_minutes': record[2],
                    'total_minutes': record[3], 'remaining_minutes': record[4], 'roundoff_minutes': record[5],
                    'billing_type': record[6], 'call_type': record[7], 'is_active': record[8],
                    'created_date': record[9]} for record in billing_records]

            return AppHelper.add_status_code({"status": 200, "data": res})

        except Exception as e:
            logwrite(f"Failed to list billing records. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to list billing records"})

            
#Example stats:
'''   
'CPU Usage (%)': 0.1, 
'Memory Usage (%)': 3.1, 
'Used Memory (MB)': 502833, 
'Total Memory (MB)': 32858120, 
'Disk Usage (%)': 12.5, 
'Used Disk Space (MB)': 28896673, 
'Total Disk Space (MB)': 241640574}
'''
#######
class ServerStats(Resource):

    @jwt_required()
    def get(self): #Fetch server stats 
        try:
            cpu_usage_percent = psutil.cpu_percent(interval=1)
            memory_info = psutil.virtual_memory()
            total_memory = memory_info.total // (1024 * 1024)  # Convert bytes to MB
            used_memory = memory_info.used // (1024 * 1024)   # Convert bytes to MB
            memory_usage_percent = memory_info.percent
            disk_info = psutil.disk_usage('/')
            total_disk_space = disk_info.total // (1024 * 1024)  # Convert bytes to MB
            used_disk_space = disk_info.used // (1024 * 1024)   # Convert bytes to MB
            disk_usage_percent = disk_info.percent

            stats = {
                "cpu_usage_per": cpu_usage_percent,
                "disk_usage_per": memory_usage_percent,
                "memory_usage_per": disk_usage_percent ,
                "total_disk_space": total_memory,
                "total_memory": used_memory,
                "used_disk_space": used_disk_space,
                "total_disk_space": total_disk_space,
            }

            return AppHelper.add_status_code({"status": 200, "data": stats})

        except Exception as e:
            logwrite(f"Failed to fetch server statistics. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to fetch server statistics"})

## Audit logs API
class AuditLogs(Resource):
    @jwt_required()
    def get(self):
        try:
            db = AppHelper.get_db()
            #user_id = get_jwt_identity()
            #audit_logs = db.fetch_query("SELECT * FROM rc_audit_logs ORDER BY log_id DESC", (user_id,))
            user_id = request.args.get('user_id')
            logwrite(f"inside get audit logs for user  : {user_id}")
            query = """SELECT * FROM rc_audit_logs """
            if user_id:    # if request is for specific user           
                if AppHelper.is_reseller(db):  # is he reseller? then get user stuff too
                    reseller_users = db.fetch_query("SELECT id FROM rc_users where  reseller_id= %s", (user_id,))
                    query = query + f" WHERE id in %s", (reseller_users,)
                    logwrite(f"1 query : {query}")
                else:
                    query = query + f" WHERE user_id={user_id}"
            else: #not specific request.. so fetch all for superadmin/admins
                user_id = get_jwt_identity()
                if AppHelper.is_reseller(db):
                    reseller_users = db.fetch_query("SELECT id FROM rc_users where  reseller_id= %s", (user_id,))
                    #list_of_users = [list(t) for t in reseller_users]
                    #users_list = [item for sublist in list_of_users for item in sublist]
                    ids = tuple(user[0] for user in reseller_users)
                    query = query + f" WHERE user_id in %s" % (ids,)
                    logwrite(f"2 query : {query}")

            query = query + f" ORDER BY event_date || ' ' || event_time DESC"
            logwrite(f"GET audit logs for user or reseller query : {query}")
            audit_logs = db.fetch_query(query)
            res = [{
                'log_id': log[0],
                'event_type': log[1],
                'event_date': log[2].strftime('%Y-%m-%d'),
                'event_time': log[3].strftime('%H:%M:%S'),
                'user_id': log[4],
                'username': log[5],
                'ip_address': log[6],
                'event_details': log[7],
                'application_type': log[8],
                'misc': log[9]
            } for log in audit_logs]
            return AppHelper.add_status_code({"status": 200, "data": res})
        except Exception as e:
            logwrite(f"Failed to fetch audit logs. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to fetch audit logs"})
        finally:
          db.close_connection()

class UserCallsHeatmapChart(Resource):
    @jwt_required()
    def get(self):
        try:
            db = AppHelper.get_db()
            user_id = get_jwt_identity()
            query = """
                SELECT EXTRACT(HOUR FROM start_at) AS hour, 
                       EXTRACT(DOW FROM start_at) AS day_of_week, 
                       COUNT(*) AS call_count
                FROM cdr
            """
            query = query + f" WHERE user_uuid='{user_id}'"
            query = query + " GROUP BY hour, day_of_week"
            query = query + " ORDER BY hour, day_of_week"
            
            logwrite(f"Query for UserCallsHeatmapChart : {query}")
            
            heatmap_records = db.fetch_query(query)

            heatmap_data = [{'hour': record[0], 'day_of_week': record[1], 'call_count': record[2]} for record in heatmap_records]

            return AppHelper.add_status_code({"status": 200, "data": heatmap_data})

        except Exception as e:
            logwrite(f"Failed to fetch heatmap data. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to fetch heatmap data"})
        finally:
            db.close_connection()

class GetCallsSummary(Resource):
      @jwt_required()
      def get(self):
          db = AppHelper.get_db()
          user_id = get_jwt_identity()
          cond = "";
          if AppHelper.is_user(db):
             cond = f"AND user_uuid={user_id}"

          response = { 
                 'Answered': 0,
                 'Missed' : 0,
                 'Total' : 0
          }
          
          query = f"""
                SELECT COUNT(DISTINCT uniqueid) 
                FROM cdr 
                WHERE hangup_reason = 'ANSWERED' 
                AND DATE(start_at) = CURRENT_DATE 
                {cond}
          """

          res = db.fetch_query(query)
          response['Answered'] = res[0][0]

          query = f"""
                SELECT COUNT(DISTINCT uniqueid) 
                FROM cdr 
                WHERE hangup_reason = 'NO ANSWER' 
                AND DATE(start_at) = CURRENT_DATE 
                {cond}
          """
          
          res = db.fetch_query(query)
          response['Missed'] = res[0][0]
          
          response['Total'] = response['Answered'] + response['Missed'] 

          return AppHelper.add_status_code({"status": 200, "data": response})

                    
             
          
