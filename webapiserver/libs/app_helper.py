from libs.db import DatabaseConnection
from flask import request,jsonify
from libs.logfile import logwrite
from flask_jwt_extended import get_jwt_identity
from datetime import datetime


import subprocess
import requests
import json
import os
class AppHelper:
    @staticmethod
    def add_status_code(response):
        code = response["status"]
        res = jsonify(response)
        res.status_code = code
        return res

    @staticmethod
    def is_reseller(db):
        user_id = get_jwt_identity()
        query = f"select id from rc_users where id={user_id} AND role_id=3"
        response = db.fetch_query(query)
        if response:
           return True
        return False

    @staticmethod
    def is_user(db):
        user_id = get_jwt_identity()
        query = f"select id from rc_users where id={user_id} AND role_id=4"
        response = db.fetch_query(query)
        if response:
           return True
        return False

    @staticmethod
    def get_username(db):
        user_id = get_jwt_identity()
        query = f"select username from rc_users where id={user_id}"
        response = db.fetch_query(query)
        if response:
           return (user_id,response[0][0]) 
        return False

    def unlink_extension(db,extension):
        #Delete from queue member
        query = f"DELETE FROM queue_members WHERE membername='{extension}'"
        db.execute_query(query)

        #Unlink from DID
        query = f"UPDATE rc_manage_did SET details='' WHERE details='{extension}'"
        db.execute_query(query)

        #remove it form users who set it as default extension
        query = f"UPDATE rc_users SET extension=NULL WHERE extension='{extension}'"
        db.execute_query(query)

    @staticmethod
    def has_permission(permission_name,db):
        uid = get_jwt_identity()        
        query =f""" 
        SELECT rc_users.id,rc_users.username,rc_permissions.name
        FROM rc_users
        JOIN rc_roles_permissions ON rc_users.role_id=rc_roles_permissions.role_id
        JOIN rc_permissions ON rc_roles_permissions.permission_id=rc_permissions.id
        WHERE rc_users.id={uid} AND rc_permissions.name='{permission_name}'
          """
        user_data = db.fetch_query(query)
        logwrite(f"Access  Permission Data: uid => {uid} => {user_data}")
        return bool(user_data)

    @staticmethod
    def contains_empty_spaces(input_string):
        return any(char.isspace() for char in input_string)

    @staticmethod
    def get_db():
        db_connection = DatabaseConnection()
        db_connection.connect()
        return db_connection

    @staticmethod
    def get_role_permissions(role_id,db):
        query =f""" 
        SELECT rc_permissions.name 
                FROM rc_roles_permissions 
                JOIN rc_permissions ON rc_roles_permissions.permission_id=rc_permissions.id 
                WHERE rc_roles_permissions.role_id={role_id}
          """
        nested_arrays = db.fetch_query(query)
        merged_array = []
        for nested_array in nested_arrays:
            merged_array.extend(nested_array)  
        logwrite(f"Access  Permission Data: {merged_array}")
        return merged_array

    @staticmethod
    def print_headers():
        print(request.headers)

    @staticmethod
    def sync_recording_files():
        source_folder = '/var/www/asterisk/sounds/custom'
        destination_folder = 'root@asterisk1:/var/www/asterisk/sounds'
      
        # Construct the rsync command
        rsync_command = [
            'rsync',
            '-avz',
            '--delete',
            source_folder,
            destination_folder
        ]
        # Run rsync command
        try:
            result = subprocess.run(rsync_command, capture_output=True, check=True)
            return f'Rsync completed successfully: {result.stdout.decode()}', 200
        except subprocess.CalledProcessError as e:
            return f'Rsync failed with error: {e.stderr.decode()}', 500

    @staticmethod
    def kam_address_reload():
        #NOTE TODO .. pls ensure correct servers in dev/staging/prods
        # Dev server : url= "http://10.1.0.4:58082"
        # Staging svr: url= "http://10.1.0.5:58081"
        acl_ip = os.getenv("KAM_ACL_IP")
        url = f"http://{acl_ip}:58081"
        payload = {
            "jsonrpc": "2.0",
            "method": "permissions.addressReload"
        }
        json_payload = json.dumps(payload)
        headers = {
            "Content-Type": "application/json"
        }
        response = requests.post(url, data=json_payload, headers=headers)
       
        return response.text

    @staticmethod
    def execute_ban_unban_api(grp,ip_address):
        '''
        { grp: "ASTERISK SERVERS", id: 1 },
        { grp: "INBOUND CARRIERS", id: 2 },
        { grp: "WHITELISTED IPS", id: 3 },
        { grp: "BLACKLISTED IPS", id: 4 },
        '''
        acl_ip = os.getenv("KAM_ACL_IP")
        if grp == 3:
            url = f"http://{acl_ip}:58082/unban"
        elif grp == 4:
            url = f"http://{acl_ip}:58082/ban"
        else:
            return None
        headers = {
            "Content-Type": "application/json"
        }
        data = {
            "ip": ip_address
        }
        # Make the POST request
        logwrite(url)
        response = requests.post(url, headers=headers, data=json.dumps(data))       
        # Check the response status code
        return response.text
