import unittest
import pytest
from psycopg import errors
from unittest.mock import patch
from hypothesis import given, settings, Verbosity, example
import hypothesis.strategies as st
from proj_library import collector_lib
import time
from concurrent.futures import ThreadPoolExecutor
from proj_library import db_lib

def test_get_events():
    expected = [
        {
            "event_id": 1,
            "event_name": "San Francisco 49ers Fan Watch Party",
            "capacity": 49,
            "registered_count": 0
        },
        {
            "event_id": 2,
            "event_name": "Miami Heat Fan Watch Party",
            "capacity": 30,
            "registered_count": 0
        },
        {
            "event_id": 3,
            "event_name": "WWE History Night: Ric Flair Career Discussion",
            "capacity": 16,
            "registered_count": 0
        }
    ]

    with patch(
        "proj_library.collector_lib.lib.getEvents",
        return_value=expected
    ):
        result = collector_lib.getEvents()

    assert result == expected


def test_get_single_event():
    expected = [
        {
            "event_name": "Miami Heat Fan Watch Party",
            "capacity": 30,
            "registered_count": 0
        }
    ]

    with patch(
        "proj_library.collector_lib.lib.getSingleEvent",
        return_value=expected
    ):
        result = collector_lib.getSingleEvent(2)

    assert result == expected

def test_users_register():
    before = collector_lib.getSingleEvent(1)
    initial_count = before["registered_count"]

    message_id = collector_lib.handleRequests({
        "username": "Avery Brooks",
        "event": 1
    })

    assert message_id is not None

    deadline = time.monotonic() + 10

    while time.monotonic() < deadline:
        after = collector_lib.getSingleEvent(1)

        if after["registered_count"] == initial_count + 1:
            break

        time.sleep(0.25)
    else:
        pytest.fail(f"Registration was not processed within 10 seconds. Initial Count: {initial_count}, After: {after["registered_count"]}")

    assert after["registered_count"] == initial_count + 1


def test_users_2nd_attempt():
    message_id = collector_lib.handleRequests({
        "username": "Jordan Lee",
        "event": 1
    })

    assert message_id != "Duplicate"


    second_message = collector_lib.handleRequests({
        "username": "Jordan Lee",
        "event": 1
    })

    assert second_message == "Duplicate"

# RUN A TEST TO CHECK MORE THAN CAPACITY REQUESTS RUNNING AT ONCE
def test_mass_register():
    event_id = 3
    capacity = 16
    users = [
        "Avery Brooks",
        "Jordan Lee",
        "Morgan Patel",
        "Taylor Nguyen",
        "Riley Johnson",
        "Cameron Rivera",
        "Casey Kim",
        "Jamie Thompson",
        "Alex Martinez",
        "Quinn Davis",
        "Sam Wilson",
        "Reese Brown",
        "Skyler Ahmed",
        "Parker Garcia",
        "Drew Robinson",
        "Jesse Clark",
        "Emerson Lewis",
        "Sage Walker",
        "Blair Chen",
        "Rowan Mitchell"
    ]

    before = collector_lib.getSingleEvent(event_id)

    assert before["registered_count"] == 0, (
        "Event must be empty before testing"
    )

    def register_user(username):
        return collector_lib.handleRequests({
            "username": username,
            "event": event_id
        })

    with ThreadPoolExecutor(max_workers=20) as executor:
        results = list(executor.map(register_user, users))

    deadline = time.monotonic() + 10

    while time.monotonic() < deadline:
        after = collector_lib.getSingleEvent(event_id)

        if after["registered_count"] == capacity:
            break

    else:
        pytest.fail(f"Expected {capacity} registration, found {after['registered_count']}")

    assert after["registered_count"] == 16

# TEST AN INVALID INPUT (USERNAME AND EVENT)
def test_false_event():
    event_id = 8

    try:
        with pytest.raises(
            errors.RaiseException,
            match=rf"^Event ID {event_id} does not exist.*"
        ):
            collector_lib.getSingleEvent(event_id)
    finally:
        db_lib.conn_info.rollback()


def test_false_user():
    username = "Tucker Kerr"
    event_id = 1
    
    response = collector_lib.handleRequests({
        "username": username,
        "event": event_id
    })

    assert response == "No User Exists"

# TEST THE REDIS BEING DOWN
def test_redis_down():
    message_id = collector_lib.handleRequests({
        "username": "Avery Brooks",
        "event": 2
    })

    assert message_id == "Redis Unavailable"

# TEST AN INVALID TRANSACTION
def test_transaction_failure():
    username = "Morgan Patel"
    message_id = "9999999999999-0"
    event_id = 1
    
    def saved_outcome():
        with db_lib.conn_info.transaction():
            return db_lib.getReservationOutcome(message_id)

    assert saved_outcome() is None, "Test ID already exists"

    with pytest.raises(RuntimeError, match="Milestone 2: Failure after insert"):
        db_lib.reserveEvent(username, event_id, message_id=message_id)

    assert saved_outcome() is None, "The reservation was not rolled back"

@pytest.mark.order(after="test_users_register")
def test_deleting_registration():
    response = collector_lib.removeRegistration({
        "username": "Avery Brooks",
        "event": 1
    })
    assert response == {"event_id": 1, "status": "cancelled"}

def test_changing_room():
    db = db_lib.conn_info
    with db.transaction():
        expected_users = db.execute(
            """
            SELECT COUNT(DISTINCT username)
            FROM registration
            WHERE event_id = %s AND status = 'confirmed'
            """,
            (1,),
        ).fetchone()

    result = collector_lib.changeRoom({
        "event_id": 1,
        "room": 1,
    })

    print(f"RESULT: {result}")

    deadline = time.monotonic() + 10 

    while time.monotonic() < deadline:
       with db.transaction():
        pending_users = db.execute(
            """
            SELECT COUNT(username)
            FROM notify
            WHERE change_id = %s AND status = 'delivered'
            """,
            (result,),
        ).fetchone()

        if pending_users == expected_users:
            break

        time.sleep(0.25)
    else:
        pytest.fail(f"Registration was not processed within 10 seconds. PENDING: {pending_users}, EXPECTED: {expected_users}")

    assert pending_users == expected_users

def test_room_failure():
    event_id = 1
    db = db_lib.conn_info
    
    def saved_outcome():
        with db.transaction():
            return db.execute(
                """
                SELECT e.room, e.capacity,
                    (SELECT COUNT(*) FROM venue_changes c
                    WHERE c.event_id = e.event_id),
                    (SELECT COUNT(*) FROM notify n
                    WHERE n.event_id = e.event_id)
                FROM events e
                WHERE e.event_id = %s
                """,
                (event_id,),
            ).fetchone()

    before = saved_outcome()
    assert before is not None, "Test ID already exists"

    with pytest.raises(RuntimeError, match="Milestone 3: Failure after insert"):
        db_lib.changeRoom(event_id, 10)

    after = saved_outcome()
    print(f"Before: {before}\nAfter: {after}")
    assert after == before, "Room, capacity, or notification records changed"