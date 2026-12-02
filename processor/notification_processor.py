import redis
from proj_library import db_lib as lib
from dotenv import load_dotenv
load_dotenv()  # reads .env and adds those pairs to os.environ

r = redis.Redis(host='localhost', port=6379, decode_responses=True)

def recoverPendingNotifs():
    for row in lib.getPendingNotifs():
        message_id = r.xadd("notifications:raw", {
            "change_id": str(row["change_id"]),
            "username": row["username"],
        })
        print(
            f"Republished change_id={row['change_id']} message_id={message_id}"
        )

def insertData():
    last_id = "0-0"
    while True:
        results = r.xread(streams={"notifications:raw": last_id}, count=10, block=10000,)

        for stream_name, events in results:
            for message_id, user in events:
                username = user["username"]
                change_id = user["change_id"]

                try:
                    outcome = lib.notifyUser(username, message_id, change_id)
                    status = outcome["Status"]
                    if status != "delivered":
                        recoverPendingNotifs()
                    # IF SOMETHING WRONG HAPPENED, NOTIFY
                    
                    print(
                        f"request_id={message_id} status={status}"
                    )
                    last_id = message_id
                except Exception as error:
                    print(
                        f"Error processing {message_id}: {error} status=unavailable"
                    )
                    raise
    return last_id, True

if __name__ == "__main__":
    recoverPendingNotifs()
    insertData()