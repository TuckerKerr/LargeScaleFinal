from dotenv import load_dotenv
load_dotenv()  # reads .env and adds those pairs to os.environ

import os
import psycopg
from psycopg.rows import dict_row


conn_info = psycopg.connect(
    host=os.environ["PGHOST"],
    port=int(os.environ["PGPORT"]),
    dbname=os.environ["PGDATABASE"],
    user=os.environ["PGUSER"],
    password=os.environ["PGPASSWORD"],
)

def commitQueries():
    try:
        conn_info.commit()
    except Exception:
        conn_info.rollback()
        raise
    return
    

def createTables():
    conn_info.execute("""
        CREATE TABLE IF NOT EXISTS events (
            event_id BIGSERIAL PRIMARY KEY,
            event_name VARCHAR(255) NOT NULL,
            campus VARCHAR(255) NOT NULL,
            room INT NOT NULL,
            capacity INT NOT NULL,
            date TIMESTAMPTZ
        );

        CREATE TABLE IF NOT EXISTS users (
            user_id BIGSERIAL PRIMARY KEY,
            name VARCHAR(255) NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS registration(
            request_id BIGSERIAL PRIMARY KEY,
            event_id INT REFERENCES events(event_id),
            username VARCHAR(255) REFERENCES users(name),
            requested_at TIMESTAMPTZ,
            status TEXT NOT NULL CHECK (status IN ('pending', 'confirmed', 'rejected', 'cancelled')),
            rejection_reason TEXT,
            redis_message_id TEXT UNIQUE,
            CHECK ((status = 'rejected') = (rejection_reason IS NOT NULL))
        );

        CREATE TABLE venue_changes (
            change_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            event_id BIGINT NOT NULL REFERENCES events(event_id),
            old_room INTEGER,
            new_room INTEGER NOT NULL,
            changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE IF NOT EXISTS notify (
            notif_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            change_id BIGINT NOT NULL REFERENCES venue_changes(change_id),
            event_id BIGINT NOT NULL REFERENCES events(event_id),
            username VARCHAR(255) NOT NULL REFERENCES users(name),
            status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'delivered', 'failed')),
            delivered_at TIMESTAMPTZ,
            redis_message_id TEXT UNIQUE,
            failure_reason TEXT,
            CONSTRAINT notify_change_recipient_unique UNIQUE (change_id, username)
        );

        CREATE VIEW events_north AS
        SELECT * FROM events WHERE campus = 'North Campus';

        CREATE VIEW events_south AS
        SELECT * FROM events WHERE campus = 'South Campus';

        CREATE VIEW events_reconstructed AS
        SELECT * FROM events_north
        UNION ALL
        SELECT * FROM events_south
    """)
    return

def createProcedures():
    conn_info.execute("""
        CREATE OR REPLACE FUNCTION check_attendance()
            RETURNS TABLE (
                event_id BIGINT,
                event_name VARCHAR(255),
                campus VARCHAR(255),
                room INT,
                capacity INTEGER,
                registered_count BIGINT
            )
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RETURN QUERY
                SELECT
                    e.event_id,
                    e.event_name,
                    e.campus,
                    e.room,
                    e.capacity,
                    COUNT(DISTINCT r.username)
                FROM events AS e
                LEFT JOIN registration AS r
                    ON r.event_id = e.event_id
                    AND r.status = 'confirmed'
                GROUP BY
                    e.event_id,
                    e.event_name,
                    e.campus,
                    e.capacity
                ORDER BY e.event_id;
            END;
            $$;

        CREATE OR REPLACE PROCEDURE check_event_attendance(
            IN p_event_id INTEGER,
            OUT event_name VARCHAR(255),
            OUT capacity INTEGER,
            OUT registered_count BIGINT
        )
        LANGUAGE plpgsql
        AS $$
        BEGIN
            SELECT
                e.event_name,
                e.capacity,
                COUNT(DISTINCT r.username)
            INTO
                event_name,
                capacity,
                registered_count
            FROM events AS e
            LEFT JOIN registration AS r
                ON r.event_id = e.event_id
                AND r.status = 'confirmed'
            WHERE e.event_id = p_event_id
            GROUP BY e.event_id, e.event_name, e.capacity;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Event ID % does not exist', p_event_id;
            END IF;
        END;
        $$;

        CREATE OR REPLACE PROCEDURE save_registration(
            p_event_id INT,
            p_username VARCHAR,
            p_requested_at TIMESTAMPTZ,
            p_status TEXT,
            p_rejection_reason TEXT,
            p_redis_message_id TEXT
        )
        LANGUAGE plpgsql
        AS $$
        BEGIN
            INSERT INTO registration (
                event_id, username, requested_at, status,
                rejection_reason, redis_message_id
            ) VALUES (
                p_event_id, p_username, p_requested_at, p_status,
                p_rejection_reason, p_redis_message_id
            );
        END;
        $$;

        CREATE OR REPLACE PROCEDURE save_notification(
            p_change_id BIGINT,
            p_username VARCHAR,
            p_changed_at TIMESTAMPTZ,
            p_status TEXT,
            p_redis_message_id TEXT,
            p_failure_reason TEXT
        )
        LANGUAGE plpgsql
        AS $$
        BEGIN
            UPDATE notify
            SET delivered_at = CASE
                    WHEN p_status = 'delivered' THEN COALESCE(p_changed_at, now())
                END,
                redis_message_id = p_redis_message_id,
                failure_reason = p_failure_reason,
                status = p_status
            WHERE change_id = p_change_id
            AND username = p_username
            AND status = 'pending';
        END;
        $$;
    """)
    return

