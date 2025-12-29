from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite 

class BillingResource(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_billing", db):
            db.close_connection()
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
        conditions = []
        user_id = request.args.get('user_id')
        query = """SELECT b.id,b.user_id,u.username,b.billing_type,b.call_type,b.total_minutes,b.total_used_minutes,b.remaining_minutes,
                          b.is_active,b.created_date,b.updated_date
                          FROM rc_billing b 
                          LEFT JOIN rc_users u ON b.user_id=u.id
                """
        if AppHelper.is_reseller(db):
            user_ids=get_jwt_identity()
            conditions.append(f"u.reseller_id = {user_ids}")
        if user_id:
            conditions.append(f"u.id = {user_id}")
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY u.username"
        records = db.fetch_query(query)
        logwrite(f"Billing: Record: {query}")
        res = [{ 'id':record[0],'user_id': record[1],'username': record[2],
                  'billing_type':record[3],'call_type':record[4],
                 'total_minutes':record[5],'total_used_minutes':record[6],'remaining_minutes':record[7],
                 'is_active':record[8],'created_date':record[9],'updated_date':record[10]
                   } for record in records]
        return AppHelper.add_status_code({"status": 200, "data": res})
    
    @jwt_required()
    def post(self): 
        #try:
            db = AppHelper.get_db()
            login_user_id = get_jwt_identity()
            if not AppHelper.has_permission("create_billing", db):
               return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})
            
            data = request.get_json()

            if 'user_id' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "Mandatory user_id field is missing"})

            if 'billing_type' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "Billing type field is missing"})

            if 'total_minutes' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "Total Minutes field is missing"})

            user_id = data['user_id']
            billing_type = data['billing_type']
        
            """
            id                 | 1
            user_id            | 4
            total_used_minutes | 75
            total_minutes      | 500
            remaining_minutes  | 425
            roundoff_mintues   | 0
            billing_type       | Prepaid
            call_type          | Inbound
            is_active          | t
            created_date       | 2024-02-21 10:36:37.150595
            updated_date       |
            """
            total_minutes = data['total_minutes']

            #query = f"SELECT COUNT(*) FROM rc_billing WHERE user_id={user_id} AND call_type='{call_type}'"
            query = f"SELECT COUNT(*) FROM rc_billing WHERE user_id={user_id}"
            result = db.fetch_query(query)
            logwrite(f"result value: {result}")
            if result[0][0] > 0:
                db.close_connection()
                return AppHelper.add_status_code({"status":400, "message": f"User Name {user_id} already exist for this user"})

            query = f"""INSERT INTO rc_billing(user_id,total_minutes,remaining_minutes,billing_type) 
                          VALUES ({user_id},{total_minutes},{total_minutes},'{billing_type}')"""
            resp = db.execute_query(query)
            if(resp):
                # Insert billing history
                query = f"""INSERT INTO rc_billing_history(user_id,topup,added_by,added_date) 
                          VALUES (%s, %s, %s, NOW())"""
                result = db.execute_query(query, (user_id, total_minutes, login_user_id))
                # Check if the query was executed successfully
                if not result:
                    raise Exception("Failed to execute billing insertion query")
            else:
                raise Exception("Failed to execute billing insertion query")
            db.close_connection()
            if(resp):
              return AppHelper.add_status_code({"status": 200, "message": f"{user_id} billing record created Successfully."})
            else:
              return AppHelper.add_status_code({"status": 200, "message": "Billing record creation failed"})
        #except Exception as e:
         #   logwrite(f"Failed to create Queue Error: {str(e)}") 
          #  return AppHelper.add_status_code({"status": 400, "message": "Failed to create billing record"})

    @jwt_required()
    def put(self): #Update Billing record
        #try:
           db = AppHelper.get_db()
           login_user_id = get_jwt_identity()
           if not AppHelper.has_permission("update_billing",db):
              db.close_connection()
              return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
           data = request.get_json()
    
           update_query = "UPDATE rc_billing SET "
           update_values = []
    
           if 'id' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "Record id field is missing"})

           if 'billing_type' in data:
               update_values.append(f"billing_type='{data['billing_type']}'")

           if 'is_active' in data:
               update_values.append(f"is_active='{data['is_active']}'")

           if 'assign_minute' in data and data['assign_minute'] == "":
               data['assign_minute'] = 0
           
           query = f"SELECT user_id FROM rc_billing WHERE id={data['id']}"
           result = db.fetch_query(query)
           user_id = result[0][0]
            
           if AppHelper.is_reseller(db):
              reseller_id = get_jwt_identity()
              if 'assign_minute' in data and data['assign_minute'] > 0:
                 query = f"""SELECT count(id) FROM rc_billing Where user_id={reseller_id} and remaining_minutes >= {data['assign_minute']}"""
                 result = db.fetch_query(query)
                 if result[0][0] < 1:
                     db.close_connection()
                     return AppHelper.add_status_code({"status":400, "message": f"Insufficiant Balance"})
                 query = f"""update rc_billing set remaining_minutes = remaining_minutes - {data['assign_minute']}
                             where user_id={reseller_id}"""
                 result = db.execute_query(query)
                 query = f"""INSERT INTO rc_billing_history(user_id, added_by, topup, added_date) 
                         VALUES ({login_user_id}, {login_user_id}, -{data['assign_minute']}, NOW())"""
                 result = db.execute_query(query)
           
           if 'assign_minute' in data: 
               update_values.append(f"total_minutes = total_minutes+{data['assign_minute']}")
               update_values.append(f"remaining_minutes = remaining_minutes+{data['assign_minute']}")

           if not update_values:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "No valid fields to update"})
    
           update_query += ','.join(update_values)
           update_query += f" WHERE id={data['id']}"


           if db.execute_query(update_query):
                # Insert billing history
                query = f"""INSERT INTO rc_billing_history(user_id, added_by, topup, added_date) 
                        VALUES ({user_id}, {login_user_id}, {data['assign_minute']}, NOW())"""
                result = db.execute_query(query)

                if result:
                    return AppHelper.add_status_code({"status": 200, "message": "Billing record updated successfully"})
                else:
                    return AppHelper.add_status_code({"status": 500, "message": "Failed to insert into billing history"})
           else:
            return AppHelper.add_status_code({"status": 500, "message": "Failed to update billing record"})    
        #except Exception as e:
           logwrite(f"Failed to update user. Error: {str(e)}")

