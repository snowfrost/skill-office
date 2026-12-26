export interface MediaState {
  src: string;
  loaded: boolean;
  pending: boolean;
  failed: boolean;
}

export function reviewUpload(before: MediaState[], after: MediaState[], files: string[]) {
  const previous = before.map(item => item.src);
  const fresh = after.filter(item => {
    const index = previous.indexOf(item.src);
    if (index < 0) return true;
    previous.splice(index, 1);
    return false;
  });
  const ready = fresh.filter(item => item.src && item.loaded && !item.pending && !item.failed);
  const verified = !previous.length && fresh.length === files.length && ready.length === files.length;
  // Browsers can reorder uploads. Without a stable filename association, report every candidate.
  return { verified, ready: ready.length, unresolved: verified ? [] : files };
}
