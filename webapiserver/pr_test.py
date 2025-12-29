#!/usr/bin/env python3
from flask_cors import CORS,cross_origin
from flask import Flask, request, jsonify,Response
from flask_restful import Resource, Api
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from threading import Thread
from werkzeug.security import generate_password_hash,check_password_hash
from pprint import pprint
from dotenv import load_dotenv
load_dotenv()

import redis

import json
import base64
import time
import re
from libs.logfile import logwrite
from datetime import datetime
import bcrypt
import csv
import psutil
import random
import string

from libs.permissions_manager import PermissionsManager
from libs.db import DatabaseConnection
from libs.app_helper import AppHelper
from resources.login import Login
from resources.login import Logout
from resources.users import UserResource

from resources.callbarging import CallBarge
from resources.extensions import ExtensionResource
from resources.extensions import GetUserExtensions 
from resources.extensions import GetUserProfileExtensions
from resources.user_extensions import UserExtensionResource

from resources.queues import GetUserProfileQueues
from resources.queues import QueueResource 
from resources.queues import GetUserQueues
from resources.queue_members import QueueMemberResource 
from resources.user_queue_members import UserQueueMemberResource 
from resources.user_queues import UserQueueResource 

from resources.user_call_block import UserCallBlock
from resources.admin_call_block import AdminCallBlock 
from resources.admin_report_call_block import AdminReportCallBlock
from resources.dashboards import ServerStats
from resources.dashboards import BillingStats
from resources.dashboards import UserCallsHeatmapChart

from resources.dashboards import UserExtnLimitStat
from resources.dashboards import AuditLogs

from resources.billing import BillingResource
from resources.billing import UserBillingResource 
from resources.billing import ResellerBillingResource
#from resources.carrier import CarrierResource
from resources.docuploadfile import FileUploadResource
from resources.monthly_minutes import MonthlyMinutes
from resources.monthly_minutes import TotalusedMinutes
from resources.monthly_minutes import TotalMinutes
from resources.monthly_minutes import TotalAddMinutes
from resources.profile import ChangeProfilePassword

#from resources.invoice import InvoiceGenerate


from resources.cdr import GetAllCDR
from resources.cdr import UserAllCDR
from resources.cdr import GetCallRecording

from resources.diduploadfile import ImportDIDFromCSV
from resources.didresource import DIDResource
from resources.didsuspended import DidSuspend
from resources.didresource import UserDidResource
#from resources.didresource import DIDUnAssign
#from resources.didresource import DIDAssign
from resources.didresource import GetUserDid 
from resources.didresource import GetUserProfileDid

from resources.acl import AddressControlList

from resources.recording import RecordingResource
from resources.recording import GetRecording #get ivr recording files
from resources.user_recording import GetUserRecording #get ivr recording files

from resources.moh import MohResource
from resources.moh import GetUserRecordings
from resources.moh import GetUserMoh 

from resources.usermoh import UserMohResource
from resources.usermoh import GetUserProfileRecordings
from resources.usermoh import GetUserProfileMoh 

from resources.user_recording import UserRecordingResource

from resources.billing_history import BillingHistoryResources
from resources.user_billing_history import UserBillingHistory
from resources.user_profile import UserProfile

load_dotenv() #load the .env file 
app = Flask(__name__)
app.config['SECRET_KEY'] = '004f2af45d3a4e161a7dd2d17fdae47f'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = 3600 * 10 # Token expiration time in seconds (10 hour) - Change as needed
app.config['JWT_TOKEN_LOCATION'] = ['headers', 'cookies']
app.config['JWT_COOKIE_CSRF_PROTECT'] = False  # Set to True if CSRF protection is needed
app.config['DEBUG'] = True

#CORS(app)
api = Api(app)
jwt = JWTManager(app)
#socketio = SocketIO(app,cors_allowed_origins="*")
#CORS(app, resources={r"/*": {"origins": "*.dev.ringoncore.com"}})
CORS(app, resources={r"/*": {"origins": "*"}})

