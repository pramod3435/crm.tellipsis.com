import psycopg2

# Establish connection
connection = psycopg2.connect(
    host="localhost",
    database="ringoncore",
    user="ringoncore",
    password="ringoncore",
    port='5432'
)
cursor = connection.cursor()

try:
    # Define your SELECT query
    select_query = """
    SELECT * FROM rc_users
    """
    
    # Execute the query
    cursor.execute(select_query)
    
    # Fetch all the results
    rows = cursor.fetchall()
    
    # Process the results
    for row in rows:
        print(row)  # Or process the row data as needed
    
except Exception as e:
    print("Error:", e)

finally:
    # Close cursor and connection
    cursor.close()
    connection.close()
