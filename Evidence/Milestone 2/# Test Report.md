# Test Report

## Concurrency Control

### Beginning

When beginning this test, I decided to run it on event 3 as it already has a max of 16 spots and with 20 fictional users, it made the most sense.

I ran a script where 20 threads would insert a request each into the stream to take a spot. 

### Procedure

```bash
py -3.13 -m pytest test/test_suite.py -k test_mass_register -vv
```

### Result

This test resulted in event 3 having a full attendance at exactly 16 people with 4 users rejected from the event

### Evidence

```bash
50174	3	"Casey Kim"	"2026-12-01 12:30:24.491287-05"	"confirmed"		"1796146224493-1"
50175	3	"Rowan Mitchell"	"2026-12-01 12:30:24.492009-05"	"confirmed"		"1796146224495-0"
50176	3	"Jordan Lee"	"2026-12-01 12:30:24.492236-05"	"confirmed"		"1796146224495-1"
50177	3	"Sage Walker"	"2026-12-01 12:30:24.492152-05"	"confirmed"		"1796146224495-2"
50178	3	"Parker Garcia"	"2026-12-01 12:30:24.49239-05"	"confirmed"		"1796146224496-0"
50179	3	"Avery Brooks"	"2026-12-01 12:30:24.492467-05"	"confirmed"		"1796146224496-1"
50180	3	"Skyler Ahmed"	"2026-12-01 12:30:24.492931-05"	"confirmed"		"1796146224496-2"
50181	3	"Riley Johnson"	"2026-12-01 12:30:24.492712-05"	"confirmed"		"1796146224496-3"
50182	3	"Jamie Thompson"	"2026-12-01 12:30:24.493037-05"	"confirmed"		"1796146224497-0"
50183	3	"Jesse Clark"	"2026-12-01 12:30:24.493341-05"	"confirmed"		"1796146224497-1"
50184	3	"Drew Robinson"	"2026-12-01 12:30:24.493474-05"	"confirmed"		"1796146224497-2"
50185	3	"Sam Wilson"	"2026-12-01 12:30:24.493577-05"	"confirmed"		"1796146224498-0"
50186	3	"Quinn Davis"	"2026-12-01 12:30:24.493656-05"	"confirmed"		"1796146224498-1"
50187	3	"Emerson Lewis"	"2026-12-01 12:30:24.493708-05"	"confirmed"		"1796146224499-0"
50188	3	"Cameron Rivera"	"2026-12-01 12:30:24.494008-05"	"confirmed"		"1796146224499-1"
50189	3	"Reese Brown"	"2026-12-01 12:30:24.494086-05"	"rejected"	"event_full"	"1796146224499-2"
50190	3	"Blair Chen"	"2026-12-01 12:30:24.494169-05"	"rejected"	"event_full"	"1796146224499-3"
50191	3	"Alex Martinez"	"2026-12-01 12:30:24.494433-05"	"rejected"	"event_full"	"1796146224499-4"
50192	3	"Morgan Patel"	"2026-12-01 12:30:24.494289-05"	"rejected"	"event_full"	"1796146224500-0"
```

## Duplication Handling

### Beginning

When starting this test, I first ran a valid registration of an event, then proceeded to run another registration to make sure that the user could not take up two seats

### Procedure

```bash
py -3.13 -m pytest test/test_suite.py -k test_users_2nd_attempt -vv
```

### Result

This test resulted in the user Avery Brooks to have a confirmed reservation and a rejected one with a reasoning of her already having a registry on the event

### Evidence

```bash
50194	1	"Avery Brooks"	"2026-12-01 13:11:49.382186-05"	"confirmed"		"1796148709401-0"
50197	1	"Avery Brooks"	"2026-12-01 13:15:02.101129-05"	"rejected"	"already_reserved"	"1796148902107-0"
```

## Transaction Failure

### Beginning

When starting this test, I wanted to first have a subject who I can follow along through the database and throughout the path. Once I chose my subject, I gave him a specific message_id. I then ran the process.

### Procedure

```bash
py -3.13 -m pytest test/test_suite.py -k test_transaction_failure -vv
```

### Result

The test returned correctly with the transaction failing and not ending up in the database due to the rollback and error as shown with no reservation with an id of 9999999999999-0

### Evidence

```bash
"WWE History Night: Ric Flair Career Discussion"	"1796146224500-0"	false
```

## Invalid Input

### Beginning

To protect the system from malicious input, or in this case, invalid input, I built safe guards. There are two ways the input could be invalid with either a username or an event. 

### Procedure

```bash
py -3.13 -m pytest test/test_suite.py -k test_false_event -vv
```

```bash
py -3.13 -m pytest test/test_suite.py -k test_false_user -vv
```

### Result

If the event is not a real event, the database returns an error stating that the event does not exist. 

If the user is not real, the code will handle that with the use of the database through checking and making sure they are present in the database.

