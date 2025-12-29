from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite

class QueueResource(Resource):
    @jwt_required()
    def get(self):
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_queue", db):
            db.close_connection()
            return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

        name = request.args.get('name')
        user_id = request.args.get('user_id')
        conditions = []
        query = """
            SELECT queues.name, queues.strategy,queues.musiconhold, rc_users.id, rc_users.username,queues.timeout
            FROM queues
            LEFT JOIN rc_users ON queues.user_id = rc_users.id
        """

        if AppHelper.is_reseller(db):
            uid = get_jwt_identity()
            reseller_users = db.fetch_query("SELECT id FROM rc_users where  reseller_id= %s", (uid,))
            ids = tuple(user[0] for user in reseller_users)
            query = query + f" WHERE rc_users.id in %s" % (ids,)
            logwrite(f"31 query : {query}")
            
        if name:
            conditions.append(f"queues.name = '{name}'")
        if user_id:
            conditions.append(f"rc_users.id = {user_id}")
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY queues.name"
        queues = db.fetch_query(query)
        res = [{'name': queue[0], 'strategy': queue[1],'moh':queue[2], 
                'user_id': queue[3], 'username': queue[4],'ringtimeout':queue[5]} for queue in queues]
        db.close_connection()
        return AppHelper.add_status_code({"status": 200, "data": res})
    
    @jwt_required()
    def post(self): 
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_queue", db):
               return AppHelper.add_status_code({"status":403, "message": "Permission Denied"})

            data = request.get_json()

            if 'name' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "name field is missing"})

            if 'strategy' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "strategy field is missing"})

            if 'user_id' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "user_id field is missing"})

            if 'moh' not in data:
               db.close_connection()
               return AppHelper.add_status_code({"status": 400, "message": "moh field is missing"})

            ringtimeout=60
            if 'ringtimeout' in data:
                ringtimeout=data['ringtimeout']

            queue_name = f"{data['name']}_{data['user_id']}"
            #Check if the queuename is already exists
            query = f"SELECT COUNT(*) FROM queues WHERE name = '{queue_name}'"
            result = db.fetch_query(query)
            logwrite(f"result value: {result}")
            if result[0][0] > 0:
                db.close_connection()
                return AppHelper.add_status_code({"status":400, "message": f"Queue name Already Exists with name {data['name']} for this user"})

            query = f"""INSERT INTO queues (name,user_id,strategy,musiconhold,timeout,monitor_format) 
                          VALUES ('{queue_name}','{data['user_id']}','{data['strategy']}','{data['moh']}',{ringtimeout},'')"""
            resp = db.execute_query(query)
            db.close_connection()
            if(resp):
              return AppHelper.add_status_code({"status": 200, "message": "Queue Created Successfully."})
            else:
              return AppHelper.add_status_code({"status": 200, "message": "Queue Creation Failed"})
        except Exception as e:
            logwrite(f"Failed to create Queue Error: {str(e)}") 
            return AppHelper.add_status_code({"status": 400, "message": "Failed to create Queue"})

    @jwt_required()
    def put(self): #Update Queue
        try:
           db = AppHelper.get_db()
           if not AppHelper.has_permission("update_queue",db):
              db.close_connection()
              return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
           data = request.get_json()
    
           update_query = "UPDATE queues SET "
           update_values = []
    
           if 'name' not in data:
               return AppHelper.add_status_code({"status": 400, "message": "Queue name field is missing"})
    
           if 'user_id' not in data:
               return AppHelper.add_status_code({"status": 400, "message": "user id field is missing"})

           if 'strategy' in data:
               update_values.append(f"strategy='{data['strategy']}'")

           if 'moh' in data:
               update_values.append(f"musiconhold='{data['moh']}'")

           if 'ringtimeout' in data:
               update_values.append(f"timeout={data['ringtimeout']}")

           if not update_values:
               return AppHelper.add_status_code({"status": 400, "message": "No valid fields to update"})
    
           queue_name = data['name']
           user_id = data['user_id']
           update_query += ', '.join(update_values)
           update_query += f" WHERE name='{queue_name}' AND user_id={user_id}"

           if db.execute_query(update_query):
              return AppHelper.add_status_code({"status": 200, "message": f"{queue_name} queue updated successfully"})
           else:
              return AppHelper.add_status_code({"status": 300, "message": f"{queue_name} queue updation Failed"})
        except Exception as e:
           logwrite(f"Failed to update user. Error: {str(e)}")
        finally:
           db.close_connection()
           logwrite(f"Finally close database")


class GetUserQueues(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_queue",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        user_id = request.args.get('user_id')
        if not user_id or user_id == 'None':
           return AppHelper.add_status_code({"status":403,"message":"user id field is missing"})
        query = f"SELECT name FROM queues WHERE user_id={user_id}"
        queues = db.fetch_query(query)
        res = [queue[0] for queue in queues]
        return AppHelper.add_status_code({"status": 200, "data": res})

class GetUserProfileQueues(Resource):
    @jwt_required()
    def get(self): #Fetch one record or multiple record
        db = AppHelper.get_db()
        if not AppHelper.has_permission("list_user_queue",db):
           db.close_connection()
           return AppHelper.add_status_code({"status":403,"message":"Permission Denied"})
        user_id = get_jwt_identity() 
        if not user_id:
           return AppHelper.add_status_code({"status":403,"message":"user id field is missing"})
        query = f"SELECT name FROM queues WHERE user_id={user_id}"
        queues = db.fetch_query(query)
        res = [queue[0] for queue in queues]
        return AppHelper.add_status_code({"status": 200, "data": res})


