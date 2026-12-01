# Query Plan

## Query - Before Index
```bash
EXPLAIN (ANALYZE, BUFFERS)
SELECT username, requested_at, rejection_reason
FROM registration
WHERE event_id = 3 AND status = 'rejected';
```

### Query Plan
```bash
"Seq Scan on registration  (cost=0.00..1369.69 rows=43 width=36) (actual time=0.026..2.911 rows=24.00 loops=1)"
"  Filter: ((event_id = 3) AND (status = 'rejected'::text))"
"  Rows Removed by Filter: 50022"
"  Buffers: shared hit=619"
"Planning Time: 0.097 ms"
"Execution Time: 2.928 ms"
```

## Query - After Index
```bash
CREATE INDEX registration_rejected_event_idx
    ON registration (event_id)
    WHERE status = 'rejected';

EXPLAIN (ANALYZE, BUFFERS)
SELECT username, requested_at, rejection_reason
FROM registration
WHERE event_id = 3 AND status = 'rejected';
```

### Query Plan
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

## Explanation

If we look at what happened before the index we can see that the query ran through the entire database table. All 50K rows. This takes up time and memory when it could allocated to another process. Indexing helps here with taking all of that data, saying 'I want to only look at the rejected reservations' and sorts them by their event. When we look at it, the explain shows us that this ran faster as it went to the index as it would be faster than just running through the entire table.