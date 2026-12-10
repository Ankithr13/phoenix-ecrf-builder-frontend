/* Where to go after signing in, from the login page's ?next= parameter.

   Only a path on this site is accepted. Anything else would let a link such
   as /login?next=https://evil.example send a person who has just typed their
   password to another site. "//host" and "/\host" are rejected too, because
   browsers read both as a link to another host, and so is any control
   character, because the URL parser drops tabs and newlines ("/\t/host"
   becomes "//host"). */
export function safeNext(next: string | null, fallback = "/"): string {
  if (!next || !next.startsWith("/")) return fallback;
  if (next.startsWith("//") || next.startsWith("/\\")) return fallback;
  // eslint-disable-next-line no-control-regex
  if (/[\u0000-\u001f\u007f]/.test(next)) return fallback;
  return next;
}
