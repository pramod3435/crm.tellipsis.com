from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from datetime import datetime
import random

###### MONTHLY USED MINUTES FOR PARTICULAR USER ######
class MonthlyMinutes(Resource):
    @jwt_required()
    def get(self):
            db = AppHelper.get_db()
        #try:
            if not AppHelper.has_permission("list_did", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            start_date = datetime(datetime.now().year, datetime.now().month, 1).strftime('%Y-%m-%d')
            end_date = datetime.now().strftime('%Y-%m-%d')
            
            query = f"""
                SELECT r.username, SUM(c.billsec) as total_billsec, ROUND(SUM(c.billsec) / 60) as monthly_minutes
                FROM cdr c
                LEFT JOIN rc_users r ON c.user_uuid = r.id
                WHERE c.start_at BETWEEN '{start_date}' AND '{end_date}' AND user_uuid IS NOT NULL
                GROUP BY r.username
                ORDER BY r.username DESC
            """
            #print("Generated Query:", query)
            montlyminute = db.fetch_query(query)
            if not isinstance(montlyminute, list):
                return AppHelper.add_status_code({"status": 500, "message": "Query failed or returned unexpected result"})
            res = [
                {
                    'username': minute[0],
                    'total_billsec': minute[1],
                    'monthly_minutes': minute[2],
                    'start_date': start_date,
                    'end_date': end_date
                }
                for minute in montlyminute
            ]
            return AppHelper.add_status_code({"status": 200, "data": res})
        #except Exception as e:
         #   return AppHelper.add_status_code({"status": 500, "message": str(e)})
        
        #finally:
         #   db.close_connection()

##### TOTAL USED MINUTES #####
class TotalusedMinutes(Resource):
    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("list_did", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            data = request.get_json()
            from_date = data.get('from_date')
            to_date = data.get('to_date')
            
            # Validate the input dates
            if not from_date or not to_date:
                return AppHelper.add_status_code({"status": 400, "message": "Both from_date and to_date are required"})
            
            # Query to calculate the total billsec for the specified date range
            query = f"""
                SELECT SUM(billsec) as total_billsec
                FROM cdr 
                WHERE start_at BETWEEN '{from_date}' AND '{to_date}'
            """
            #print("Generated Query:", query)
            result = db.fetch_query(query)
            
            if not isinstance(result, list) or not result:
                return AppHelper.add_status_code({"status": 500, "message": "Query failed or returned unexpected result"})
            
            total_billsec = result[0][0] if result[0][0] is not None else 0
            total_minutes = round(total_billsec / 60)
            
            res = {
                'from_date': from_date,
                'to_date': to_date,
                'total_billsec': total_billsec,
                'total_minutes': total_minutes
            }
            return AppHelper.add_status_code({"status": 200, "data": res})
        except Exception as e:
            return AppHelper.add_status_code({"status": 500, "message": str(e)})
        finally:
            db.close_connection()

########  TOTAL MINUTES #######
class TotalMinutes(Resource):
    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        try:
            # Check permissions
            if not AppHelper.has_permission("list_did", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            data = request.get_json()
            user_id = data.get('user_id')
            from_date = data.get('from_date')
            to_date = data.get('to_date')
            
            # Construct the base query
            query = f"""
                SELECT u.username, u.id AS user_id, SUM(b.topup) as total_add_minutes
                FROM rc_billing_history b
                JOIN rc_users u ON b.user_id = u.id
            """
            
            # Add conditions based on provided data
            conditions = []
            if from_date and to_date:
                conditions.append(f"b.added_date BETWEEN '{from_date}' AND '{to_date}'")
            if user_id:
                conditions.append(f"u.id = '{user_id}'")
            
            # Append conditions to the query if there are any
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
                
            query += " GROUP BY u.username, u.id"
            
            print("Total Minutes Query:", query)
            result = db.fetch_query(query)
            
            if not isinstance(result, list) or not result:
                return AppHelper.add_status_code({"status": 500, "message": "Query failed or returned unexpected result"})
               
            res = []
            for row in result:
                username = row[0]
                user_id = row[1]
                total_add_minutes = row[2] if row[2] is not None else 0
                res.append({
                    'username': username,
                    'user_id': user_id,
                    'total_add_minutes': round(total_add_minutes)
                })
            
            return AppHelper.add_status_code({"status": 200, "data": res})
            
        except Exception as e:
            return AppHelper.add_status_code({"status": 500, "message": str(e)})
        
        finally:
            db.close_connection()

########  TOTAL MINUTES #######
class TotalAddMinutes(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        try:
            # Check permissions
            if not AppHelper.has_permission("list_did", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            # Construct the base query
            query = f"""
                SELECT SUM(topup) as total_add_minutes
                FROM rc_billing_history
            """
            print("Generated Query:", query)
            result = db.fetch_query(query)
            
            if not isinstance(result, list) or not result:
                return AppHelper.add_status_code({"status": 500, "message": "Query failed or returned unexpected result"})    
            total_add_minutes = result[0][0] if result[0][0] is not None else 0
            res = {
                'total_add_minutes': total_add_minutes
            }
            return AppHelper.add_status_code({"status": 200, "data": res})   
            
        except Exception as e:
            return AppHelper.add_status_code({"status": 500, "message": str(e)})
        
        finally:
            db.close_connection()
         

    