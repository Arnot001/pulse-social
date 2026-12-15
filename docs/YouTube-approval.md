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


## Submission text for owner review

Pulse Social is a local Windows creator-research application. We request permission to compare upload-time cohorts at equivalent observation ages, and to retain only the approved statistical inputs and clearly labelled independently calculated cohort summaries needed to assess seasonal effects, for at most 12 months. Ordinary metadata is not covered by that request and stays under the standard refresh/deletion requirements. API-derived metrics and extended statistical retention remain disabled pending written approval. We do not request a quota increase.

Public monitoring uses official Data API list methods only. In a real watchlist with 15 available channels and one unavailable handle, the first sweep made 37 requests: 16 handle resolutions, 15 uploads-playlist reads, and six video batches of up to 50 IDs. An automatic repeat made 22 requests, including one recheck of the unavailable handle. These counts are observed client requests, not the project's configured quota. Private analytics are limited to a consenting channel owner and requested through read-only OAuth. There is no publishing, artificial engagement, individual profiling or third-party audience inference.

**Owner-only details still needed before filing:** actual Cloud project ID/numbers and quota view, audience/distribution intent, privacy and deletion policy / terms and homepage links, evidence of consent and revocation, and a short native app walkthrough (test/demo access if requested). Never attach a key, token, secret JSON file or raw channel report. The draft has not been submitted.

## Goggle-toks read-only preflight

1. In the relevant Google Cloud project enable the YouTube Analytics API alongside Data API v3. Configure Google Auth Platform and, if using External testing, add only the intended channel-owning test account. Create a **Desktop OAuth client** and keep its JSON local.
2. In Pulse Social use **Audience Analytics → Open Audience Analytics → Connect Google**. Choose the downloaded client file and authorise Goggle-toks in the system browser. Retain only `youtube.readonly` and `yt-analytics.readonly`, no monetary or write access. Before accepting any reports as Goggle-toks, verify the active channel ID against its known ID (official `channels.list(mine=true)` or the authenticated account's channel identity). The app currently queries `channel==MINE`; that means the account which actually granted consent, not a verified hardcoded Goggle-toks identity.
3. Compare a completed date interval with Studio, allowing for Pacific report dates, reporting delays, and privacy-suppressed geography. Try supported Performance, Geography, Videos and per-video Retention queries separately. The Studio audience activity heatmap is not a documented API report. Verify local Disconnect clears the session, and test Google revocation separately from killing the local token.

[Desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app) · [YouTube Analytics reports](https://developers.google.com/youtube/analytics/reference/reports/query) · [Channel report compatibility](https://developers.google.com/youtube/analytics/channel_reports)

## Automatic channel discovery proposal (not enabled)

Pilot five to eight rotating keyword queries per day, one page each, using official `search.list`: `type=video`, `regionCode=GB`, `relevanceLanguage=en`, and a recent cutoff (for example, 14 days). Example queries: British humour, UK sketch comedy, and UK gaming memes. Collect result channel IDs, deduplicate, then propose a shortlist for manual review before using uploads playlists. Keep search metering separate from playlist polling, and stop at quota exhaustion. This only identifies GB-viewable, English-relevant search hits. It does not establish British creators or UK viewers. Do not auto-add channels, invent trend scores or persist extended API histories.

[Official search parameters](https://developers.google.com/youtube/data/reference/rest/v3/search/list) · [Quota rules](https://developers.google.com/youtube/data/determine_quota_cost)