## User Billing Resource
####### billing
class UserBillingResource(Resource):

    @jwt_required()
    def get(self):
        #try:
            db = AppHelper.get_db()

            if not AppHelper.has_permission("list_billing_user", db):
                db.close_connection()
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            user_id = get_jwt_identity()
            query = f"""SELECT id, user_id, total_used_minutes, total_minutes, remaining_minutes, billing_type, call_type,
                               is_active, created_date, updated_date FROM rc_billing WHERE user_id={user_id}"""
            userbillings = db.fetch_query(query)  # Using parameterized query
            res = [{'id': userbilling[0], 'user_id': userbilling[1], 'total_used_minutes': userbilling[2],
                    'total_minutes': userbilling[3], 'remaining_minutes': userbilling[4], 'billing_type': userbilling[5],
                    'call_type': userbilling[6], 'is_active': userbilling[7], 'created_date': userbilling[8],
                    'updated_date': userbilling[9]} for userbilling in userbillings]

            return AppHelper.add_status_code({"status": 200, "data": res})

        #except Exception as e:
            logwrite(f"Failed to fetch user(s). Error: {str(e)}")
            return AppHelper.add_status_code({"status": 400, "message": "Failed to Fetch Billing Record(s)"})
    
## Reseller Billing ##
class ResellerBillingResource(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_billing", db):
            db.close_connection()
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
        conditions = []
        #user_id = request.args.get('user_id')
        query = """SELECT b.id,b.user_id,u.username,b.billing_type,b.call_type,b.total_minutes,b.total_used_minutes,b.remaining_minutes,
                          b.is_active,b.created_date,b.updated_date
                          FROM rc_billing b 
                          LEFT JOIN rc_users u ON b.user_id=u.id
                """
        if AppHelper.is_reseller(db):
            user_ids=get_jwt_identity()
            conditions.append(f"u.reseller_id != {user_ids}")
        #if user_id:
        #    conditions.append(f"u.id != {user_id}")
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY u.username"
        records = db.fetch_query(query)
        logwrite(f"Billing: Record: {query}")
        res = [{ 'id':record[0],'user_id': record[1],'username': record[2],
                  'billing_type':record[3],'call_type':record[4],
                 'total_minutes':record[5],'total_used_minutes':record[6],'remaining_minutes':record[7],
                 'is_active':record[8],'created_date':record[9],'updated_date':record[10]
                   } for record in records]
        return AppHelper.add_status_code({"status": 200, "data": res})
     

