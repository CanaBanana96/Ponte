SELECT
    priority,
    COUNT(*) AS tickets,
    ROUND(100.0 * COUNT(*) FILTER (WHERE response_breached) / NULLIF(COUNT(response_breached), 0), 1) AS response_breach_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE resolution_breached) / NULLIF(COUNT(resolution_breached), 0), 1) AS resolution_breach_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE response_breached OR resolution_breached)
          / NULLIF(COUNT(*) FILTER (WHERE response_breached IS NOT NULL OR resolution_breached IS NOT NULL), 0), 1) AS any_breach_pct
FROM analytics.v_ticket_service
GROUP BY priority
ORDER BY any_breach_pct DESC;