class DisableUserExtensionResource(Resource):
    
    @jwt_required()
    def post(self): #Create a User
        try:                        
            data = request.get_json()

            if not "is_active" in data:
               return AppHelper.add_status_code({"status":403,"message":"Missing is_active mandatory field"})
            
            if not "extension" in data:
               return AppHelper.add_status_code({"status":403,"message":"Missing extension mandatory field"})
          
            extension = data['extension']
            is_active = data['is_active']

            #Check if the username already exists
            query = f"SELECT COUNT(*) FROM subscriber WHERE username = '{extension}'"
            result = db.fetch_query(query)

            if result[0][0] <= 0:
                db.close_connection()
                return AppHelper.add_status_code({"status":400, "message": "Extension no found"})

            # Insert the user 
            query=f"UPDATE subscriber subscriber SET active={is_active}"
            resp = db.execute_query(query)
            db.close_connection()
            return AppHelper.add_status_code({"status":200, "message": "Extension updated successfully."})
        except Exception as e:
            print(f"Failed to update extension. Error: {str(e)}") 
            return AppHelper.add_status_code({"status":400, "message": "Failed to update extension"})


class RoleResource(Resource):

    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_role",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        role_id = request.args.get('role_id')
        query = "SELECT  id,name,description FROM rc_roles"
        if role_id: #get the particular role details
           query = query + f" WHERE id={role_id}"
        query = query + " ORDER BY id"
        roles = db.fetch_query(query)
        res = [{'id': role[0],'name':role[1],'description':role[2]} for role in roles]
        return AppHelper.add_status_code({"status":200,"data":res})

    @jwt_required()
    def post(self): #Create a role
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_role",db):
               return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
            data = request.get_json()
            name = data['name']
            description = data['description']
            is_active = data['is_active']

            # Check if the username already exists
            query = f"SELECT COUNT(*) FROM rc_roles WHERE name = '{name}'"
            result = db.fetch_query(query)

            if result[0][0] > 0:
                db.close_connection()
                return AppHelper.add_status_code({"status":400, "message": "Role name Already Exists"})

            # Insert the user 
            query=f"""INSERT INTO rc_roles(name,description,is_active)
                      VALUES ('{name}','{description}','{is_active}')
                   """
            resp = db.execute_query(query)
            db.close_connection()
            return AppHelper.add_status_code({"status":200, "message": "Role created successfully."})
        except Exception as e:
            logwrite(f"Failed to create user. Error: {str(e)}") 
            return AppHelper.add_status_code({"status":400, "message": "Failed to create role"})

    @jwt_required()
    def put(self): #Update Record
        try:
           db = AppHelper.get_db()
           if not AppHelper.has_permission("update_role",db):
              db.close_connection()
              return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
           data = request.get_json()
    
           update_query = "UPDATE rc_roles SET "
           update_values = []
    
           if 'role_id' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "Role id field is missing"})
    
           if 'description' in data:
               update_values.append(f"description='{data['description']}'")
    
           if 'is_active' in data:
               update_values.append(f"is_active = '{data['is_active']}'")
    
           if not update_values:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "No valid fields to update"})
    
           role_id = data['role_id']
           update_query += ', '.join(update_values)
           update_query += f" WHERE id = {role_id}"
    
           if db.execute_query(update_query):
              return AppHelper.add_status_code({"status": 200, "message": "Role updated successfully"})
           else:
              return AppHelper.add_status_code({"status": 300, "message": "Role updation Failed"})
        except Exception as e:
           logwrite(f"Failed to update user. Error: {str(e)}")
           
