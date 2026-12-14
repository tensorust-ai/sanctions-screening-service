# Sanctions screening service

A small HTTP service that screens a business name against US restricted-party lists. Drop it next to your onboarding, vendor or checkout flow and call `GET /screen?name=...` before you sign or ship.

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Ftensorust-ai%2Fsanctions-screening-service&project-name=sanctions-screening-service&repository-name=sanctions-screening-service&optionalEnv=TENSORUST_FEED_API_KEY)
[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/tensorust-ai/sanctions-screening-service)
[![US restricted parties](https://img.shields.io/endpoint?url=https%3A%2F%2Ftools.tensorust.com%2Fbadge%2Frestricted-parties.json)](https://tools.tensorust.com/restricted-party-check?utm_source=template-screening)

Live demo (free mode): https://screening-demo.tensorust.com/screen?name=Hikvision

## Two modes

**Free (no key).** Direct name matches against the DoD Section 1260H Chinese military companies list, Section 889, the FCC Covered List, the UFLPA Entity List and BIOSECURE, refreshed daily and cached for an hour. Legal suffixes and punctuation are ignored; aliases are matched. Every answer says what it did not check. If the lists cannot be loaded the service answers `503` with no decision: it never reports "clear" against an empty list.

**Full (`TENSORUST_FEED_API_KEY` set).** The same endpoint calls the [Tensorust screen](https://tensorust.com/restricted-parties?channel=template-screening&utm_source=template-screening): OFAC, companies owned or controlled by listed parties (OFAC 50 Percent Rule, BIS Affiliates Rule) with the ownership path, US entities with UEI/EIN/LEI/CIK, and a `hit` / `review` / `clear` decision you can file. A name check alone misses the subsidiary that does not share its parent's name.

```sh
curl "https://<your-deployment>/screen?name=Hikvision"
```

```json
{ "name": "Hikvision", "mode": "free", "decision": "hit",
  "matches": [{ "score": 1, "name": "Hangzhou Hikvision Digital Technology Co., Ltd.", "list": "DoD Chinese Military Companies (Section 1260H)", "listed_on": "2026-06-10" }],
  "not_checked": ["OFAC SDN and non-SDN", "owned or controlled affiliates (...)", "US subsidiaries and identifier matches (...)"] }
```

## Run it

```sh
python -m pytest -q          # needs pytest
python dev.py                # http://localhost:8000/screen?name=DJI
docker build -t screening . && docker run -p 8000:8000 -e TENSORUST_FEED_API_KEY screening
```

Standard library only. Not legal advice; a match is a reason to review, not a determination.

MIT licence.
