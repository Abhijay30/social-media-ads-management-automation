# Ads, comments and learning setup

TwoByte Ads can promote approved posts as paid ads, answer comments, and learn from what performs best. This page covers the credentials those features need. Restart the app and its workers after changing `.env`.

Run the growth worker alongside the others: `python -m backend.workers growth`. It reads comments, collects metrics, launches approved ads, tracks spend and runs the weekly learning.

## Sandbox (no accounts needed)

Set `SANDBOX_MODE=true` to try everything without real accounts:

- **Ads → Sandbox Meta Ads / Sandbox Google Ads** connects a simulated ad account. Campaigns run through the same approval, caps and pausing, and spend accrues at about 92% of the daily budget. No money is spent and nothing is sent to Meta or Google.
- **Comments → Try it with a test comment** adds a comment to any post. The AI sorts and answers it, but the reply is never posted anywhere.

Turn the sandbox off in production.

## Spending safety

- Nothing spends money until the **business owner** approves a campaign, and editing an approved campaign cancels the approval.
- Set a **monthly cap** on the Ads page. A campaign is approved only if its total budget fits in what is left of the cap. Live campaigns pause when the month's spend reaches it.
- **Meta:** each ad set uses a lifetime budget with an end time, so Meta itself stops spending at the campaign total.
- **Google:** Search campaigns have a daily budget and an end date. The app also pauses them when they reach their total. Google can spend up to twice the daily budget on a single day.
- Every campaign is created **paused** and is switched on only after all its parts exist. If a launch fails part-way, the parts already created stay paused in your ad account. If the platform doesn't confirm the final step, the campaign is marked for you to check before relaunching.

## Meta Ads

Meta Ads uses the same Meta app as Facebook and Instagram publishing (`META_APP_ID`, `META_APP_SECRET`).

1. Add the **Marketing API** product to the Meta app. Register the redirect `${APP_ORIGIN}/api/oauth/meta_ads/callback`.
2. The connection requests `ads_management`, `ads_read`, `pages_show_list`, `pages_read_engagement` and `pages_manage_ads`. Outside development mode these need App Review, Advanced Access and business verification.
3. The Facebook user must have advertiser access to the ad account and the Page the ads run as.
4. Open **Ads → Connect Meta Ads** and choose an active ad account.
5. Website-visit ads upload the post's image and link to your website. Post boosts need a post already published on a Facebook Page.

Meta's own [sandbox ad accounts](https://developers.facebook.com/docs/marketing-api/sandbox-mode/) let you test the real API without spending.

## Google Ads

1. In Google Cloud, create an OAuth client (Web application) and enable the Google Ads API. Add the redirect `${APP_ORIGIN}/api/oauth/google_ads/callback`. Set `GOOGLE_ADS_CLIENT_ID` and `GOOGLE_ADS_CLIENT_SECRET`.
2. In a Google Ads **manager account**, apply for a developer token (API Center). Set `GOOGLE_ADS_DEVELOPER_TOKEN`. A new token works only with test accounts until Google approves Basic Access.
3. If you reach client accounts through a manager account, set `GOOGLE_ADS_LOGIN_CUSTOMER_ID` to the manager's ID (digits only).
4. `GOOGLE_ADS_API_VERSION` defaults to `v26`. Google retires old versions about a year after release.
5. Open **Ads → Connect Google Ads**. Manager accounts are skipped; choose a client account.

Campaigns are Search campaigns with responsive search ads (3–15 headlines, 2–4 descriptions), phrase-match keywords, and location targeting by country or by named city or region.

## Comments

Comment reading and replies work on Facebook Pages and Instagram professional accounts. **Reconnect** existing accounts after upgrading, because new permissions are needed:

- Facebook: `pages_read_user_content` and `pages_manage_engagement`
- Instagram: `instagram_manage_comments`

Comments are checked every 10 minutes (configurable) on posts from the last 14 days. Claude sorts each one into doubt, registration, pricing, complaint, praise, spam or other:

- **Praise and simple doubts** are answered automatically when Claude is confident and the answer comes only from your business profile. There's an hourly limit.
- **Registration, pricing and complaints** are drafted and wait for approval. Registration and complaint comments also send a dashboard notification.
- **Spam** is hidden from the list and never answered.

LinkedIn comments are not supported.

## Learning

Metrics are collected every 6 hours for posts published in the last 45 days. Each post gets a score:

- **Engagement:** likes or reactions + 2 × comments + 3 × shares + 2 × positive comments − 3 × negative comments.
- **Score:** that engagement relative to the typical (median) post on the same platform.

Once at least 4 published posts have metrics, the weekly analysis compares the best and weakest posts. It then rewrites the guidance that's added to every content prompt. **Insights** shows the top post, the findings behind each change, and a history where any earlier version can be restored.
