from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import reqparse,Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import psutil
import random

# sample table
"""
CREATE TABLE public.rc_callerid_block (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    type varchar,
    details varchar,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT true
);

"""

class AdminReportCallBlock(Resource):
    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("create_calleridblock", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()
            logwrite(f"Data print: {data}")
            if not isinstance(data, list):
                db.close_connection()
                return AppHelper.add_status_code({"status": 400, "message": "Input data must be a list of dictionaries"})
            
            response_messages = []
            for entry in data:
                if 'user_id' not in entry:
                    response_messages.append({"status": 400, "message": "user_id field is missing", "entry": entry})
                    continue
                if 'details' not in entry or not isinstance(entry['details'], list):
                    response_messages.append({"status": 400, "message": "details field is missing or not a list", "entry": entry})
                    continue
                if 'type' not in entry:
                    response_messages.append({"status": 400, "message": "type field is missing", "entry": entry})
                    continue
                if entry['type'] not in ["CallerID", "AreaCode"]:
                    response_messages.append({"status": 400, "message": "Unknown type", "entry": entry})
                    continue

                description = entry.get('description')
                existing_details = []
                saved_details = []

                for detail in entry['details']:
                    query = "SELECT COUNT(*) FROM rc_callerid_block WHERE details = %s AND type = %s"
                    result = db.fetch_query(query, (detail, entry['type']))
                    if result[0][0] > 0:
                        existing_details.append(detail)
                    else:
                        insert_query = """
                            INSERT INTO rc_callerid_block (user_id, type, details, description)
                            VALUES (%s, %s, %s, %s) RETURNING id
                        """
                        values = (entry['user_id'], entry['type'], detail, description)
                        logwrite(f"call block: {values}")
                        db.execute_query(insert_query, values)
                        saved_details.append(detail)

                if existing_details:
                    existing_details_str = ", ".join(existing_details)
                    response_messages.append({"status": 200, "message": f"Details already exist and were skipped: {existing_details_str}", "entry": entry})
                else:
                    response_messages.append({"status": 200, "message": "Caller ID blocks created successfully", "entry": entry})

            return AppHelper.add_status_code({"status": 200, "data": response_messages})

        except Exception as e:
            return AppHelper.add_status_code({"status": 500, "message": str(e)})

        finally:
            db.close_connection()

##user caller id block
class UserReportCallBlock(Resource):
    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("create_usercalleridblock", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()
            user_id = get_jwt_identity()

            if not isinstance(data, list):
                db.close_connection()
                return AppHelper.add_status_code({"status": 400, "message": "Input data must be a list of dictionaries"})
            
            response_messages = []
            for entry in data:
                if 'details' not in entry or not isinstance(entry['details'], list):
                    response_messages.append({"status": 400, "message": "details field is missing or not a list", "entry": entry})
                    continue
                if 'type' not in entry:
                    response_messages.append({"status": 400, "message": "type field is missing", "entry": entry})
                    continue
                if entry['type'] not in ["CallerID", "AreaCode"]:
                    response_messages.append({"status": 400, "message": "Unknown type", "entry": entry})
                    continue

                description = entry.get('description')
                existing_details = []
                saved_details = []

                for detail in entry['details']:
                    query = "SELECT COUNT(*) FROM rc_callerid_block WHERE details = %s AND type = %s"
                    result = db.fetch_query(query, (detail, entry['type']))
                    if result[0][0] > 0:
                        existing_details.append(detail)
                    else:
                        insert_query = """
                            INSERT INTO rc_callerid_block (user_id, type, details, description)
                            VALUES (%s, %s, %s, %s) RETURNING id
                        """
                        values = (user_id, entry['type'], detail, description)
                        logwrite(f"call block: {values}")
                        db.execute_query(insert_query, values)
                        saved_details.append(detail)

                if existing_details:
                    existing_details_str = ", ".join(existing_details)
                    response_messages.append({"status": 200, "message": f"Details already exist and were skipped: {existing_details_str}", "entry": entry})
                else:
                    response_messages.append({"status": 200, "message": "Caller ID blocks created successfully", "entry": entry})

            return AppHelper.add_status_code({"status": 200, "data": response_messages})

        except Exception as e:
            return AppHelper.add_status_code({"status": 500, "message": str(e)})

        finally:
            db.close_connection()
 