class ChangePassword(Resource):
    def post(self):
        try:
            data = request.get_json()
            username = data['username']
            old_password = data['old_password']
            new_password = data['new_password']

            db_connection = DatabaseConnection(host=DB_HOST, database=DB_DATABASE, user=DB_USER, password=DB_PASSWORD, port=DB_PORT)
            db_connection.connect()

            # Check if the user exists
            query_user_exists = f"SELECT user_uuid, password, salt FROM v_users WHERE username = '{username}';"
            result_user_exists = db_connection.fetch_query(query_user_exists)

            if result_user_exists[0][0] == 0:
                db_connection.close_connection()
                return jsonify({"status": "400", "message": f"User with username '{username}' not found"})

            user_uuid, stored_hashed_password, salt = result_user_exists[0]

            # Verify old password using salt
            hashed_old_password_to_check = bcrypt.hashpw(old_password.encode('utf-8'), salt.encode('utf-8'))

            if hashed_old_password_to_check.decode('utf-8') != stored_hashed_password:
                db_connection.close_connection()
                return jsonify({"status": "400", "message": "Old Password does not match"})

            # Change the user's password
            new_hashed_password = bcrypt.hashpw(new_password.encode('utf-8'), salt.encode('utf-8'))
            update_pass_query = f"UPDATE v_users SET password = '{new_hashed_password.decode('utf-8')}' WHERE username = '{username}';"
            db_connection.execute_query(update_pass_query)

            db_connection.close_connection()

            return jsonify({"status": "200", "message": "Changed password successfully."})

        except Exception as e:
            return jsonify({"status": "400", "message": "Exception in change password"})



# New class for creating DIDs from CSV
class CreateDIDFromCSV(Resource):
    def post(self):
        try:
            # Get the uploaded CSV file from the request
            csv_file = request.files['file']
            
            if not csv_file or not csv_file.filename.endswith('.csv'):
                return jsonify({"status": "400", "message": "Invalid or missing CSV file"}), 400

            # Read the entire content of the file into memory
            csv_content = csv_file.read().decode('utf-8')

            # Use StringIO to create a file-like object from the in-memory content
            from io import StringIO
            csv_data = csv.reader(StringIO(csv_content), delimiter=',')

            db_connection = DatabaseConnection(host=DB_HOST, database=DB_DATABASE, user=DB_USER, password=DB_PASSWORD, port=DB_PORT)
            db_connection.connect()

            # Iterate through each row in the CSV
            for row in csv_data:
                # Assuming the CSV columns are in the following order
                destination_number, service_type, destination_description = row
                # Generate a new destination_uuid
                destination_uuid = str(uuid.uuid4())
                # Your existing database insertion code
                query = f"INSERT INTO v_destinations(destination_uuid, destination_number,  service_type, destination_description, insert_date) VALUES ('{destination_uuid}',   '{destination_number}',   '{service_type}', '{destination_description}', NOW());"

                logwrite(f"CreateDID from CSV : {query}")
                resp = db_connection.execute_query(query)

            db_connection.close_connection()
            return jsonify({"status": "200", "message": "DIDs created successfully from CSV"})

        except Exception as e:
            return jsonify({"status": "400", "message": f"Failed to process CSV file: {str(e)}"})

        
class CreateTFN(Resource):
    def post(self):
        try:
            data = request.get_json()
            tfn_number = data['tfn_number']
            client_name = data['client_name']
            max_call = data['max_call']
            user_uuid = data['user_uuid']
            status = data['status']
            query = f"insert into tfn_mapping(tfn_number,client_name,max_call,status,created_on,created_name,created_ip) values('{tfn_number}','{client_name}','{max_call}','{status}',now(),'{user_uuid}','127.0.0.1');"
            logwrite(f"CREATETFN: {query}")
            db_connection = DatabaseConnection(host=DB_HOST, database=DB_DATABASE, user=DB_USER, password=DB_PASSWORD, port=DB_PORT)
            db_connection.connect()
            resp = db_connection.execute_query(query)
            db_connection.close_connection()
            return jsonify({"status":"200","message": "TFN Create successfully."})
        except Exception as e:
            logwrite(f"CREATETFN: ERROR: {e}")
            return jsonify({"status":"400","message":"Failes to decode JSON object"})


class DeleteTFN(Resource):
    def post(self):
        try:
            data = request.get_json()
            tfn_number = data['tfn_number']
            user_uuid = data['user_uuid']
            query = f"delete from tfn_mapping where tfn_number='{tfn_number}';"
            logwrite(f"DELETETFN: {query}")
            db_connection = DatabaseConnection(host=DB_HOST, database=DB_DATABASE, user=DB_USER, password=DB_PASSWORD, port=DB_PORT)
            db_connection.connect()
            resp = db_connection.execute_query(query)
            db_connection.close_connection()
            return jsonify({"status":"200","message": "Delete successfully"})
        except Exception as e:
            logwrite(f"DELETETFN: ERROR: {e}")
            return jsonify({"status":"400","message":"Failes to decode JSON object"})


