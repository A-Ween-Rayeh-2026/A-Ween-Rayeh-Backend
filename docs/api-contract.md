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
- `condition` is `open`, `traffic`, `heavy_traffic`, `closed` or `unknown`.
- `unknown` means there is no recent update. `observed_at` is then the time of the last old update, or
  `null` if there has never been one.
- `is_verified` is `false` when the status relies on reports no admin has reviewed, and `null` when the
  condition is `unknown`.
- `distance_meters` is the distance, in whole meters, from the position sent in `lat` and `lng` to this checkpoint. It is
  `null` when the request has no position.

Until the status feature is built, every condition is `unknown`, with `null` for the other two values.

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

The browser may report a 500 as a CORS error. Check the server log before looking for a CORS problem.

| Status | `code` | When |
|---|---|---|
| 404 | `not_found` | No such city, checkpoint, road or URL |
| 405 | `method_not_allowed` | The URL exists but not for this method |
| 422 | `validation_error` | A parameter is invalid |
| 500 | `internal_error` | Unexpected server error |
| 503 | `service_unavailable` | The database is unreachable |

## Please confirm

1. Two statuses each: `entering` and `leaving` for a checkpoint, a two-item `directions` list for a road.
2. `slug` as the only identifier.
3. `limit` and `offset` for pages.
4. The frontend runs on `http://localhost:3000` in development. The backend accepts browser requests only
   from there (CORS). For another address, change `CORS_ORIGINS` in `.env`.
