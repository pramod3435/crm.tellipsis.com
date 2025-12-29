import os
import psycopg2
from psycopg2 import sql
from libs.logfile import logwrite

class DatabaseConnection:

    def connect(self):
        try:
            self.connection = psycopg2.connect(
              host=os.getenv("DB_HOST"),
              database=os.getenv("DB_DATABASE"),
              user=os.getenv("DB_USER"),
              password=os.getenv("DB_PASSWORD"),
              port=os.getenv("DB_PORT")
            )
            self.cursor = self.connection.cursor()
            return True
        except psycopg2.Error as e:
            logwrite(f"Error: Unable to connect to the database. {e}")
            return False

    def fetch_query(self, query, values=None,labels=False):
        try:
            query = str(query)
            query = sql.SQL(query)
            self.cursor.execute(query,values)
            if labels:
               columns = [desc[0] for desc in self.cursor.description]  # Get column names
               rows = self.cursor.fetchall()
               results = [dict(zip(columns, row)) for row in rows]
               return results

            rows = self.cursor.fetchall()
            #logwrite(f"fetch_query rows: {rows}")
            return rows
        except psycopg2.Error as e:
            logwrite(f"Error: Unable to execute the query. {e}")
            return False

    def execute_query(self, query, values=None):
        try:
            self.cursor.execute(query, values)
            logwrite(f"execute_query query res: {query}")
            self.connection.commit()
            logwrite("Query executed successfully.")
            return True
        except psycopg2.Error as e:
            self.connection.rollback()
            logwrite(f"Error: Unable to execute the query. {e}")
            return False

    def close_connection(self):
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
            logwrite("Connection closed.")
        return False

