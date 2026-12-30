# Order status API, version 1

What `barista_app` provides for Barista OSD, in `barista_app/api/osd.py`. Authentication, times and ids work
as in the [kitchen API](../../barista_kds/docs/api.md), which also defines tickets, `number` and `served`.
A working model is in `barista_kds/demo/server.py`.

The screen is public. Send only what is listed here: no names, tables, items or prices. Give its user a role
that can call these two methods and nothing else.

## GET info

```json
{"api_version": 1, "pos_profiles": ["Main branch"]}
```

## GET get_orders

`pos_profiles`: a JSON list of names. Called every 3 seconds by each display.

```json
{
  "api_version": 1,
  "now": "2026-12-26T10:42:00+00:00",
  "preparing": [{"id": "9b1c…", "number": "042", "since": "2026-12-26T10:35:00+00:00"}],
  "serving": [{"id": "77aa…", "number": "039", "since": "2026-12-26T10:41:00+00:00"}]
}
```

One entry per **order**, not per ticket, for both To Go and dine in:

- **preparing:** at least one of its tickets isn't completed. `since` is when the first was sent.
- **serving:** all its tickets are completed, and not all are `served`. `since` is when the last was completed.
- **Neither:** every ticket is served, or everything on it was voided.

An order that gets more items after it was completed goes back to preparing with the same number. Every order
needs a number.
