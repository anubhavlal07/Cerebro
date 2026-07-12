import { Fragment, type ReactNode } from "react";

// Matches JSON keys, strings, literals, numbers, and punctuation in a
// 2-space-indented JSON.stringify output.
const TOKEN_RE =
  /("(?:\\.|[^"\\])*"\s*:)|("(?:\\.|[^"\\])*")|(\btrue\b|\bfalse\b|\bnull\b)|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|([{}[\],])/g;

function highlight(json: string): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  let match: RegExpExecArray | null;
  let key = 0;
  TOKEN_RE.lastIndex = 0;
  while ((match = TOKEN_RE.exec(json)) !== null) {
    if (match.index > last) out.push(<Fragment key={key++}>{json.slice(last, match.index)}</Fragment>);
    const [token, keyTok, strTok, litTok, numTok, puncTok] = match;
    let cls = "";
    if (keyTok) cls = "json-key";
    else if (strTok) cls = "json-str";
    else if (litTok) cls = "json-bool";
    else if (numTok) cls = "json-num";
    else if (puncTok) cls = "json-punc";
    out.push(
      <span key={key++} className={cls}>
        {token}
      </span>,
    );
    last = match.index + token.length;
  }
  if (last < json.length) out.push(<Fragment key={key++}>{json.slice(last)}</Fragment>);
  return out;
}

export function JsonView({ value }: { value: unknown }) {
  const json = JSON.stringify(value, null, 2) ?? "null";
  return (
    <pre className="m-0 overflow-auto bg-[color-mix(in_oklab,var(--surface-2)_45%,var(--surface))] p-3 font-mono text-[12px] leading-[19px] text-ink">
      {highlight(json)}
    </pre>
  );
}
