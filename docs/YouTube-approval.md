# Pulse Social: YouTube API approval draft

**For owner review. Not submitted.** This is distinct from enabling the YouTube APIs or creating an OAuth client.

## Where to submit

Use [Google's YouTube API Audit and Quota Extension Form](https://support.google.com/youtube/contact/yt_api_form?hl=en-GB), Section 5: **Use Cases, API Integration, and Feature Implementation** → **Analytics & Reporting**, per the [derived-metrics and storage amendment](https://developers.google.com/youtube/terms/derived-metrics-policy). Do not request a quota increase unless measured project usage calls for one.

## Proposed application wording

Pulse Social is a Windows creator-research tool. Public monitoring uses the official YouTube Data API. Private channel reports are requested only for the consenting channel owner, with read-only authorization. No comments, likes, uploads, edits, or other write actions are performed.

We request approval to compare upload-time and content-format groups across equivalent observation windows and to retain the minimum statistical history needed to test whether results repeat across seasons. The proposed retention is up to 12 months for approved statistical fields only, with automatic expiry and deletion on disconnection or request. Video titles and other metadata remain governed by the ordinary refresh/deletion requirements. The proposed comparisons would be explicitly labelled Pulse Social analysis, not Google metrics or proof of causation. UK-targeted public search is not used to infer audience geography. We are not requesting additional quota.

API-derived custom metrics and extended statistical storage will remain off pending approval. Independently recorded upload experiments remain separate.

## Evidence to prepare before submitting

- Exact project ID and actual quota screenshots from Google Cloud, with secrets excluded.
- A short walkthrough of public monitoring, watchlist controls, opt-in OAuth, actual report labels, and disconnect/deletion.
- Product terms, app privacy notice, and a concrete retention policy for the requested use case.
- Actual API endpoint list and usage estimates; note whether this will remain private or be distributed.
- For external users, check [OAuth verification requirements](https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification) separately. Do not send credentials in the application.

## Operational distinctions

- [YouTube Data API quota](https://developers.google.com/youtube/data/determine_quota_cost): documented defaults are 100 search calls/day and 10,000 units/day combined for most other operations. Uploads have a separate allowance; Pulse Social does not use it. The service day resets at midnight Pacific. Local counters are estimates, not this project's quota dashboard.
- [Reports: query](https://developers.google.com/youtube/analytics/reference/reports/query): own-channel reports use `channel==MINE` and request `yt-analytics.readonly` plus `youtube.readonly`. No publishing or monetary scopes.
- [Channel reports](https://developers.google.com/youtube/analytics/channel_reports) support specific geography, video-performance and retention combinations. Geography is subject to privacy suppression. The Studio viewer-activity heatmap is not a documented API report.

