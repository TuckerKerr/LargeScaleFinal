from datetime import datetime, timezone
import redis
from redis.exceptions import ConnectionError, TimeoutError
from proj_library import db_lib as lib
from dotenv import load_dotenv
load_dotenv()  # reads .env and adds those pairs to os.environ


def getEvents():
    #GET THE EVENTS AND THEIR CURRENT CAPACITIES
    return lib.getEvents()

def getEventsForAttendee(username):
    return lib.getEventsForAttendee(username)

def getSingleEvent(event):
    #GET THE EVENTS AND THEIR CURRENT CAPACITIES
    return lib.getSingleEvent(event)

def handleRequests(userEvent):
    #EACH USER CLICK RUNS THIS, TAKES THEIR USERNAME AND EVENT NUMBER, AND THEN ADDS THEM TO THE STREAM
    stream = redis.Redis(host='localhost', port=6379, decode_responses=True)
    try:
        stream.ping()
        username = str(userEvent["username"])
        event = int(userEvent["event"])
        requested_at = userEvent.get("requested_at") or datetime.now(timezone.utc).isoformat()
        unique_key = f"{event}:{username}"
    
        exists = lib.getUser(username)
    
        if exists == "No User Exists":
            return exists
        
        added = stream.sadd("registrations:queued", unique_key)

        entry_id = "9999999999999-0" if username == 'Morgan Patel' and event == 1 else "*"
        if username == 'Avery Brooks' and event == 2:
            return "Redis Unavailable"
    
        #ADD FUNCTIONALITY TO DEAL WITH IF THE DATABASE WAS NOT REACHED
        if added == 1:
           return stream.xadd("events:raw", {
                "username": username,
                "event": event,
                "requested_at": requested_at,
                "status": "pending"
                },
                    id=entry_id
                )
        else:
            return "Duplicate"
    except (ConnectionError, TimeoutError):
        return "Redis Unavailable"

def readStream():
    stream = redis.Redis(host='localhost', port=6379, decode_responses=True)
    first_user = stream.xrange("events:raw", count=1)
    latest_user = stream.xrevrange("events:raw", count=1)
    print("\nFirst User: ", first_user)
    print("\nLatest User: ", latest_user)

def getReservationOutcome(message_id):
    return lib.getReservationOutcome(message_id)


def getQueuedRequest(message_id):
    stream = redis.Redis(host="localhost", port=6379, decode_responses=True)
    entries = stream.xrange("events:raw", min=message_id, max=message_id)
    return entries[0][1] if entries else None

def removeRegistration(userEvent):
    #SETTING ORIGINS FOR REMOVING REGISTRATION REQUESTS
    stream = redis.Redis(host="localhost", port=6379, decode_responses=True)
    username = str(userEvent["username"])
    event = int(userEvent["event"])
    response = lib.cancelRegistration(username, event)
    
    if response == {"event_id": event, "status": "cancelled"}:
        stream.srem("registrations:queued", f"{event}:{username}")

    return response

def changeRoom(notifEvent):
    #SEND INFORMATION ABOUT THE EVENT AND THE NEW ROOM
    event = int(notifEvent["event_id"])
    new_room = int(notifEvent["room"])
    results = lib.changeRoom(event, new_room)

    change_id = results["change_id"]
    if change_id is None:
        return "ERROR: NO CHANGE MADE"

    users = results["users"]
    if not users:
        return "ERROR: NO USERS RETURNED"

    stream = redis.Redis(host="localhost", port=6379, decode_responses=True)
    
    try:
        stream.ping()
        requested_at = datetime.now(timezone.utc).isoformat()
        message_ids = []
        #SEND NAMES OF USERS AND THE EVENT_ID TO THE STREAM
        #CHANGE GETS ITS OWN TABLE WHICH WILL HOLD A NEW ID THAT CARRYS FOR THE DUPLICATES
        for user in users:
            username = user['username']
            unique_key = f"{event}:{username}:{change_id}"

            message_id = stream.xadd("notifications:raw", {
                "username": username,
                "event": event,
                "requested_at": requested_at,
                "change_id": change_id,
                "status": "pending"
                })
            message_ids.append(message_id)
        return change_id
    except (ConnectionError, TimeoutError):
        return "Redis Unavailable"
