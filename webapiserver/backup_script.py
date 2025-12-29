import psycopg2
import sys
from datetime import datetime, timedelta

# Database configuration
DB_CONFIG = {
    "dbname": "ringoncore",
    "user": "ringoncore",
    "password": "ringoncore",
    "host": "localhost",  # e.g., 'localhost'
    "port": "5432",       # Default PostgreSQL port
}

def archive_old_data():
    try:
        # Connect to the PostgreSQL database
        connection = psycopg2.connect(**DB_CONFIG)
        cursor = connection.cursor()

        # Calculate the cutoff date (3 months ago)
        cutoff_date = datetime.now() - timedelta(days=100)
        cutoff_date_only = "2025-08-01"#cutoff_date.date()
        print(f"Cutoff date: {cutoff_date_only}")

        # Copy data older than 3 months to the backup table
        copy_query = f"""
        INSERT INTO public.cdr_backup
        SELECT *
        FROM public.cdr
        WHERE date(start_at) < '{cutoff_date_only}'
        """
        print(copy_query)
        #sys.exit(1)
        cursor.execute(copy_query)
        rows_copied = cursor.rowcount
        print(f"Rows copied: {rows_copied}")

        #Delete the copied rows from the original table
        delete_query = f"""
        DELETE FROM public.cdr
        WHERE date(start_at) < '{cutoff_date_only}'
        """
        print(delete_query)

        if rows_copied > 0:  
          cursor.execute(delete_query)
          rows_deleted = cursor.rowcount
          print(f"Rows deleted: {rows_deleted}")
        else:
          print(f"No rows copied")

        # Commit the transaction
        connection.commit()
    except Exception as e:
        print(f"Error occurred: {e}")
        if connection:
            connection.rollback()  # Rollback on error
    finally:
        # Close the connection
        if cursor:
            cursor.close()
        if connection:
            connection.close()

if __name__ == "__main__":
    archive_old_data()

"""
CREATE TABLE public.cdr_backup (
    accountcode       VARCHAR(80),
    did_number        VARCHAR(80),
    call_direction    VARCHAR(80),
    src               VARCHAR(80),
    dst               VARCHAR(80),
    dcontext          VARCHAR(80),
    clid              VARCHAR(80),
    channel           VARCHAR(80),
    dstchannel        VARCHAR(80),
    lastapp           VARCHAR(80),
    lastdata          VARCHAR(80),
    start_at          TIMESTAMP WITHOUT TIME ZONE,
    answer_at         TIMESTAMP WITHOUT TIME ZONE,
    end_at            TIMESTAMP WITHOUT TIME ZONE,
    duration          INTEGER,
    billsec           INTEGER,
    disposition       VARCHAR(45),
    amaflags          VARCHAR(45),
    userfield         VARCHAR(256),
    uniqueid          VARCHAR(150),
    linkedid          VARCHAR(150),
    peeraccount       VARCHAR(80),
    sequence          INTEGER,
    recording_path    TEXT,
    user_id           INTEGER,
    campaign_name     VARCHAR,
    forwarded_number  VARCHAR,
    hangup_reason     VARCHAR(128),
    buyer_name        VARCHAR(128),
    hangupsource      VARCHAR,
    status            VARCHAR(128),
    dialstring        VARCHAR(512)
);

"""