class UpdateTFN(Resource):
    def post(self):
        try:
            data = request.get_json()
            tfn_number = data['tfn_number']
            client_name = data['client_name']
            max_call = data['max_call']
            user_uuid = data['user_uuid']
            status = data['status']
            query = f"update tfn_mapping set client_name='{client_name}',max_call='{max_call}',status='{status}',modified_on=now(),modified_name='{user_uuid}',modified_ip='127.0.0.1' where tfn_number='{tfn_number}';"
            logwrite(f"UPDATETFN: {query}")
            db_connection = DatabaseConnection(host=DB_HOST, database=DB_DATABASE, user=DB_USER, password=DB_PASSWORD, port=DB_PORT)
            db_connection.connect()
            resp = db_connection.execute_query(query)
            db_connection.close_connection()
            return jsonify({"status":"200","message": "Update successfully"})
        except Exception as e:
            logwrite(f"UPDATETFN: ERROR: {e}")
            return jsonify({"status":"400","message":"Failes to decode JSON object"})


class AllTFN(Resource):
    def get(self):
        try:
            data_dict = {}
            user_uuid = request.args.get('user_uuid')
            query = f"select role from users where user_uuid = '{user_uuid}';"
            logwrite(f"AllTFN: {query}")
            db_connection = DatabaseConnection(host=DB_HOST, database=DB_DATABASE, user=DB_USER, password=DB_PASSWORD, port=DB_PORT)
            db_connection.connect()
            getdata = db_connection.fetch_query(query)
            for row in getdata:
                role = row[0]
                if role == "superadmin":
                    query = f"select tfn_number, client_name, max_call,status from tfn_mapping;"
                    logwrite(f"AllTFN: {query}")
                    getdata = db_connection.fetch_query(query)
                    keys = ['tfn_number', 'client_name','max_call', 'status']
                    data = {'alltfns': [dict(zip(keys, row)) for row in getdata]}
                    for i, users in enumerate(data['alltfns']):
                        users['id'] = i + 1

                    logwrite(f"AllTFN: {data}")
                    return data
                        
                elif role == "client":
                    query = f" select select tfn_number, client_name, max_call, status from tfn_mapping where client_name=(select client_name from users where user_uuid='{user_uuid}' and role ='client');"
                    logwrite(f"AllTFN: {query}")
                    getdata = db_connection.fetch_query(query)
                    keys = ['tfn_number', 'client_name','max_call', 'status']
                    data = {'alltfns': [dict(zip(keys, row)) for row in getdata]}
                    for i, users in enumerate(data['alltfns']):
                        users['id'] = i + 1

                    logwrite(f"AllTFN: {data}")
                    return data
                else: 
                    return  jsonify({"alltfns":"[]"})

            if not data_dict:
                db_connection.close_connection()
                return jsonify({"alltfns":"[]",})
            db_connection.close_connection()
        
        except Exception as e:
            logwrite(f"ALLTFN: ERROR: {e}")
            return jsonify({"status":"400","message": "Failed to decode JSON object"})


# API routes
api.add_resource(Login, '/login')
api.add_resource(Logout, '/logout')

api.add_resource(UserResource, '/users')
api.add_resource(RoleResource, '/roles')
api.add_resource(ChangePassword, '/changepassword')
api.add_resource(ExtensionResource, '/extensions')

api.add_resource(GetUserExtensions,'/getuserextensions')
api.add_resource(GetUserProfileExtensions,'/getuserprofileextensions')
api.add_resource(GetUserProfileQueues,'/getuserprofilequeues')
api.add_resource(GetUserQueues, '/getuserqueues')

api.add_resource(BillingResource, '/billing') #admin
api.add_resource(ResellerBillingResource, '/resellerbilling') #reseller
#api.add_resource(CarrierResource, '/carrierresource') #admin

