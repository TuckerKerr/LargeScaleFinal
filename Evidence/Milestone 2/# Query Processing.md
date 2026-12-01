# Query Processing

## Filter & Join

```bash
SELECT e.event_name, r.username, r.requested_at
FROM events AS e
JOIN registration AS r
    ON e.event_id = r.event_id
WHERE e.event_id = 3
  AND r.status = 'confirmed'
ORDER BY r.username;
```

```bash
π e.event_name, r.username, r.requested_at (
    σ e.event_id = 3 AND r.status = 'confirmed' (
        events AS e ⋈ e.event_id = r.event_id registration AS r
    )
)
```

Join each matching registration to its event using their id, keep only the rows for the third event where the registration is confirmed, and then return the event name, username of users, and when they requested the registration

## Aggregate Report

```bash
SELECT
    event_id,
    event_name,
    campus,
    capacity,
    registered_count AS confirmed_seats,
    capacity - registered_count AS remaining_seats
FROM check_attendance()
ORDER BY event_id;
```

This groups the events and returns one row per event. The left join keeps the events with no requests in the report.

## Combine Campus Fragments

```bash
CREATE VIEW events_reconstructed AS
    SELECT * FROM events_north
    UNION ALL
    SELECT * FROM events_south
```

This combines the North and South campus views into a single event view using a Union All. This preserves all rows from both fragments. 