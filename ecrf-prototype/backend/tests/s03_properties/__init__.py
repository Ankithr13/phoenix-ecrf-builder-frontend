"""Property-based tests (hypothesis): instead of a handful of chosen
examples, each test states a rule and the library searches for an input
that breaks it. Two state machines drive the API in random order and
compare it with a small model after every step."""
