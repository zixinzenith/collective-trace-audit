-- Recover the rank-1 event pair: a record and a wait that share
-- (global_pid, context_id, event_id, event_sync_id) but sit on different
-- streams.  The paper reports streams 16 (record) and 17 (wait).
SELECT
    r.rank,
    r.global_pid,
    r.context_id,
    r.event_id,
    r.event_sync_id,
    r.stream_id AS record_stream,
    w.stream_id AS wait_stream,
    r.end       AS record_end,
    w.start     AS wait_start
FROM events AS r
JOIN events AS w
  ON  r.global_pid    = w.global_pid
  AND r.context_id    = w.context_id
  AND r.event_id      = w.event_id
  AND r.event_sync_id = w.event_sync_id
WHERE r.kind = 'record'
  AND w.kind = 'wait'
ORDER BY r.rank, r.event_id;