api.add_resource(CallBarge, '/callbarge')

#didresource  
api.add_resource(DIDResource, '/didresource') #admin
api.add_resource(DidSuspend, '/didsuspend') #admin
api.add_resource(ImportDIDFromCSV, '/import_did_from_csv')#admin
api.add_resource(FileUploadResource, '/docupload') #admin
api.add_resource(MonthlyMinutes, '/monthlyminutes') #admin
api.add_resource(TotalusedMinutes, '/totalusedminute') #admin 
api.add_resource(TotalMinutes, '/totalminutes') #admin
api.add_resource(TotalAddMinutes, '/totaladdminutes') #admin
api.add_resource(ChangeProfilePassword, '/changeprofilepassword')#user
api.add_resource(RecordingResource, '/recording')
api.add_resource(UserRecordingResource, '/userrecording')
#api.add_resource(InvoiceGenerate, '/invoicegenerate')

api.add_resource(MohResource,'/moh')
api.add_resource(GetUserRecordings,'/getuserrecordings')
api.add_resource(GetRecording,'/getrecording/<file_id>')
api.add_resource(GetUserRecording,'/getuserrecording/<file_id>')
api.add_resource(GetUserMoh,'/getusermoh')

#user profile moh
api.add_resource(UserMohResource,'/usermoh')
api.add_resource(GetUserProfileRecordings,'/getuserprofilerecordings')
api.add_resource(GetUserProfileMoh,'/getuserprofilemoh')


api.add_resource(BillingHistoryResources, '/billinghistory')
api.add_resource(UserProfile, '/userprofile')

api.add_resource(UserDidResource, '/userdidresource')#user
api.add_resource(UserBillingResource, '/userbillingresource')
#api.add_resource(DIDUnAssign, '/userdid_unassign')
#api.add_resource(DIDAssign, '/userdid_assign')
api.add_resource(GetUserDid, '/get_user_did')
api.add_resource(GetUserProfileDid, '/get_user_profile_did')

#for user profile
api.add_resource(UserExtensionResource, '/userextension')
api.add_resource(DisableUserExtensionResource, '/disableuserextension')
api.add_resource(UserBillingHistory, '/userbillinghistory')

#cdr 
api.add_resource(UserAllCDR, '/userallcdr')
api.add_resource(GetAllCDR, '/allcdr')
api.add_resource(GetCallRecording, '/getcallrecording/<path:call_recording_path>')

#LAX controlled APIs 
api.add_resource(ServerStats, '/serverstats')
api.add_resource(BillingStats, '/billingstats')
api.add_resource(UserCallBlock, '/usercalleridblock')
api.add_resource(AdminCallBlock, '/callblocker')
api.add_resource(AdminReportCallBlock, '/adminreportcallblock')
api.add_resource(UserExtnLimitStat, '/user_extnlimit_stats')
api.add_resource(AuditLogs, '/auditlogs')
#api.add_resource(PermissionsManager, '/permissions', '/permissions/<int:permission_id>')
api.add_resource(PermissionsManager, '/permissions', '/permissions/<int:role_id>', '/permissions/<int:permission_id>')
api.add_resource(AddressControlList, '/acl_iplist')
api.add_resource(UserCallsHeatmapChart, '/usercdr_heatmap')

#queues
api.add_resource(QueueResource, '/queues')
api.add_resource(QueueMemberResource, '/qmembers')
api.add_resource(UserQueueMemberResource, '/userqmembers')
api.add_resource(UserQueueResource, '/userqueues')

#below are not used
api.add_resource(AllTFN, '/alltfns')
api.add_resource(UpdateTFN, '/updatetfn')
api.add_resource(DeleteTFN, '/deletetfn')
api.add_resource(CreateTFN, '/createtfn')
api.add_resource(CreateDIDFromCSV, '/create_did_from_csv')


if __name__ == '__main__':
#    socketio.run(app,host='localhost',port=5000, debug=True)
    app.run('5.78.103.3',port=5005,debug=True)

