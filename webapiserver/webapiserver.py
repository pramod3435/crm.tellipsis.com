#!/usr/bin/env python3
from flask_cors import CORS,cross_origin
from flask import Flask, request, jsonify,Response
from flask_restful import Resource, Api
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from threading import Thread
from werkzeug.security import generate_password_hash,check_password_hash
from pprint import pprint
from dotenv import load_dotenv
from libs.audit_logger import log_audit_entry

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
from resources.users import GetUsersList
from resources.users import GetResellersList
from resources.users import GetResellerUsersList
from resources.users import GetResellerRemainings
from resources.users import userMultipleActivity

from resources.user_minute import UserMinute

from resources.call_hangup import CallHangup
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
from resources.admin_report_call_block import UserReportCallBlock
from resources.dashboards import ServerStats
from resources.dashboards import BillingStats
from resources.dashboards import UserCallsHeatmapChart
from resources.dashboards import GetCallsSummary

from resources.dashboards import UserExtnLimitStat
from resources.dashboards import AuditLogs
from resources.audit_log import AuditLog
from resources.dashboards import GenerateACDASRchart

from resources.billing import BillingResource
from resources.billing import UserBillingResource 
from resources.billing import ResellerBillingResource
from resources.carrier import CarrierResource,CarrierReload
from resources.docuploadfile import FileUploadResource
from resources.promotional import PromotionalResource
from resources.promotional import UserPromotionalResource
from resources.monthly_minutes import MonthlyMinutes
from resources.monthly_minutes import TotalusedMinutes
from resources.monthly_minutes import TotalMinutes
from resources.monthly_minutes import TotalAddMinutes
from resources.profile import ChangeProfilePassword
from resources.forgot_password import ForgotPassword
from resources.forgot_password import ForgotResetPassword
from resources.invoice_send_email import InvoiceSendEmail

from resources.cdr import GetAllCDR
from resources.cdr import UserAllCDR
from resources.cdr import GetCallRecording

from resources.diduploadfile import ImportDIDFromCSV
from resources.didresource import DIDResource
from resources.didsuspended import DidSuspend
from resources.didresource import UserDidResource
from resources.didresource import MultipleActiveDeactive
from resources.didresource import GetUserDid
from resources.didresource import GetUserProfileDid
from resources.didresource import GetDidFromGroup
from resources.didresource import MultipleDidSuspend
from resources.admin_call_block import MultipleCallblock
from resources.admin_call_block import MultipleuserCallblock

from resources.redirect_group_details import RedirectGroupDetail
from resources.redirect_group_details import GetUserRedirectGroupDetails
from resources.redirect_groups import RedirectGroups
from resources.redirect_groups import GetUserRedirectGroups

#invoice
from resources.invoice_resource import InvoiceResource
from resources.invoice_resource import GetInvoiceItems
from resources.invoice_resource import GenerateInvoicePDF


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
from resources.acl_history import ACLHistoryResource

from resources.product_resource import ProductResource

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


@app.after_request
def after_request(response):
    try:
        if request.method in ['POST', 'PUT', 'DELETE']:
            try:
                request_data = request.get_json() or {}
            except Exception:
                request_data = {}

            log_audit_entry(
                url=request.path,
                action=request.method,
                data_dict=request_data
            )
    except Exception as e:
        app.logger.error(f"Audit logging failed: {e}")
    return response 

class RoleResource(Resource):

    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_role",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        role_id = request.args.get('role_id')
        query = "SELECT  id,name,description,is_active FROM rc_roles"
        if role_id: 
           query = query + f" WHERE id={role_id}"
        query = query + " ORDER BY id"
        roles = db.fetch_query(query)
        res = [{'id': role[0],'name':role[1],'description':role[2],'is_active':role[3]} for role in roles]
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
           
           if 'name' in data:
               update_values.append(f"name='{data['name']}'")
    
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
api.add_resource(GetUsersList, '/getuserlist')
api.add_resource(GetResellersList, '/getresellerlist')
api.add_resource(GetResellerUsersList, '/getreselleruserlist')
api.add_resource(GetResellerRemainings, '/getresellerremainings')
api.add_resource(userMultipleActivity, '/usermultipleactivity')

