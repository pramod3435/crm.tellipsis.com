from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import requests

class CarrierResource(Resource):

    def create_carrier(self,db,data):

            name = data['name']
            tf_priority = data['tf_priority']
            local_priority = data['local_priority']
            reg_type = data['reg_type']
            sip_server = data['sip_server']
            stype = data['type']
            
            is_active='t'
            if data.get('is_active'):
               is_active = data['is_active']

            if reg_type == "Register":
               if not data.get('username'):
                   return AppHelper.add_status_code({"status": 403, "message": "Missing username mandatory field"})

               if not data.get('password'):
                   return AppHelper.add_status_code({"status": 403, "message": "Missing password  mandatory field"})

               username = data['username']
               password = data['password']

               # Insert new Carrier
               query = """
               INSERT INTO ps_auths(id,auth_type,username,password)
               VALUES (%s,'userpass', %s, %s)
               """ 
               values = (name,username,password)
               resp = db.execute_query(query,values)
               logwrite(query)
               logwrite(values)

               query = "INSERT INTO ps_aors(id,contact,max_contacts) VALUES(%s,%s,%s)"
               values = (name,f"sip:{sip_server}",0)
               resp = db.execute_query(query,values)
               logwrite(query)
               logwrite(values)

               uri = sip_server.split(':')[0]
               client_uri = f"sip:{username}@{uri}"

               query = """INSERT INTO ps_registrations(id, outbound_auth, server_uri, client_uri, retry_interval)
                        VALUES(%s,%s,%s,%s,30)"""
               values = (name,name,f"sip:{sip_server}",client_uri)
               resp = db.execute_query(query,values)
               logwrite(query)
               logwrite(values)
               
               query = """INSERT INTO ps_endpoints(id,context,disallow,allow,outbound_auth,aors,is_active,tf_priority,local_priority,reg_type,type,
                                                   rtp_symmetric,rewrite_contact,force_rport,direct_media)
                          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'yes','yes','yes','no')"""
               values = (name,'handle_incoming','all','ulaw,alaw,gsm,g722',name,name,is_active,tf_priority,local_priority,reg_type,stype)
               resp = db.execute_query(query,values)
               logwrite(query)
               logwrite(values)

               query = """INSERT INTO ps_endpoint_id_ips (id, endpoint, match) 
                          VALUES (%s,%s,%s)"""
               values = (name,name,uri)
               resp = db.execute_query(query,values)
            else:
               query = "INSERT INTO ps_aors(id,contact,max_contacts) VALUES(%s,%s,%s)"
               values = (name,f"sip:{sip_server}",0)
               resp = db.execute_query(query,values)
               logwrite(query)
               logwrite(values)

               query = """INSERT INTO ps_endpoints(id,context,disallow,allow,aors,is_active,tf_priority,local_priority,type,
                                                   rtp_symmetric,rewrite_contact,force_rport,direct_media)
                          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,'yes','yes','yes','no')"""
               values = (name,'handle_incoming','all','ulaw,alaw,gsm,g722',name,is_active,tf_priority,local_priority,stype)
               resp = db.execute_query(query,values)
               logwrite(query)
               logwrite(values)

               uri = sip_server.split(':')[0]
               query = """INSERT INTO ps_endpoint_id_ips (id, endpoint, match) 
                          VALUES (%s,%s,%s)"""
               values = (name,name,uri)
               resp = db.execute_query(query,values)
            
            return AppHelper.add_status_code({"status": 200, "message": "Outgoing Carrier created successfully."})

    @jwt_required()
    def post(self):  # Create a Carrier

        try:

            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_carrier", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            data = request.get_json()

            if not "name" in data:
                return AppHelper.add_status_code({"status": 403, "message": "Missing name mandatory field"})
           
            if not "tf_priority" in data:
                return AppHelper.add_status_code({"status": 403, "message": "Missing tf_priority mandatory field"})

            if not "local_priority" in data:
                return AppHelper.add_status_code({"status": 403, "message": "Missing local_priority mandatory field"})

            if not data['reg_type']:
                return AppHelper.add_status_code({"status": 403, "message": "Missing reg_type  mandatory field"})

            if not data['type']:
                return AppHelper.add_status_code({"status": 403, "message": "Missing type  mandatory field"})

            if not data['sip_server']:
                return AppHelper.add_status_code({"status": 403, "message": "Missing sip_server  mandatory field"})

            name = data['name']

            # Check if the IP address already exists
            ip_query = f"SELECT count(id) FROM ps_endpoints WHERE  id = '{name}'"
            ip_exists = db.fetch_query(ip_query)
            if ip_exists[0][0] > 0:
                return AppHelper.add_status_code({"status": 403, "message": "Name already exist"})
            return self.create_carrier(db,data)

        except Exception as e:
            logwrite(f"Failed to create Carrier Error: {str(e)}") 
            return AppHelper.add_status_code({"status": 400, "message": "Failed to create Carrier"})
        finally:
            db.close_connection()

    def get_details(self,db,trunk):
        query = f"SELECT username,password FROM ps_auths WHERE id='{trunk}'"
        info = db.fetch_query(query)
        if info:
           return info[0]
        return "",""
    
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_carrier", db):
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
    
        # Fetch registration statuses from the other Flask app
        try:
            resp = requests.get("http://localhost:5010/registrations", timeout=2)
            if resp.status_code == 200:
                trunk_status_list = resp.json().get("data", [])
                # Create a map: { 'endpoint_name': 'Registered' / 'Rejected' / etc. }
                status_map = {item["endpoint"]: item["state"] for item in trunk_status_list}
            else:
                status_map = {}
        except Exception as e:
            status_map = {}
            logwrite(f"Failed to fetch registration status: {e}")
    
        # Fetch carriers from database
        query = """
            SELECT ps_endpoints.id, tf_priority,local_priority ,is_active, reg_type, type, ps_aors.contact
            FROM ps_endpoints
            JOIN ps_aors ON ps_aors.id = ps_endpoints.id
            ORDER BY type, priority
        """
        carriers = db.fetch_query(query)
    
        res = []
        for carrier in carriers:
            endpoint_id = carrier[0]
            username, password = self.get_details(db, endpoint_id)
            sip_server = carrier[6].replace("sip:", "", 1) if carrier[6] else None
    
            detail = {
                'name': endpoint_id,
                'tf_priority': carrier[1],
                'local_priority': carrier[2],
                'is_active': carrier[3],
                'reg_type': carrier[4],
                'type': carrier[5],
                'sip_server': sip_server,
                'username': username,
                'password': password,
                'status': status_map.get(endpoint_id, "Unknown")  # ← integrated from Flask `/registrations`
            }
            res.append(detail)
    
        return AppHelper.add_status_code({"status": 200, "data": res}) 

    @jwt_required()
    def put(self):  # Update Record

        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("update_carrier", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()
            if not data.get('name'):
                return AppHelper.add_status_code({"status": 403, "message": "Missing name mandatory field"})

            if data.get('tf_priority') is None:
                return AppHelper.add_status_code({"status": 403, "message": "Missing tf_priority mandatory field"})

            if data.get('local_priority') is None:
                return AppHelper.add_status_code({"status": 403, "message": "Missing local_priority mandatory field"})

            if not data.get('type'):
                return AppHelper.add_status_code({"status": 403, "message": "Missing type mandatory field"})

            if not data.get('sip_server'):
                return AppHelper.add_status_code({"status": 403, "message": "Missing sip_server mandatory field"})

            name = data['name']
            self.clear_entry(name,db)

            return self.create_carrier(db,data)

        except Exception as e:
             logwrite(f"Failed to update carrier. Error: {str(e)}") 
             return AppHelper.add_status_code({"status":400, "message": "Failed to update Carrier"})
        finally:
            db.close_connection()

    def clear_entry(self,name,db):
         queries = [
             f"DELETE FROM ps_aors WHERE id='{name}'",
             f"DELETE FROM ps_auths WHERE id='{name}'",
             f"DELETE FROM ps_endpoints WHERE id='{name}'",
             f"DELETE FROM ps_registrations WHERE id='{name}'",
             f"DELETE FROM ps_endpoint_id_ips WHERE id='{name}'",
         ]
         
         for query in queries:
             db.execute_query(query) 
        

    @jwt_required()
    def delete(self):
        try:
            db = AppHelper.get_db()

            # Check if the user has permission to delete
            if not AppHelper.has_permission("delete_carrier", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            data = request.get_json()
            # Get id from request arguments
            if not data.get('name'):
                return AppHelper.add_status_code({"status": 400, "message": "name field is required"})

            name = data['name']

            self.clear_entry(name,db)
            return {'message': 'Carrier deleted successfully'}, 200
        except Exception as e:
            logwrite(f"Failed to delete file. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to delete carrier"})
        finally:
            db.close_connection()

class CarrierReload(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_carrier", db):
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
    
        # Fetch registration statuses from the other Flask app
        try:
            resp = requests.get("http://localhost:5010/carrierreload", timeout=4)
            if resp.status_code == 200:
               return AppHelper.add_status_code({"status": 200, "message": "Carrier Reloaded"})
            else:
               return AppHelper.add_status_code({"status": 200, "message": "Carrier Reload Failed"})
        except Exception as e:
               return AppHelper.add_status_code({"status": 400, "message": "Carrier Reload failed"})
        finally:
            db.close_connection()
          

