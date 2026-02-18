# Release Checklist (GitHub)

1. Push branch and open PR.
2. Confirm `CI` workflow is green.
3. Optionally run `Stack Smoke` workflow (manual) to validate Neo4j/Kafka reachability.
4. Update `.env.example` if any runtime variable changed.
5. Verify README commands still match CLI options.
6. Tag release:
   - `git tag v1.0.0`
   - `git push origin v1.0.0`
7. Publish GitHub Release notes with:
   - architecture summary
   - KPI statement and dataset size used
   - known limits and hardware expectations
8. Add screenshots:
   - Neo4j graph sample
   - alerts in Telegram/Slack
   - CI green checks
