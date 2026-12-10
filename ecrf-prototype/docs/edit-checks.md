# Edit checks

An edit check tests entered data and either asks a question or stops a save. A
check is a row in the `edit_check` table with a type and a little JSON, not code.
It never changes a value. The data stays as the site entered it.

**Built-in checks run automatically.** They are created when the form is locked and
run on submit, with nothing for anyone to set up. Custom checks are not offered in this
version, and there is no Edit checks page.

The evaluators are in `backend/ecrf/checks/engine.py`, the built-in list in
`checks/builtin.py`, and the code that raises queries in `checks/run.py`.

## Soft and hard

- **Soft** is the default. The value saves, a note appears next to the field, and
  on submit the failure becomes a query from the system. A query does not change
  the value's status, but it blocks approval until it is closed.
- **Hard** stops the save. Only `format` checks can be hard, because a value in
  the wrong format cannot be stored as what the field says it is. Every other
  question about a value is one a person may need to answer, so it stays soft.

A value out of its expected range therefore saves and raises a query. It is not
refused.

## The types

| Type | Fails when | Logic |
|---|---|---|
| `required` | A required field is blank. An answer of Not done, Not applicable or Unknown counts as answered. | none |
| `range` | A number is outside a minimum or maximum. | `min`, `max` |
| `format` | A value is not a valid date, integer or decimal, or does not match a pattern. | `kind`, `pattern`, `max_decimals` |
| `cross_field` | Two values on one visit fail a comparison. | `a`, `b`, `op` |
| `cross_form` | Two values on different visits fail a comparison. | `a`, `b`, `op` |
| `temporal` | Two dates are in the wrong order. | `a`, `b`, `op`, `granularity` |
| `conditional` | If one field has a value, something else must hold. | `if_field`, `equals`, `then_required`, `then_any`, `then_no_later_data` |

The engine also knows `manual`, a check for people to do, which is never run. No built-in check uses it.

A check passes when the values it needs are not there yet. Only `required` exists
to notice a blank.

## Built-in checks

Generated when the form is locked. They find their fields by CDASH code first and
by name second, so they work on any protocol. A check whose fields are not on the
form is simply not created.

| Code | Type | Owner | What it asks |
|---|---|---|---|
| EC-001 | `required` | DM | Year of birth is missing. |
| EC-002 | `temporal` | DM | Year of birth is not before the year of consent. |
| EC-003 | `temporal` | DM/Monitor | The consent date is after the first visit date. |
| EC-004 | `conditional` | DM/Clinical | The patient is marked not eligible, but a later visit has data. |
| EC-005 | `required` | Site | Enter visit date or document visit not performed. |
| EC-006 | `range` | DM | A number is outside the field's expected range. |
| EC-007 | `cross_field` | DM | Diastolic blood pressure is not below systolic. |
| EC-008 | `temporal` | DM | An adverse event's end date is before its start date. |
| EC-009 | `conditional` | Safety/DM | An adverse event is marked serious with no seriousness criterion. |
| EC-010 | `temporal` | DM | A medication's stop date is before its start date. |
| EC-011 | | DM | Not built. It needs an intervention form this system does not model. |
| EC-012 | `conditional` | DM | A completion status is recorded without its date or reason. |
| REQ | `required` | DM | A required field not already covered above is blank. A field shown only on a given answer ("show only when") gets a `conditional` REQ instead, so it is required only while shown. |
| FMT | `format`, hard | DM | A date, integer or decimal field holds something else. |
| XF-001 | `temporal` | DM | A lab collection date does not match the visit date on the same form. |
| XF-002 | `temporal` | Safety/DM | An adverse event starts before the first treatment date, across forms. |

Every built-in check is on. Upgrading re-enables built-in checks that were
previously switched off.

Owners come from the client's Edit Check Specification. REQ and FMT are not in its table,
so they go to data management. XF-001 and XF-002 are not in the specification either: they
are the two cross-form examples the client gave in their feedback on the build. XF-002 is
only created when the form has a first treatment date field (EXSTDTC, or a name such as
"Date of first dose"). An owner says who is responsible for the check, and does not
change who can answer the query it raises.

## When they run

- **While typing:** a soft failure shows as a note next to the field.
- **Before submitting:** the confirmation lists what would be queried.
- **On submit:** each new failure raises one query from the system. A value edited
  after submission runs the checks again.

Once raised:

- A failure with a live query does not raise a second one.
- When the value is fixed, the system answers its own query, and the sponsor closes it.
- When a person closes a system query, it stays closed until the value it is about
  changes. Otherwise every later edit on the visit would ask the same thing again.

## A visit that did not happen

Every visit's date can be answered Not done, with a reason, which satisfies EC-005. Every
other field at that visit then becomes Not applicable with the reason "Visit not performed",
each with a history row, so the visit raises no queries for blanks. A value already approved
blocks this until the sponsor reopens it. Correcting the date back to a real one lifts Not
applicable from those fields.

## Custom checks

Not offered in this version. The API has no route to add, edit, switch off or try
out a check. `GET /api/protocols/{id}/checks` still lists the built-in checks, read only.

Existing custom check records stay in the database for history. The check list
and automatic validation use built-in checks only.
