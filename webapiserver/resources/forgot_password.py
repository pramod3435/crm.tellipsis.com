from flask import Flask, request, jsonify,Response
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from libs.db import DatabaseConnection
from flask_restful import Resource, Api
from libs.app_helper import AppHelper
from libs.logfile import logwrite
import smtplib
import random
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import timedelta


class ForgotPassword(Resource):

    #@jwt_required()
    def post(self):
        #try:
            db = AppHelper.get_db()

            data = request.json
            email_id = data.get('email_id')

            if not email_id:
                return AppHelper.add_status_code({"status": 400, "message": "email_id is required"})

            # Check if the user exists
            query = "SELECT id, username FROM rc_users WHERE emailid = %s"
            user = db.fetch_query(query, (email_id,))

            if not user:
                return AppHelper.add_status_code({"status": 404, "message": "Email not found"})

            # Generate OTP
            otp = random.randint(100000, 999999)
            
            # Save OTP to database (assuming you have an OTP column in rc_users)
            update_otp_query = "UPDATE rc_users SET otp = %s WHERE emailid = %s"
            db.execute_query(update_otp_query, (otp, email_id))

            # Check if the user exists
            query = "SELECT id, username FROM rc_users WHERE emailid = %s"
            user = db.fetch_query(query, (email_id,))

            if not user:
                return AppHelper.add_status_code({"status": 404, "message": "Email not found"})

            reset_token = create_access_token(identity=user[0][0], expires_delta=timedelta(hours=1))
            # Send OTP email
            subject = "Your OTP for Password Reset"
            body = f"Hi {user[0][1]},\n\nYour OTP for password reset is: {otp}\n\n"
            body += f"https://forwarding.tellipsis.com/reset-password?token={reset_token}\n\n"
            body += "If you did not request a password reset, please ignore this email.\n\nThanks,\nTellipsis Team"
            
            if send_email(email_id, subject, body):
                return AppHelper.add_status_code({"status": 200, "message": "OTP sent on your email id successfully"})
            else:
                return AppHelper.add_status_code({"status": 500, "message": "Failed to send OTP email"})

        #except Exception as e:
        #    logwrite(f"Failed to process forgot password request. Error: {str(e)}")
        #    return AppHelper.add_status_code({"status": 500, "message": "Internal Server Error"})
        #finally:
        #    db.close_connection()


def send_email(to_email, subject, body):
    try:
        #sender_email = "noreplytellipsis@gmail.com"  # Your email address
        #sender_password = "yoslrlojaitzbjcw"  # Your email password (or app password if 2FA is enabled)
        sender_email = "noreply@tellipsis.com"  # Your email address
        sender_password = "dzrqndkhhbdacvhc"  # Your email password (or app password if 2FA is enabled)
        
        # Create the email
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))

        # Connect to the server and send the email
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, to_email, msg.as_string())
        server.quit()

        return True
    except Exception as e:
        logwrite(f"Failed to send email. Error: {str(e)}")
        return False

class ForgotResetPassword(Resource):
    
    #@jwt_required()  
    def put(self):
        try:
            db = AppHelper.get_db()

            data = request.json
            username = data.get('username')
            otp = data.get('otp')
            new_password = data.get('new_password')
            confirm_password = data.get('confirm_password')

            if not username or not otp or not new_password or not confirm_password:
                return AppHelper.add_status_code({"status": 400, "message": "All fields are required"})

            if new_password != confirm_password:
                return AppHelper.add_status_code({"status": 400, "message": "Passwords do not match"})

            # Step 1: Check if username and OTP exist in one query
            query = "SELECT id FROM rc_users WHERE username = %s AND otp = %s"
            result = db.fetch_query(query, (username, otp))

            if not result:
                return AppHelper.add_status_code({"status": 404, "message": "Username or OTP does not match"})

            user_id = result[0][0]  # Get the user ID

            # Debugging log
            logwrite(f"User ID found for password reset: {user_id}")

            # Step 2: Securely update the password
            update_query = "UPDATE rc_users SET password = %s WHERE id = %s"
            update_status = db.execute_query(update_query, (new_password, user_id))

            if update_status:
                return AppHelper.add_status_code({"status": 200, "message": "Password updated successfully"})
            else:
                return AppHelper.add_status_code({"status": 500, "message": "Password update failed"})

        except Exception as e:
            logwrite(f"Failed to update password. Error: {str(e)}")
            return AppHelper.add_status_code({"status": 500, "message": f"Internal Server Error: {str(e)}"})

        finally:
            db.close_connection()

