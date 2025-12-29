from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import reqparse,Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from psycopg2 import IntegrityError  # Import IntegrityError for PostgreSQL

import csv
import psutil
import random
import io

class ImportDIDFromCSV(Resource):
    @jwt_required()
    def post(self):
        db = AppHelper.get_db()

        if not AppHelper.has_permission("bulk_import_did", db):
            db.close_connection()
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

        file = request.files.get('file')  # Update to match the field name in the form
    
        if not file:
            db.close_connection()
            return AppHelper.add_status_code({"status": 400, "message": "No file uploaded"})

        try:
            success_numbers = []
            failed_numbers = []
            stream = io.StringIO(file.stream.read().decode('UTF8'), newline=None)
            csv_reader = csv.reader(stream)
            next(csv_reader, None) #Skip header row
            
            for row in csv_reader:
                row += [''] * (8 - len(row))
                did_number = row[0].strip()
                username = row[1].strip()
                group_name = row[2].strip()
                ivr_authendication = row[3].strip() or None
                recording = row[4].strip() or None
                status = row[5].strip() or 't'
                description = row[6].strip() or None
                carrier_name = row[7].strip()

                user_id = None
                reseller_id = None
                redirect_group_id = None
                
                #Check for duplicate DID
                check_query = "SELECT id FROM rc_redirect_did WHERE didnumber = %s"
                existing_did = db.fetch_query(check_query, (did_number,))
                if existing_did:
                    failed_numbers.append(f"{did_number} (Duplicate)")
                    continue

                if username:
                    user_query = """
                    SELECT 
                        rcu.id AS user_id, 
                        rcu.reseller_id
                    FROM 
                        rc_users rcu
                    INNER JOIN 
                        rc_roles rcr 
                    ON 
                        rcu.role_id = rcr.id
                    WHERE 
                        rcu.username = %s;
                    """
                    user_result = db.fetch_query(user_query, (username,))

                    if user_result:
                        user_id = user_result[0][0]
                        reseller_id = user_result[0][1]
                # Validate Campaign Name if provided
                if group_name:
                    groups_query = """
                    SELECT id FROM rc_redirect_groups WHERE group_name = %s;
                    """
                    group_result = db.fetch_query(groups_query, (group_name,))
                    #logwrite(f"Campaign {group_result}")
                    if group_result:
                        redirect_group_id = group_result[0][0]
                        #logwrite(f"Group Id {group_result}")
                    else:
                        failed_numbers.append(did_number)
                        continue
                
                # Check for missing carrier_name
                if not carrier_name:
                    db.close_connection()
                    return AppHelper.add_status_code({"status": 400, "message": f"Carrier name required"})
                
                query = "INSERT INTO rc_redirect_did (didnumber, user_id, redirect_group_id, reseller_id, ivr_authendication, recording, status, description, carrier_name) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);"
                logwrite(f"Tesing DID {query}")
                result = db.execute_query(query, (did_number, user_id, redirect_group_id, reseller_id, ivr_authendication, recording, status, description, carrier_name))
                logwrite(f"Tesing Value DID {result}")
                if result:  # Check if insertion was successful
                    success_numbers.append(did_number)
                else:
                    failed_numbers.append(did_number)

            db.close_connection()

            if failed_numbers:
                return AppHelper.add_status_code({
                    "status": 200,
                    "message": "Bulk import partially successful",
                    "failed_numbers": failed_numbers,
                    "success_numbers": success_numbers
                })
            else:
                return AppHelper.add_status_code({
                    "status": 200,
                    "message": "Bulk import successful",
                    "success_numbers": success_numbers
                })

        except Exception as e:
            db.close_connection()
            return AppHelper.add_status_code({"status": 500, "message": f"Error processing file: {str(e)}"})