def insertEvents():
    conn_info.execute("""
        INSERT INTO events(event_name, campus, capacity, date) VALUES
            ('San Francisco 49ers Fan Watch Party', 'North Campus', 1,  49, '2026-12-06 16:25:00-05:00'),
            ('Miami Heat Fan Watch Party', 'South Campus', 8, 30,  '2026-12-09 19:30:00-05:00'),
            ('WWE History Night: Ric Flair Career Discussion', 'North Campus', 2, 16, '2026-12-11 18:00:00-05:00');

    """)
    return

def insertUsers():
    conn_info.execute("""
        INSERT INTO users (name) VALUES
            ('Avery Brooks'),
            ('Jordan Lee'),
            ('Morgan Patel'),
            ('Taylor Nguyen'),
            ('Riley Johnson'),
            ('Cameron Rivera'),
            ('Casey Kim'),
            ('Jamie Thompson'),
            ('Alex Martinez'),
            ('Quinn Davis'),
            ('Sam Wilson'),
            ('Reese Brown'),
            ('Skyler Ahmed'),
            ('Parker Garcia'),
            ('Drew Robinson'),
            ('Jesse Clark'),
            ('Emerson Lewis'),
            ('Sage Walker'),
            ('Blair Chen'),
            ('Rowan Mitchell');    
    """)
    return

def reserveEvent(username, event, requested_at=None, message_id=None):
    with conn_info.transaction(), conn_info.cursor() as cursor:

        cursor.execute("""
            SELECT event_id FROM events WHERE event_id = %s FOR UPDATE
        """, (event,))
        if cursor.fetchone() is None:
            raise ValueError(f"Event {event} does not exist")

        if message_id is not None:
            cursor.execute(
                """
                SELECT status, rejection_reason
                FROM registration
                WHERE redis_message_id = %s
                """,
                (message_id,),
            )
            existing = cursor.fetchone()
            if existing is not None:
                return {
                    "status": existing[0],
                    "rejection_reason": existing[1],
                }
        cursor.execute("CALL check_event_attendance(%s, NULL, NULL, NULL)", (event,),)
        __, capacity, registered_count = cursor.fetchone()

        cursor.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM registration
                WHERE event_id = %s
                  AND username = %s
                  AND status = 'confirmed'
            )
            """,
            (event, username),
        )
        registered = cursor.fetchone()[0]
        rejection_reason = None
        if registered:
            rejection_reason = "already_reserved"
        elif registered_count >= capacity:
            rejection_reason = "event_full"
        
        status = "rejected" if rejection_reason else "confirmed"

        cursor.execute("""
            CALL save_registration(%s, %s, %s, %s, %s, %s)
        """, (event, username, requested_at, status, rejection_reason, message_id))

        if message_id == "9999999999999-0":
            raise RuntimeError("Milestone 2: Failure after insert")

        return {"status": status, "rejection_reason": rejection_reason}

def getEvents():
    with conn_info.cursor(row_factory=dict_row) as cursor:
        cursor.execute("SELECT * FROM check_attendance()")
        return cursor.fetchall()

def getEventsForAttendee(username):
    with conn_info.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT e.*,
                EXISTS (
                    SELECT 1
                    FROM registration AS r
                    WHERE r.event_id = e.event_id
                    AND r.username = %s
                    AND r.status = 'confirmed'
                ) AS already_registered
            FROM check_attendance() AS e
            JOIN events as venue on venue.event_id = e.event_id
            ORDER BY e.event_id;
            """,
            (username,),
        )
        return cursor.fetchall()

