import json
from datetime import datetime
from flask import request
from libs.db import DatabaseConnection
from libs.logfile import logwrite
from libs.app_helper import AppHelper


def get_source_ip():
    """Returns the real client IP, accounting for reverse proxies like Nginx."""
    if request.headers.get('X-Forwarded-For'):
        return request.headers['X-Forwarded-For'].split(',')[0].strip()
    elif request.headers.get('X-Real-IP'):
        return request.headers['X-Real-IP']
    else:
        return request.remote_addr

def log_audit_entry(url, action, data_dict):
    """Logs an audit entry to the database using the shared DB handler."""
    db = DatabaseConnection()
    if not db.connect():
        return False

    try:
        source_ip = get_source_ip()
        data_json = json.dumps(data_dict or {}, default=str)

        user_id,user_name = AppHelper.get_username(db)
        
        query = """
            INSERT INTO audit_logs (url, action, data, source_ip,user_id,user_name)
            VALUES (%s, %s, %s, %s,%s,%s)
        """
        values = (url, action, data_json, source_ip,user_id,user_name)
        db.execute_query(query, values)
    except Exception as e:
        logwrite(f"Audit log insert failed: {e}")
    finally:
        db.close_connection()

