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

class UserCallBlock(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        try:
            # Check user permission
            if not AppHelper.has_permission("list_usercalleridblock", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            user_id = get_jwt_identity()  # Get user_id from the JWT token
            
            # Base query with parameterized SQL to prevent SQL injection
            query = """SELECT rcb.id, rc_users.username, rcb.type, rcb.details, rcb.description, rcb.is_active
                       FROM rc_callerid_block rcb
                       LEFT JOIN rc_users ON rcb.user_id = rc_users.id
                       WHERE rcb.user_id = %s"""
            
            # Debugging purpose: printing the query with placeholders
            print(query % user_id)
            
            # Fetch records using parameterized query
            records = db.fetch_query(query, (user_id,))
            
            # Process records into a structured response
            res = [{'id': record[0], 'username': record[1], 'type': record[2], 'details': record[3],
                    'description': record[4], 'is_active': record[5]} for record in records]
            
            return AppHelper.add_status_code({"status": 200, "data": res})
        
        except Exception as e:
            print(f"Failed to fetch user call block records. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to fetch records"})
        
        finally:
            db.close_connection()  # Ensure the database connection is closed

    @jwt_required()
    def post(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("create_usercalleridblock", db):
           return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

        data = request.get_json()
        user_id = get_jwt_identity()

        if 'details' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "number to block field is missing"})

        if 'type' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "type field is missing"})

        if data['type'] not in ["CallerID", "AreaCode"]:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "Unknown type"})

        description = None
        if data['description']:
           description = data['description']
        
        is_active = None
        if data['is_active']:
           is_active = data['is_active']
   
        # Check the duplication entry
        query = f"SELECT COUNT(*) FROM rc_callerid_block WHERE details = '{data['details']}' AND type='{data['type']}' AND user_id={user_id}"
        result = db.fetch_query(query)
        if result[0][0] > 0:
            return AppHelper.add_status_code({"status": 400, "message": "number with type already exists"})

        # Insert new caller ID block
        query = """
            INSERT INTO rc_callerid_block (user_id,type,details,description,is_active)
            VALUES (%s, %s, %s, %s, %s) RETURNING id
        """
        values = (user_id,data['type'], data['details'],description,is_active)
        
        resp = db.execute_query(query,values)
        logwrite(f"{values}")
        if(resp):
          return AppHelper.add_status_code({"status":200,"message":"Callerid block created successfully"})
        else:
          return AppHelper.add_status_code({"status": 400, "message": "Record creation failed"})
 
    @jwt_required()
    def put(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("update_usercalleridblock", db):
           return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

        data = request.get_json()
        user_id = get_jwt_identity()

        if 'id' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "id field is missing"})

        id = data['id']
        update_query = "UPDATE rc_callerid_block SET "
        update_values = []
        if 'type' in data:
            update_values.append(f"type = '{data['type']}'")
        if 'details' in data:
            update_values.append(f"details = '{data['details']}'")
        if 'description' in data:
            update_values.append(f"description = '{data['description']}'")
        if 'is_active' in data:
            update_values.append(f"is_active = '{data['is_active']}'")

        if not update_values:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "No valid fields to update"})

        update_query += ', '.join(update_values)
        update_query += f" WHERE user_id={user_id} AND id={id}"

        if db.execute_query(update_query):
           return AppHelper.add_status_code({"status": 200, "message": "Updated successfully"})
        else:
              return AppHelper.add_status_code({"status": 300, "message": "Updation Failed"})
        #except Exception as e:
        #    logwrite(f"Failed to update user. Error: {str(e)}")
        #    return AppHelper.add_status_code({"status":400, "message": "Failed to update user"})

    @jwt_required()
    def delete(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("delete_usercalleridblock", db):
           return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

        data = request.get_json()
        user_id = get_jwt_identity()
        if 'id' not in data:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "id field is missing"})

        record_id = data['id']
        query = f"DELETE FROM rc_callerid_block WHERE user_id={user_id} AND id={record_id}"
        if db.execute_query(query):
           return AppHelper.add_status_code({"status": 200, "message": "Record Deleted successfully"})
        else:
           return AppHelper.add_status_code({"status": 300, "message": "Record Deletion Failed"})


