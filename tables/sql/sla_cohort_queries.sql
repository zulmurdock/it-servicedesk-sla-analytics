USE itsm_sla_dw;

-- 1. Reassignment Impact on SLA Compliance & MTTR (Process Friction Proof)
SELECT 
    CASE 
        WHEN reassignment_count = 0 THEN '0 Reassignments (Direct)'
        WHEN reassignment_count = 1 THEN '1 Reassignment'
        WHEN reassignment_count BETWEEN 2 AND 3 THEN '2–3 Reassignments'
        ELSE '4+ Reassignments (Ping-Pong)'
    END AS triage_path,
    COUNT(*) AS total_incidents,
    ROUND(AVG(made_sla) * 100, 2) AS sla_compliance_pct,
    ROUND(AVG(mttr_hrs), 2) AS avg_mttr_hrs,
    ROUND(AVG(is_reopened) * 100, 2) AS reopen_rate_pct
FROM Fact_Incidents
GROUP BY triage_path
ORDER BY total_incidents DESC;

-- 2. Process Mining with LEAD(): Time Spent in Each Incident State (Bottleneck Detection)
WITH state_durations AS (
    SELECT 
        incident_id,
        incident_state,
        sys_updated_at AS state_start,
        LEAD(sys_updated_at) OVER (PARTITION BY incident_id ORDER BY sys_mod_count) AS state_end,
        TIMESTAMPDIFF(MINUTE, sys_updated_at, LEAD(sys_updated_at) OVER (PARTITION BY incident_id ORDER BY sys_mod_count)) / 60.0 AS hrs_in_state
    FROM Fact_IncidentEvents
    WHERE sys_updated_at IS NOT NULL
)
SELECT 
    incident_state,
    COUNT(*) AS state_occurrences,
    ROUND(AVG(hrs_in_state), 2) AS avg_dwell_hrs,
    ROUND(SUM(hrs_in_state), 0) AS total_hours_consumed
FROM state_durations
WHERE hrs_in_state IS NOT NULL AND hrs_in_state >= 0 AND incident_state NOT IN ('Closed')
GROUP BY incident_state
ORDER BY total_hours_consumed DESC;

-- 3. Top Bottleneck Assignment Groups Ranked by SLA Breach Volume (PERCENT_RANK)
SELECT 
    g.assignment_group,
    COUNT(*) AS total_tickets,
    SUM(CASE WHEN f.made_sla = 0 THEN 1 ELSE 0 END) AS sla_breaches,
    ROUND(AVG(f.made_sla) * 100, 2) AS sla_compliance_pct,
    ROUND(AVG(f.reassignment_count), 2) AS avg_reassignments,
    ROUND(PERCENT_RANK() OVER (ORDER BY SUM(CASE WHEN f.made_sla = 0 THEN 1 ELSE 0 END)) * 100, 1) AS breach_volume_percentile
FROM Fact_Incidents f
JOIN Dim_SupportGroup g ON f.group_id = g.group_id
GROUP BY g.assignment_group
HAVING total_tickets >= 100
ORDER BY sla_breaches DESC
LIMIT 15;