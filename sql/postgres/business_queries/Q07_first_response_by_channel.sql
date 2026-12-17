SELECT
    channel,
    COUNT(*) AS tickets,
    COUNT(first_response_hours) AS responded_tickets,
    COUNT(*) - COUNT(first_response_hours) AS unanswered_tickets,
    ROUND(AVG(first_response_hours), 2) AS avg_first_response_hours
FROM analytics.v_ticket_service
GROUP BY channel
ORDER BY avg_first_response_hours DESC;
