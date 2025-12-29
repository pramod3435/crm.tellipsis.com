from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import random
from datetime import datetime, timedelta


class AuditLog(Resource):
    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("list_carrier", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            # ✅ JSON body से data लो safely
            data = request.get_json(silent=True) or {}

            from_date = data.get('from_date')
            to_date = data.get('to_date')

            # ✅ Default values लगाओ (सही तरीके से)
            if not from_date:
                from_date = datetime.now().strftime('%Y-%m-%d 00:00:00')
            if not to_date:
                to_date = datetime.now().strftime('%Y-%m-%d 23:59:59')

            # ✅ अब query बनाओ
            query = f"""
                SELECT id, url, action, data, source_ip, created_at, user_id, user_name 
                FROM audit_logs 
                WHERE created_at BETWEEN '{from_date}' AND '{to_date}'
                ORDER BY id DESC
            """
            logwrite(query)

            rslt_audit_log = db.fetch_query(query)

            res = []
            for log in rslt_audit_log:
                detail = {
                    'id': log[0],
                    'url': log[1],
                    'action': log[2],
                    'data': log[3],
                    'source_ip': log[4],
                    'created_at': log[5],
                    'user_id': log[6],
                    'user_name': log[7]
                }
                res.append(detail)

            return AppHelper.add_status_code({"status": 200, "data": res})

        except Exception as e:
            logwrite(f"Failed to fetch audit logs. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal server error"})

        finally:
            db.close_connection()


