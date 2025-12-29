# Filename: email_notifier.py
# Purpose : This script handles automated emails for Tellipsis portal
# Copyright : RingOnCore
#
# To run it everyday at 10pm, use cron method. Details below
#   type 'crontab -e' to edit your cron jobs.
#   0 22 * * * /usr/bin/python3 /usr/local/src/ringoncore/libs/email_notifier.py


import smtplib
import ssl
import psycopg2
import sys
from psycopg2 import sql
import os

import psutil
import random
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# Database connection parameters
hostname = os.getenv("DB_HOST")
username = os.getenv("DB_USER")
password = os.getenv("DB_PASSWORD")
database = os.getenv("DB_DATABASE")
port     = os.getenv("DB_PORT")
LOW_BAL_LIMIT = 1000


# Function to send email notification
def send_email_notification(subject, body, recipient_email):
	# Email configuration
	sender_email = 'billing@get8net.com'
	password = 'urauivcjkxjpwumu'
	recipients_emails = ['lakshman@ringoncore.com', 'info@ringoncore.com', 'vimlesh@ringoncore.com', 'pramod.kumar@ringoncore.com', 'ashik.ali@ringoncore.com' ]
	
	if recipient_email:
		recipients_emails.append(recipient_email)
	
	# SMTP server configuration (for Gmail)
	smtp_server = 'smtp.gmail.com'
	port = 587	# For starttls
	
	# Create a secure SSL context
	context = ssl.create_default_context()

	# Connect to the SMTP server
	with smtplib.SMTP(smtp_server, port) as server:
		server.starttls(context=context)  # Secure the connection
		server.login(sender_email, password)
		server.sendmail(sender_email, recipients_emails, f'Subject: {subject}\n\n{body}')
		print("Email has been sent to ", recipients_emails)

try:
	# Establish a connection to the PostgreSQL database
	connection = psycopg2.connect(
		host=hostname,
		user=username,
		password=password,
		dbname=database,
		port=port
	)

	# Create a cursor object using the connection
	cursor = connection.cursor()

	# Execute a sample query (replace with your actual query)

	query = "SELECT rc_users.username FROM rc_billing "
	query += f" JOIN rc_users ON rc_billing.user_id = rc_users.id"
	query += f" WHERE rc_billing.remaining_minutes < {LOW_BAL_LIMIT};"
				 
	#query ="SELECT rc_users.username FROM rc_billing JOIN rc_users ON rc_billing.user_id = rc_users.id
	#	 WHERE rc_billing.remaining_minutes < 10;"
	query = str(query)
	query = sql.SQL(query)
			
	cursor.execute(query)
	
	# Fetch and print the result
	low_bal_users =	 [name[0] for name in cursor.fetchall()]
	#print("Billing defaulters are:", low_bal_users)
	
	query = "select username from rc_users where is_active!='t' "
				 
	#query ="SELECT rc_users.username FROM rc_billing JOIN rc_users ON rc_billing.user_id = rc_users.id
	#	 WHERE rc_billing.remaining_minutes < 10;"
	query = str(query)
	query = sql.SQL(query)
			
	cursor.execute(query)
	
	# Fetch and print the result
	susp_users = len(cursor.fetchall())
	#print(f"Suspended count = {susp_users}")	

	# Close the cursor and connection
	cursor.close()
	connection.close()

	#send email notifications
	sub = 'Tellipsis Portal Alerts '
	bdy = f'These users {low_bal_users} have remaining minutes below {LOW_BAL_LIMIT}. \nTotal suspended users count = {susp_users}'
	print(f"Email sent as:\nSubject: {sub}\nBody: {bdy}")
	send_email_notification(sub,bdy,None)
		

except psycopg2.Error as e:
	print("Error connecting to PostgreSQL database:", e)