api.add_resource(BillingResource, '/billing') #admin
api.add_resource(ResellerBillingResource, '/resellerbilling') #reseller
api.add_resource(CarrierResource, '/carrierresource') #admin
api.add_resource(CarrierReload, '/carrierreload') #admin

api.add_resource(CallHangup,'/callhangup')

#didresource 
api.add_resource(MultipleDidSuspend, '/multipledidsuspend')
api.add_resource(MultipleCallblock, '/multiplecallblock')
api.add_resource(MultipleuserCallblock, '/multipleusercallblock')
api.add_resource(DIDResource, '/didresource') #admin
api.add_resource(DidSuspend, '/didsuspend') #admin
api.add_resource(ImportDIDFromCSV, '/import_did_from_csv')#admin
api.add_resource(FileUploadResource, '/docupload') #admin
api.add_resource(PromotionalResource, '/promotional')  # admin
api.add_resource(UserPromotionalResource, '/userpromotional') #user
api.add_resource(MonthlyMinutes, '/monthlyminutes')
api.add_resource(TotalusedMinutes, '/totalusedminute') #admin
api.add_resource(TotalMinutes, '/totalminutes') #admin
api.add_resource(TotalAddMinutes, '/totaladdminutes') #admin
api.add_resource(ChangeProfilePassword, '/changeprofilepassword')#user
api.add_resource(ForgotPassword, '/forgotpassword')
api.add_resource(ForgotResetPassword, '/forgotresetpassword')
api.add_resource(RecordingResource, '/recording')
api.add_resource(UserRecordingResource, '/userrecording')

api.add_resource(RedirectGroups,'/redirectgroups')
api.add_resource(GetUserRedirectGroups,'/getuserredirectgroups')

api.add_resource(RedirectGroupDetail,'/redirectgroupdetails')
api.add_resource(GetUserRedirectGroupDetails,'/getuserredirectgroupdetails')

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
api.add_resource(MultipleActiveDeactive, '/multipleactivedeactive')
api.add_resource(UserBillingResource, '/userbillingresource')
api.add_resource(GetUserDid, '/get_user_did')
api.add_resource(GetUserProfileDid, '/get_user_profile_did')
api.add_resource(GetDidFromGroup, '/getdidfromgroup')

#for user profile
api.add_resource(UserExtensionResource, '/userextension')
api.add_resource(UserBillingHistory, '/userbillinghistory')
api.add_resource(UserMinute, '/userminute')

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
api.add_resource(UserReportCallBlock, '/userreportcallblock')
api.add_resource(UserExtnLimitStat, '/user_extnlimit_stats')
api.add_resource(GenerateACDASRchart, '/generate_ACD_ASR_chart')
api.add_resource(InvoiceSendEmail, '/invoicesendemail')

api.add_resource(AuditLogs, '/auditlogs')
api.add_resource(AuditLog, '/auditlog')
#api.add_resource(PermissionsManager, '/permissions', '/permissions/<int:permission_id>')
api.add_resource(PermissionsManager, '/permissions', '/permissions/<int:role_id>', '/permissions/<int:permission_id>')
api.add_resource(AddressControlList, '/acl_iplist')
api.add_resource(UserCallsHeatmapChart, '/usercdr_heatmap')
api.add_resource(GetCallsSummary, '/calls_summary')

#queues
api.add_resource(QueueResource, '/queues')
api.add_resource(QueueMemberResource, '/qmembers')
api.add_resource(UserQueueMemberResource, '/userqmembers')
api.add_resource(UserQueueResource, '/userqueues')

#products
api.add_resource(ProductResource,'/products')


api.add_resource(ACLHistoryResource,'/acl_history')

#invoice
api.add_resource(InvoiceResource,'/invoice')
api.add_resource(GetInvoiceItems,'/getinvoiceitems')
api.add_resource(GenerateInvoicePDF,'/generateinvoicepdf')

if __name__ == '__main__':
#    socketio.run(app,host='localhost',port=5000, debug=True)
    app.run('localhost',port=5000,debug=True)

