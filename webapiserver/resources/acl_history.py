from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from datetime import datetime, timedelta


class ACLHistoryResource(Resource):

    @jwt_required()
    def get(self): 
        try:
            db = AppHelper.get_db()
            
            if not AppHelper.has_permission("list_acl_history", db):
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            # Get the current date
            current_date = datetime.now()

            # Get `from` and `to` date from query parameters, default to current date if not provided
            from_date = request.args.get('from', current_date.strftime('%Y-%m-%d'))
            to_date = request.args.get('to', current_date.strftime('%Y-%m-%d'))

            # Validate dates
            try:
                from_date = datetime.strptime(from_date, '%Y-%m-%d')
                to_date = datetime.strptime(to_date, '%Y-%m-%d') + timedelta(days=1) - timedelta(seconds=1)  # Include full day
            except ValueError:
                db.close_connection()
                return AppHelper.add_status_code({"status": 400, "message": "Invalid date format. Use YYYY-MM-DD."})

            # Build query with optional date filtering
            query = """
                SELECT id, ip, action, description, created_at
                FROM acl_history
                WHERE created_at BETWEEN %s AND %s
                ORDER BY created_at DESC
            """
            params = [from_date, to_date]
            print(params)

            # Execute the query
            results = db.fetch_query(query, params)

            # Structure the response
            res = [{'id': record[0], 'ip': record[1], 'action': record[2],
                    'description': record[3], 'created_at': record[4]} for record in results]

            db.close_connection()
            return AppHelper.add_status_code({"status": 200, "data": res})
        
        except Exception as e:
            logwrite(f"Failed to fetch ACL history. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to Fetch ACL History"})
