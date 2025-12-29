from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
from datetime import datetime, time

class RedirectGroupDetail(Resource):
    @jwt_required()
    def get(self):
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("list_redirect_group_detail", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            camp_id = request.args.get('camp_id')
            
            if not camp_id:
                return AppHelper.add_status_code({"status": 400, "message": "campaign_id is missing"})
            
            query = """SELECT rgd.id, rgd.redirect_group_id, rg.group_name, ru.username, rgd.buyer_name, rgd.forward_number,
                              rgd.weightage,rgd.cc,rgd.current_cc,
                              rgd.daily_limit, rgd.status,rgd.current_daily_limit,
                              TO_CHAR(rgd.working_start_time,'HH24:MI:SS') working_start_time,
                              TO_CHAR(rgd.working_end_time,'HH24:MI:SS') working_end_time,
                              rgd.follow_working_time,rgd.created_at,rgd.ring_timeout
                       FROM rc_redirect_group_details rgd
                       JOIN rc_redirect_groups rg ON rgd.redirect_group_id = rg.id
                       JOIN rc_users ru ON ru.id = rg.user_id
                       """
            #TO_CHAR(rgd.created_at,'YYYY:MM:DD HH24:MI:SS') created_at
            query = query + f" WHERE rg.id='{camp_id}'"
            query = query + " ORDER BY rgd.redirect_group_id"
            groups = db.fetch_query(query,None,True)
            if not groups:
                return AppHelper.add_status_code({"status": 404, "message": "No redirect group details found"})

            return AppHelper.add_status_code({"status": 200, "data": groups})

        finally:
            db.close_connection()
 

    @jwt_required()
    def post(self):  # Create rc_redirect_group_details
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("create_redirect_group_detail", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()
            required_fields = ['redirect_group_id','buyer_name','forward_number',
                               'cc','weightage','daily_limit' ]


            for field in required_fields:
                if field not in data:
                    return AppHelper.add_status_code({"status": 400, f"message": "{field} field is missing"})

            if 'forward_number' in data:
                query = f"""SELECT COUNT(*) FROM rc_redirect_group_details 
                            WHERE redirect_group_id={data['redirect_group_id']} 
                                  AND forward_number='{data['forward_number']}'"""

                if db.fetch_query(query)[0][0] > 0:
                    return AppHelper.add_status_code({"status": 400, "message": "Forward number already exists for this redirect group"})

            # Prepare query with placeholders (%s)
            columns = ', '.join(data.keys())
            placeholders = ', '.join(['%s'] * len(data))
            query = f"INSERT INTO rc_redirect_group_details ({columns}) VALUES ({placeholders})"

            if db.execute_query(query,tuple(data.values())):
                return AppHelper.add_status_code({"status": 200, "message": "Redirect group detail created successfully"})
            else:
                return AppHelper.add_status_code({"status": 300, "message": "Creation failed"})
        except Exception as e:
            logwrite(f"Failed to create redirect group detail. Error: {str(e)}")
        finally:
            db.close_connection() 

    @jwt_required()
    def put(self):
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("update_redirect_group_detail", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()
            detail_id = data.get('id')
            # Ensure the 'id' field is present
            if not detail_id:
                return AppHelper.add_status_code({"status": 400, "message": "id field is missing"})

            redirect_group_id = data.get('redirect_group_id')
            if not redirect_group_id:
                return AppHelper.add_status_code({"status": 400, "message": "redirect_group_id field is missing"})

            # Fetch the existing record to compare changes
            query = f"SELECT * FROM rc_redirect_group_details WHERE id = {detail_id}"
            existing_detail = db.fetch_query(query,None,True)

            if not existing_detail:
                return AppHelper.add_status_code({"status": 404, "message": "Detail not found"})

            update_values = []

            if 'buyer_name' in data and existing_detail[0]['buyer_name'] != data['buyer_name']:
                update_values.append(f"buyer_name='{data['buyer_name']}'")

            if 'forward_number' in data and existing_detail[0]['forward_number'] != data['forward_number']:
                # Check if the combination of forward_number and redirect_group_id already exists
                check_query = f"SELECT COUNT(*) FROM rc_redirect_group_details WHERE forward_number = %s AND redirect_group_id = %s AND id != %s"
                params = (data['forward_number'], redirect_group_id, detail_id)
                if db.fetch_query(check_query, params)[0][0] > 0:
                    return AppHelper.add_status_code({"status": 400, "message": "The combination of forward_number and redirect_group_id already exists."})
                update_values.append(f"forward_number='{data['forward_number']}'")

            if 'weightage' in data and existing_detail[0]['weightage'] != data['weightage']:
                update_values.append(f"weightage='{data['weightage']}'")

            if 'cc' in data and existing_detail[0]['cc'] != data['cc']:
                update_values.append(f"cc='{data['cc']}'")

            if 'daily_limit' in data and existing_detail[0]['daily_limit'] != data['daily_limit']:
                update_values.append(f"daily_limit='{data['daily_limit']}'")

            if 'status' in data and existing_detail[0]['status'] != data['status']:
                update_values.append(f"status='{data['status']}'")

            if 'working_start_time' in data and existing_detail[0]['working_start_time'] != data['working_start_time']:
                update_values.append(f"working_start_time='{data['working_start_time']}'")

            if 'working_end_time' in data and existing_detail[0]['working_end_time'] != data['working_end_time']:
                update_values.append(f"working_end_time='{data['working_end_time']}'")

            if 'follow_working_time' in data and existing_detail[0]['follow_working_time'] != data['follow_working_time']:
                update_values.append(f"follow_working_time='{data['follow_working_time']}'")            

            if 'ring_timeout' in data and existing_detail[0]['ring_timeout'] != data['ring_timeout']:
                update_values.append(f"ring_timeout='{data['ring_timeout']}'")            

            update_query = f"UPDATE rc_redirect_group_details SET {', '.join(update_values)} WHERE id = {detail_id}"
            logwrite(f"Buyer Update Query: {update_query}")
            if db.execute_query(update_query):
                return AppHelper.add_status_code({"status": 200, "message": "Detail updated successfully"})
            else:
                return AppHelper.add_status_code({"status": 300, "message": "Update failed"})
        except Exception as e:
            logwrite(f"Failed to update detail. Error: {str(e)}")
        finally:
            db.close_connection()

    @jwt_required()
    def delete(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("delete_redirect_group_detail", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()

            # Ensure 'id' field is present
            if 'id' not in data:
                return AppHelper.add_status_code({"status": 400, "message": "ID field is missing"})

            detail_ids = data['id']

            # Convert to list if it's a single value
            if isinstance(detail_ids, int):
                detail_ids = [detail_ids]
            elif not isinstance(detail_ids, list):
                return AppHelper.add_status_code({"status": 400, "message": "Invalid ID format, must be an integer or list"})

            if not detail_ids:  # Check if the list is empty
                return AppHelper.add_status_code({"status": 400, "message": "ID list cannot be empty"})

            # Check if records exist before attempting deletion
            placeholders = ','.join(['%s'] * len(detail_ids))
            check_query = f"SELECT COUNT(*) FROM rc_redirect_group_details WHERE id IN ({placeholders})"
            existing_count = db.fetch_query(check_query, tuple(detail_ids))[0][0]

            if existing_count == 0:
                return AppHelper.add_status_code({"status": 404, "message": "No matching records found"})

            # Delete matching records
            delete_query = f"DELETE FROM rc_redirect_group_details WHERE id IN ({placeholders})"
            deleted = db.execute_query(delete_query, tuple(detail_ids))

            if deleted:
                return AppHelper.add_status_code({"status": 200, "message": f"{existing_count} detail(s) deleted successfully"})
            else:
                return AppHelper.add_status_code({"status": 300, "message": "Deletion failed"})

        except Exception as e:
            logwrite(f"Failed to delete details. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": "Internal server error"})
        
        finally:
            db.close_connection()


class GetUserRedirectGroupDetails(Resource):
    @jwt_required()
    def get(self):
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("user_list_redirect_group_detail", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            camp_id = request.args.get('camp_id')
            user_id = get_jwt_identity()
            
            if not camp_id:
                return AppHelper.add_status_code({"status": 400, "message": "campaign_id is missing"})
            
            query = """SELECT rgd.id, rgd.redirect_group_id, rg.group_name, ru.username, rgd.buyer_name, rgd.forward_number,
                              rgd.weightage, rgd.cc, rgd.daily_limit, rgd.status, 
                              rgd.current_cc,
                              rgd.current_daily_limit,
                              TO_CHAR(rgd.working_start_time,'HH24:MI:SS') working_start_time,
                              TO_CHAR(rgd.working_end_time,'HH24:MI:SS') working_end_time,
                              rgd.follow_working_time,rgd.created_at,rgd.ring_timeout
                       FROM rc_redirect_group_details rgd
                       JOIN rc_redirect_groups rg ON rgd.redirect_group_id = rg.id
                       JOIN rc_users ru ON ru.id = rg.user_id
                       """
            
            #TO_CHAR(rgd.created_at,'YYYY:MM:DD HH24:MI:SS') created_at
            query = query + f" WHERE rg.id='{camp_id}' AND rg.user_id='{user_id}'"
            query = query + " ORDER BY rgd.buyer_name asc"
            groups = db.fetch_query(query,None,True)
            if not groups:
                return AppHelper.add_status_code({"status": 404, "message": "No redirect group details found"})
            return AppHelper.add_status_code({"status": 200, "data": groups})

        finally:
            db.close_connection()     

    @jwt_required()
    def post(self):  # Create rc_redirect_group_details
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("user_create_redirect_group_detail", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            user_id = get_jwt_identity()
            data = request.get_json()
            required_fields = ['redirect_group_id','buyer_name','forward_number',
                               'cc','weightage','daily_limit' ]


            for field in required_fields:
                if field not in data:
                    return AppHelper.add_status_code({"status": 400, f"message": "{field} field is missing"})

            if 'forward_number' in data:
                query = f"""SELECT COUNT(*) FROM rc_redirect_group_details 
                            WHERE redirect_group_id={data['redirect_group_id']} 
                                  AND forward_number='{data['forward_number']}'"""

                if db.fetch_query(query)[0][0] > 0:
                    return AppHelper.add_status_code({"status": 400, "message": "Forward number already exists for this redirect group"})

            # Prepare query with placeholders (%s)
            columns = ', '.join(data.keys())
            placeholders = ', '.join(['%s'] * len(data))
            query = f"INSERT INTO rc_redirect_group_details ({columns}) VALUES ({placeholders})"
            
            if db.execute_query(query,tuple(data.values())):
                return AppHelper.add_status_code({"status": 200, "message": "Redirect group detail created successfully"})
            else:
                return AppHelper.add_status_code({"status": 300, "message": "Creation failed"})
        except Exception as e:
            logwrite(f"Failed to create redirect group detail. Error: {str(e)}")
        finally:
            db.close_connection() 

    @jwt_required()
    def put(self):
        try:
            db = AppHelper.get_db()
            if not AppHelper.has_permission("user_update_redirect_group_detail", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})
            
            user_id = get_jwt_identity()
            data = request.get_json()
            detail_id = data.get('id')
            working_start_time = data.get('working_start_time')
            working_end_time  = data.get('working_end_time')
            # Ensure the 'id' field is present
            if not detail_id:
                return AppHelper.add_status_code({"status": 400, "message": "id field is missing"})

            redirect_group_id = data.get('redirect_group_id')
            if not redirect_group_id:
                return AppHelper.add_status_code({"status": 400, "message": "redirect_group_id field is missing"})

            # Fetch the existing record to compare changes
            query = f"SELECT * FROM rc_redirect_group_details WHERE id = {detail_id}"
            existing_detail = db.fetch_query(query,None,True)

            if not existing_detail:
                return AppHelper.add_status_code({"status": 404, "message": "Detail not found"})

            update_values = []

            if 'buyer_name' in data and existing_detail[0]['buyer_name'] != data['buyer_name']:
                update_values.append(f"buyer_name='{data['buyer_name']}'")

            if 'forward_number' in data and existing_detail[0]['forward_number'] != data['forward_number']:
                # Check if the combination of forward_number and redirect_group_id already exists
                check_query = f"SELECT COUNT(*) FROM rc_redirect_group_details WHERE forward_number = %s AND redirect_group_id = %s AND id != %s"
                params = (data['forward_number'], redirect_group_id, detail_id)
                if db.fetch_query(check_query, params)[0][0] > 0:
                    return AppHelper.add_status_code({"status": 400, "message": "The combination of forward_number and redirect_group_id already exists."})
                update_values.append(f"forward_number='{data['forward_number']}'")

            if 'weightage' in data and existing_detail[0]['weightage'] != data['weightage']:
                update_values.append(f"weightage='{data['weightage']}'")

            if 'cc' in data and existing_detail[0]['cc'] != data['cc']:
                logwrite(f"<<<<<<<BUYER UPDATE>>old<<<<<<<<<<<<{existing_detail[0]}>>>>>>>>>>>>>>new<<<<{data}>>>>>>>")
                update_values.append(f"cc='{data['cc']}'")

            if 'daily_limit' in data and existing_detail[0]['daily_limit'] != data['daily_limit']:
                update_values.append(f"daily_limit='{data['daily_limit']}'")

            if 'status' in data and existing_detail[0]['status'] != data['status']:
                update_values.append(f"status='{data['status']}'")

            if working_start_time and existing_detail[0]['working_start_time'] != data['working_start_time']:
                update_values.append(f"working_start_time='{working_start_time}'")

            if working_end_time  and existing_detail[0]['working_end_time'] != data['working_end_time']:
                update_values.append(f"working_end_time='{working_end_time}'")

            if 'follow_working_time' in data and existing_detail[0]['follow_working_time'] != data['follow_working_time']:
                update_values.append(f"follow_working_time='{data['follow_working_time']}'")            

            if 'ring_timeout' in data and existing_detail[0]['ring_timeout'] != data['ring_timeout']:
                update_values.append(f"ring_timeout='{data['ring_timeout']}'")            

            update_query = f"UPDATE rc_redirect_group_details SET {', '.join(update_values)} WHERE id = {detail_id}"
            
            if db.execute_query(update_query):
                return AppHelper.add_status_code({"status": 200, "message": "Detail updated successfully"})
            else:
                return AppHelper.add_status_code({"status": 300, "message": "Update failed"})
        except Exception as e:
            logwrite(f"Failed to update detail. Error: {str(e)}")
        finally:
            db.close_connection()              
 
    @jwt_required()
    def delete(self):
        db = AppHelper.get_db()
        try:
            if not AppHelper.has_permission("user_delete_redirect_group_detail", db):
                return AppHelper.add_status_code({"status": 403, "message": "Permission Denied"})

            data = request.get_json()

            # Ensure 'id' field is present
            if 'id' not in data:
                return AppHelper.add_status_code({"status": 400, "message": "ID field is missing"})

            detail_ids = data['id']

            # Convert to list if it's a single value
            if isinstance(detail_ids, int):
                detail_ids = [detail_ids]
            elif not isinstance(detail_ids, list):
                return AppHelper.add_status_code({"status": 400, "message": "Invalid ID format, must be an integer or list"})

            if not detail_ids:  # Check if the list is empty
                return AppHelper.add_status_code({"status": 400, "message": "ID list cannot be empty"})

            # Check if records exist
            placeholders = ','.join(['%s'] * len(detail_ids))
            check_query = f"SELECT COUNT(*) FROM rc_redirect_group_details WHERE id IN ({placeholders})"
            existing_records = db.fetch_query(check_query, tuple(detail_ids))

            if not existing_records or not isinstance(existing_records[0], (list, tuple)):
                logwrite("Error: Unexpected format from fetch_query()")
                return AppHelper.add_status_code({"status": 500, "message": "Database fetch error"})

            existing_count = existing_records[0][0]

            if existing_count == 0:
                return AppHelper.add_status_code({"status": 404, "message": "No matching records found"})

            # Delete matching records
            delete_query = f"DELETE FROM rc_redirect_group_details WHERE id IN ({placeholders})"
            deleted = db.execute_query(delete_query, tuple(detail_ids))
            
            if deleted:
                return AppHelper.add_status_code({"status": 200, "message": f"{existing_count} detail(s) deleted successfully"})
            else:
                logwrite(f"Deletion failed for IDs: {detail_ids}")
                return AppHelper.add_status_code({"status": 300, "message": "Deletion failed"})

        except Exception as e:
            logwrite(f"Failed to delete details. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": f"Internal server error: {str(e)}"})
        
        finally:
            db.close_connection()



