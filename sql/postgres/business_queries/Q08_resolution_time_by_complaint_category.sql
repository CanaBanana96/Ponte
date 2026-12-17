SELECT
    complaint_category,
    COUNT(*) AS tickets,
    COUNT(resolution_hours) AS resolved_tickets,
    COUNT(*) - COUNT(resolution_hours) AS unresolved_tickets,
    ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours
FROM analytics.v_ticket_service
GROUP BY complaint_category
ORDER BY avg_resolution_hours DESC;
