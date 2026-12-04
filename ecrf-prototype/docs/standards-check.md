# Standards check and the paper eCRF

## Check against Phoenix's standards

The **Review** page has a collapsible panel, **Check against Phoenix's standards**.
Every sponsor role that can open Review sees it (`protocol.view`, scoped like the
form). It reads the latest version, draft or locked, and never changes it.
`GET /api/protocols/{id}/standards` returns the same report as JSON.

The checks are plain code in `ecrf/standards.py`, with no model involved. They use two
references, both from Phoenix:

| Reference | File | What is checked |
|---|---|---|
| eCRF Completion Guidelines, section 4 "Form-by-Form Completion Guide" (Denise) | `data/completion_guidelines.yaml` | For each kind of form the guideline names, whether the eCRF collects the items it lists. For example, Adverse Events should have term, start and end dates, severity, relationship, action taken, outcome and seriousness. |
| CRF library, CDASH modules DM, VS, EG, LB, AE | `data/cdash_library.yaml` | For each field the library also defines, whether type, unit, range and choices agree with it |

**Guideline status**

| Status | Meaning |
|---|---|
| covered by the system | The app provides it itself. Subject identification is the patient code given at registration. |
| present | Every item the guideline lists for that form is on the eCRF |
| partly there | Some items are present, or an item required at every visit is present at some visits |
| missing | None are, and the guideline expects this form in every study |
| not on this form | None are, but the form is needed only if the protocol calls for it, such as medical history, concomitant medications or device/intervention |

The check uses collected fields that have not been rejected. An unambiguous CDASH code
identifies an item even when the form has a generic name. Name matching uses the item's
labels and applies any form restrictions. The report checks both the visit date and its
"Not done" option for every visit except Foundation. Medication start and stop dates
are separate items.

**Library result.** A field is matched to the library by CDASH code first, then by name
through `cdash.match`. Types `integer` and `decimal` are the same for this check, and so
are the spellings of one unit, such as ms and msec. Choices are compared on letters and
digits only. The report compares each occurrence, lists the visit and form for its
differences, and flags missing bounds or choices when the library defines them. A field
the library doesn't define is "not in library". That is
normal for study-specific fields and for Foundation fields such as Year of birth.

**The two percentages.**
- *Completion Guidelines* is the items found, out of the items on forms the guideline
  expects in every study.
- *CRF library* is the fields that match exactly, out of the fields the library defines.

**What it is not.** It is not a comparison with a real sample eCRF built from the same
protocol, because none has been provided. With one, `standards.check` could gain a third
reference.

## The blank eCRF is a paper form

**Blank eCRF PDF** (Dashboard, after the form is locked) is a case report form to print
and fill in by hand. The protocol quotes and CDASH codes check each field during the
build. They stay in the system and are not printed.

- A first page with completion rules from the Completion Guidelines: black ink, the
  patient code only, DD/MMM/YYYY dates, don't guess, how to correct an entry, and that
  `*` marks a required field.
- One visit per page, with a Site / Patient code box at the top.
- The answer space depends on the field type:
  - a number gets a line with its unit, and one line per reading when it is measured
    more than once
  - a date gets DD / MMM / YYYY boxes
  - a choice or yes/no field gets tick boxes
  - a text field gets two lines
- Calculated fields, such as BMI, are labelled as calculated.
- Not done, Not applicable and Unknown tick boxes with a reason line appear only where
  the form allows them.
- Each visit ends with "Completed by" and "Investigator signature" lines, each with a
  date.
- Every PDF the app makes now has "Page X of Y" in its footer.