These were returned in both cases, meaning the code worked properly

### Evidence

Evidence is that the test suite code ran properly with the tests

## Query Processing

Please Refer to the Query Processing Document

## Index Evaluation

### Beginning


I began testing through creating over 50,000 fake registration events. Before adding an index, I ran a query to check the rejections for event 3. Then created an index for it all and reran the query

### Procedure

```bash
EXPLAIN (ANALYZE, BUFFERS)
SELECT username, requested_at, rejection_reason
FROM registration
WHERE event_id = 3 AND status = 'rejected';
```

```bash
CREATE INDEX registration_rejection
    ON registration (event_id)
    WHERE status = 'rejected';

EXPLAIN (ANALYZE, BUFFERS)
SELECT username, requested_at, rejection_reason
FROM registration
WHERE event_id = 3 AND status = 'rejected';
```

### Result

Before the index, PostgreSQL used a sequential scan to which after the index, it used a local index to locate the registration. It ran this significantly faster

### Evidence

Before the index

```bash
"Seq Scan on registration  (cost=0.00..1369.69 rows=43 width=36) (actual time=0.026..2.911 rows=24.00 loops=1)"
"  Filter: ((event_id = 3) AND (status = 'rejected'::text))"
"  Rows Removed by Filter: 50022"
"  Buffers: shared hit=619"
"Planning Time: 0.097 ms"
"Execution Time: 2.928 ms"
```

After the Index

```bash
"Index Scan using registration_rejected_event_idx on registration  (cost=0.29..9.04 rows=43 width=36) (actual time=0.023..0.025 rows=24.00 loops=1)"
"  Index Cond: (event_id = 3)"
"  Index Searches: 1"
"  Buffers: shared hit=1 read=2"
"Planning:"
"  Buffers: shared hit=4 read=1"
"Planning Time: 1.269 ms"
"Execution Time: 0.037 ms"
```

## Horizontal Fragmentation

### Beginning

My events table currently stores a campus for each event. With how the data only uses two campuses, I divided that into fragments on that column.

### Procedure

```bash
CREATE VIEW events_north AS
SELECT * FROM events WHERE campus = 'North Campus';

CREATE VIEW events_south AS
SELECT * FROM events WHERE campus = 'South Campus';

CREATE VIEW events_reconstructed AS
SELECT * FROM events_north
UNION ALL
SELECT * FROM events_south;
```

### Result

After running a select on all of the views, I was able to see each campuses respective events while the reconstructed shows all three events. 

### Evidence

```bash
SELECT * FROM events_north

1	"San Francisco 49ers Fan Watch Party"	"North Campus"	49	"2026-12-06 16:25:00-05"
3	"WWE History Night: Ric Flair Career Discussion"	"North Campus"	16	"2026-12-11 18:00:00-05"

SELECT * FROM events_south

2	"Miami Heat Fan Watch Party"	"South Campus"	30	"2026-12-09 19:30:00-05"

SELECT * FROM events_reconstructed

1	"San Francisco 49ers Fan Watch Party"	"North Campus"	49	"2026-12-06 16:25:00-05"
3	"WWE History Night: Ric Flair Career Discussion"	"North Campus"	16	"2026-12-11 18:00:00-05"
2	"Miami Heat Fan Watch Party"	"South Campus"	30	"2026-12-09 19:30:00-05"
```

## Allocation and Localization

### Beginning

Both the North and South campus views and events table live on the same database instance. This is known as local logical fragmentation. Allocation describes where the fragment lives while localization describes how a query identifies the fragment.

### Procedure/Results

Requests that include the campus can query the corresponding view but if the only item known is the id, they could look up the event campus

### Evidence

```bash
SELECT event_id, event_name, campus
FROM events_north
ORDER BY event_id;

1	"San Francisco 49ers Fan Watch Party"	"North Campus"
3	"WWE History Night: Ric Flair Career Discussion"	"North Campus"

SELECT event_id, event_name, campus
FROM events
WHERE event_id = 1;

1	"San Francisco 49ers Fan Watch Party"	"North Campus"
```

## Recovery and Redelivery

### Beginning

When the processor goes down, this will stop the stream from depositing the information and it going into the database. I ran my Flash, Redis, and PostgreSQL while turning off my processor. I then ran my command and after letting it sit, I turned on my processor again.

### Procedure

```bash
py -3.13 -m pytest test/test_suite.py -k test_transaction_failure -vv
```

### Result

The result was that my registration went through and the user was able to reserve a seat for themselves. Even after they attempted to do it again, only the first registration went through while the other got snagged as a duplicate.

### Evidence

```bash
SELECT event_id, username, status, redis_message_id
FROM registration
WHERE username = 'Avery Brooks'
AND event_id = 1;

1	"Avery Brooks"	"confirmed"	"1796148709401-0"
1	"Avery Brooks"	"rejected"	"1796148902107-0"
```