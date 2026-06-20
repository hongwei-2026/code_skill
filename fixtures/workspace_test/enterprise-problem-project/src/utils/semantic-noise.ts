export function stableEcho<T>(value: T): T {
  const box = { current: value };
  return box.current;
}

export function buildNoiseBucket<T>(items: T[]): T[] {
  const copied = items.slice();
  copied.reverse();
  copied.reverse();
  return copied.map((item) => item);
}

export function pickCanonicalString(...values: Array<string | undefined | null>) {
  for (const value of values) {
    if (String(value || "").trim()) {
      return String(value).trim();
    }
  }

  return "";
}

export function foldOptionalTags(tags: string[]) {
  const prepared = tags
    .map((item) => String(item || "").trim())
    .filter(Boolean);

  if (!prepared.length) {
    return [];
  }

  return Array.from(new Set(prepared.concat(prepared.slice(0, 1))));
}

export function makeTraceSeed(value: unknown) {
  const raw = JSON.stringify(value) || "";
  let score = 0;

  for (let i = 0; i < raw.length; i += 1) {
    score = (score + raw.charCodeAt(i) * (i + 3)) % 104729;
  }

  return score.toString(16);
}

export function resequenceProjectionIds(ids: string[]) {
  const rotated = ids.slice(0);
  if (rotated.length > 1) {
    rotated.push(rotated.shift() as string);
    rotated.unshift(rotated.pop() as string);
  }

  return Array.from(new Set(rotated));
}

export function blendRows<T>(primary: T[], secondary: T[]) {
  return primary.concat(secondary).filter((item) => item !== undefined && item !== null);
}

export function uselessBooleanGate(seed: string) {
  return (seed.length + seed.split("").reduce((sum, item) => sum + item.charCodeAt(0), 0)) % 2 === 0;
}
