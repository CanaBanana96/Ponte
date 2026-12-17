SELECT
    channel,
    complaint_category,
    COUNT(*) AS tickets,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY channel), 1) AS share_of_channel_pct
FROM analytics.v_ticket_service
GROUP BY channel, complaint_category
ORDER BY channel, tickets DESC;
