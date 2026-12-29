# API contract: cities, checkpoints and roads

Draft for agreement between frontend and backend. The endpoints work as described, and can still change
until we agree. Names, positions and statuses in the examples are sample data.

Base URL in development: `http://localhost:8000/api/v1`

## Endpoints

| Method and path | Returns |
|---|---|
| `GET /cities` | List of cities |
| `GET /cities/{slug}` | One city |
| `GET /checkpoints` | List of checkpoints |
| `GET /checkpoints/{slug}` | One checkpoint |
| `GET /roads` | List of roads |
| `GET /roads/{slug}` | One road |

None of them needs sign-in. `slug` is the permanent identifier of every item: use it in page URLs and
to store pinned checkpoints.

Admins also change these resources with `POST`, `PATCH` and `DELETE`, at the same URLs. See
[Admin changes](#admin-changes).

## General rules

- Every name is sent in both languages, as `name_ar` and `name_en`. The frontend picks one.
- Times are UTC in ISO 8601, for example `2026-12-16T07:40:00Z`. The frontend converts them to local time.
- A missing value is `null`. The key is always present.

## Lists

Every list has the same shape:

```json
{ "items": [], "total": 0, "limit": 50, "offset": 0 }
```

`total` counts all matches, not only this page. `limit` is 50 by default and 500 at most, enough to load
the whole map in one request.

## City

```json
{
  "slug": "nablus",
  "name_ar": "نابلس",
  "name_en": "Nablus",
  "latitude": 32.22,
  "longitude": 35.26
}
```

## Checkpoint

```json
{
  "slug": "huwara",
  "type": "checkpoint",
  "name_ar": "حوارة",
  "name_en": "Huwara",
  "latitude": 32.17,
  "longitude": 35.26,
  "cities": [{ "slug": "nablus", "name_ar": "نابلس", "name_en": "Nablus" }],
  "is_active": true,
  "distance_meters": null,
  "entering": {
    "condition": "open",
    "is_verified": true,
    "observed_at": "2026-12-16T07:40:00Z"
  },
  "leaving": {
    "condition": "unknown",
    "is_verified": null,
    "observed_at": "2026-12-15T16:10:00Z"
  }
}
```

- A checkpoint can belong to several cities.
- `is_active` is always `true` for the public. An admin can hide a checkpoint by setting it to `false`.
- `condition` is `open`, `traffic`, `heavy_traffic`, `closed` or `unknown`.
- `unknown` means there is no recent update. `observed_at` is then the time of the last old update, or
  `null` if there has never been one.
- `is_verified` is `false` when the status relies on reports no admin has reviewed, and `null` when the
  condition is `unknown`.
- `distance_meters` is the distance, in whole meters, from the position sent in `lat` and `lng` to this checkpoint. It is
  `null` when the request has no position.

How the current status of each direction is decided:

- Updates older than 2 hours, and rejected ones, are ignored.
- A recent update from an admin replaces everything seen before it.
- Otherwise newer updates count more, verified ones count twice, and updates that agree add up. The
  condition with the highest score wins.
- An update that names no direction counts for both.

## Road

A road has the same fields, except that `directions` replaces `entering` and `leaving`. It always has two
entries, and `towards` is the city each one leads to:

```json
{
  "slug": "nablus-ramallah",
  "type": "road",
  "name_ar": "طريق نابلس رام الله",
  "name_en": "Nablus - Ramallah road",
  "latitude": 32.05,
  "longitude": 35.25,
  "cities": [
    { "slug": "nablus", "name_ar": "نابلس", "name_en": "Nablus" },
    { "slug": "ramallah", "name_ar": "رام الله", "name_en": "Ramallah" }
  ],
  "is_active": true,
  "distance_meters": null,
  "directions": [
    {
      "towards": { "slug": "nablus", "name_ar": "نابلس", "name_en": "Nablus" },
      "condition": "traffic",
      "is_verified": false,
      "observed_at": "2026-12-16T07:55:00Z"
    },
    {
      "towards": { "slug": "ramallah", "name_ar": "رام الله", "name_en": "Ramallah" },
      "condition": "open",
      "is_verified": true,
      "observed_at": "2026-12-16T07:50:00Z"
    }
  ]
}
```

A report about one side of a road will send back the `slug` in `towards`.

## Filters for checkpoints and roads

| Parameter | Example | Effect |
|---|---|---|
| `city` | `?city=nablus&city=ramallah` | In any of these cities. Each item appears once |
| `slug` | `?slug=huwara&slug=zaatara` | Only these items, for pinned checkpoints |
| `search` | `?search=حوا` | Part of the Arabic or English name |
| `lat`, `lng` | `?lat=32.2&lng=35.2` | Within `radius_m` of this position, nearest first |
| `radius_m` | `&radius_m=3000` | 1500 by default, 50000 at most |

Filters can be combined. Lists are sorted by English name unless a position is given. `lat` and `lng`
must be sent together. A city or slug that does not exist simply matches nothing. `GET /cities` accepts
`search` only.

## Admin changes

These need a signed-in admin (`POST /sessions`). Without a session they return 401. A disabled
admin, or a request sent from a website other than the frontend, gets 403.

| Method and path | Body | Returns |
|---|---|---|
| `POST /cities` | `slug`, `name_ar`, `name_en`, `latitude`, `longitude` | 201 and the city |
| `PATCH /cities/{slug}` | Any of the fields above except `slug` | 200 and the city |
| `DELETE /cities/{slug}` | None | 204 |
| `POST /checkpoints` | The city fields, `cities` (city slugs), optional `is_active` | 201 and the checkpoint |
| `PATCH /checkpoints/{slug}` | Any of the fields above except `slug` | 200 and the checkpoint |
| `DELETE /checkpoints/{slug}` | None | 204 |
| `POST /roads` | The city fields, `start_city`, `end_city` (city slugs), optional `is_active` | 201 and the road |
| `PATCH /roads/{slug}` | Any of the fields above except `slug` | 200 and the road |
| `DELETE /roads/{slug}` | None | 204 |

Example:

```json
POST /checkpoints
{
  "slug": "huwara",
  "name_ar": "حوارة",
  "name_en": "Huwara",
  "latitude": 32.15,
  "longitude": 35.26,
  "cities": ["nablus"]
}
```

- `PATCH` changes only the fields sent. A field sent as `null` is rejected.
- A slug never changes, because it is in page URLs and pinned lists. It uses lowercase letters, digits
  and single hyphens, as in `beit-furik`. Checkpoints and roads cannot share a slug.
- A checkpoint needs at least one city. `cities` in a `PATCH` replaces the whole list.
- A road's cities are always its two ends, which must differ. Changing an end changes its cities.
- `is_active: false` hides a checkpoint or road from the public but keeps it. Use it instead of
  `DELETE` when the place may come back. `DELETE` removes it for good.
- An admin sees inactive items by adding `include_inactive=true` to `GET /checkpoints`, `GET /roads` or
  a single item. For anyone else this parameter returns 401.
- A city is deleted only when no checkpoint or road uses it. Otherwise the answer is 409.

## Errors

Every error has the same shape:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request is invalid",
    "fields": [
      { "field": "limit", "code": "less_than_equal", "message": "Input should be less than or equal to 500" }
    ]
  }
}
```

`code` never changes, so the frontend uses it to show a translated message. `message` is English, for
developers. `fields` is empty except for validation errors.

If `lat` is sent without `lng`, or the reverse, the field error has the code `incomplete_position`.
Other field codes from admin changes: `null_not_allowed` for a `null` in a `PATCH`, `extra_forbidden`
for an unknown field, and `same_road_ends` for a road that starts and ends in the same city.

The browser may report a 500 as a CORS error. Check the server log before looking for a CORS problem.

| Status | `code` | When |
|---|---|---|
| 401 | `unauthorized` | An admin change, or `include_inactive`, without a valid session |
| 403 | `forbidden` | A change sent from a website other than the frontend |
| 403 | `account_disabled` | The admin account is disabled |
| 404 | `not_found` | No such city, checkpoint, road or URL |
| 405 | `method_not_allowed` | The URL exists but not for this method |
| 409 | `conflict` | The slug is already used, or the city still has checkpoints or roads |
| 422 | `validation_error` | A parameter or body field is invalid |
| 422 | `invalid_input` | A city slug in the body does not exist, or a road change makes both ends the same |
| 500 | `internal_error` | Unexpected server error |
| 503 | `service_unavailable` | The database is unreachable |

## Please confirm

1. Two statuses each: `entering` and `leaving` for a checkpoint, a two-item `directions` list for a road.
2. `slug` as the only identifier.
3. `limit` and `offset` for pages.
4. The frontend runs on `http://localhost:3000` in development. The backend accepts browser requests only
   from there (CORS). For another address, change `CORS_ORIGINS` in `.env`.