def getSingleEvent(event):
    with conn_info.cursor(row_factory=dict_row) as cursor:
        cursor.execute("CALL check_event_attendance(%s, NULL, NULL, NULL)", (event,))
        return cursor.fetchone()
        
def getReservationOutcome(message_id):
    with conn_info.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT status, rejection_reason, requested_at FROM registration
            WHERE redis_message_id = %s
            """,
            (message_id,),
        )
        return cursor.fetchone()

def getUser(username):
    with conn_info.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT user_id FROM users WHERE name = %s
            """,
            (username,),
        )
        response = cursor.fetchone()
        if response is None:
            return "No User Exists"
        else:   
            return response

def cancelRegistration(username, event):
    with conn_info.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT
                e.event_name,
                r.redis_message_id AS message_id,
                (r.status = 'confirmed') AS attending
            FROM registration AS r
            JOIN events AS e ON e.event_id = r.event_id
            WHERE r.username = %s AND e.event_id = %s AND r.status = 'confirmed'
            """,
            (username, event,),
        )
        
        response = cursor.fetchone()
        if response is None:
            return None
        message_id = response["message_id"]

        cursor.execute(
            """
            UPDATE registration
            SET status = 'cancelled'
            WHERE redis_message_id = %s AND status = 'confirmed'
            RETURNING event_id, status
            """,
            (message_id,),
        )

        real = cursor.fetchone()
        commitQueries()
        return real

def changeRoom(event_id, room):
    #CHANGE THE EVENT ROOM NUMBER
    with conn_info.transaction(), conn_info.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT room FROM events WHERE event_id = %s FOR UPDATE
            """,
            (event_id,),
        )
        event = cursor.fetchone()

        if event is None:
            raise ValueError(f"Event {event_id} does not exist")

        old_room = event["room"]

        if old_room == room:
            raise ValueError(f"Room did not change")

        cursor.execute(
            """
            UPDATE events SET room = %s WHERE event_id = %s
            """,
            (room, event_id,),
        )

        cursor.execute(
            """
            INSERT INTO venue_changes (event_id, old_room, new_room)
            VALUES (%s, %s, %s)
            RETURNING change_id
            """,
            (event_id, old_room, room),
        )
        change_id = cursor.fetchone()["change_id"]

        #WHEN CHANGED, PUSH BACK A LIST OF ALL USERS WHO WERE REGISTERED TO THAT EVENT
        cursor.execute(
            """
            INSERT into notify (change_id, event_id, username)
            SELECT DISTINCT %s, r.event_id, r.username
            FROM registration as r
            WHERE r.event_id = %s
            AND r.status = 'confirmed'
            RETURNING username
            """,
            (change_id, event_id,),
        )
        users = cursor.fetchall()

        if room == 10:
            raise RuntimeError("Milestone 3: Failure after insert")

        print(f"Change ID: {change_id}, USERS: {users}")

        return {
            "change_id": change_id,
            "users": users
        }
        

def notifyUser(username, message_id=None, change_id=None):
    #SEND NOTIFICATION INFORMATION TO THE DATABASE
    #IF SENT PROPERLY, MARK AS DELIVERED
    change_id = int(change_id)
    print(f"PRINTING FROM NOTIFY: CHANGE ID: {change_id}")
    with conn_info.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT status
            FROM notify
            WHERE change_id = %s AND username = %s
            FOR UPDATE
            """,
            (change_id, username),
        )
        recipient = cursor.fetchone()

        if recipient is None:
            return "missing_recipient"
        if recipient["status"] == "delivered":
            return "already_delivered"
        if recipient["status"] != "pending":
            return recipient["status"]

        cursor.execute("""
            CALL save_notification(%s, %s, %s, %s, %s, %s)
        """, (change_id, username, None, "delivered", message_id, None))
    commitQueries()
    return {"Message ID": change_id, "Status": "delivered"}

def getPendingNotifs():
    with conn_info.transaction(), conn_info.cursor() as cursor:
        cursor.execute(
        """
            SELECT change_id, username 
            FROM notify
            WHERE status != 'delivered'
            order by change_id
            """
        )
        return cursor.fetchall()
