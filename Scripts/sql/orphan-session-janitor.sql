-- orphan-session-janitor.sql
-- Kills orphaned sessions: user sessions that are SLEEPING with an OPEN
-- TRANSACTION and have been idle longer than the threshold. These are
-- abandoned client transactions (zombie sockets, crashed consumer threads,
-- exception paths that neither committed nor rolled back); they hold locks
-- indefinitely and seed the blocking convoys seen on KoreNetProd.
--
-- Requires: ALTER ANY CONNECTION + VIEW DATABASE PERFORMANCE STATE
--           (see orphan-session-janitor-grants.sql).
-- Safe to run repeatedly. Never kills itself, system sessions, or sessions
-- that are actively running a request — only sleeping+idle ones.
--
-- Threshold: 10 idle minutes (parameter @idle_minutes).

DECLARE @idle_minutes int = 10;
DECLARE @sid smallint;
DECLARE @killed int = 0;

DECLARE orphan_cur CURSOR LOCAL FAST_FORWARD FOR
SELECT s.session_id
FROM sys.dm_exec_sessions s
WHERE s.is_user_process = 1
  AND s.session_id <> @@SPID
  AND s.status = N'sleeping'
  AND s.open_transaction_count > 0
  AND DATEDIFF(minute, s.last_request_end_time, sysutcdatetime()) >= @idle_minutes;

OPEN orphan_cur;
FETCH NEXT FROM orphan_cur INTO @sid;
WHILE @@FETCH_STATUS = 0
BEGIN
    BEGIN TRY
        EXEC ('KILL ' + @sid);
        SET @killed += 1;
        PRINT CONCAT('KILLED orphan session ', @sid,
                     ' (sleeping + open tx, idle >= ', @idle_minutes, ' min)');
    END TRY
    BEGIN CATCH
        PRINT CONCAT('KILL failed for session ', @sid, ': ', ERROR_MESSAGE());
    END CATCH
    FETCH NEXT FROM orphan_cur INTO @sid;
END
CLOSE orphan_cur;
DEALLOCATE orphan_cur;

PRINT CONCAT('Janitor complete: ', @killed, ' orphan session(s) killed.');
GO
