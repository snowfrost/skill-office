import test from "node:test";
import assert from "node:assert/strict";
import { reviewUpload } from "./upload-review.ts";

test("only newly loaded composer media count towards this batch", () => {
  const media = ["old", "a", "b", "c"].map(src => ({ src, loaded: true, pending: false, failed: false }));
  const files = ["a", "b", "c"];
  const before = media.slice(0, 1);
  assert.equal(reviewUpload(before, media.slice(0, 2), files).ready, 1);
  assert.equal(reviewUpload(before, media.slice(0, 2), files).verified, false);
  for (const fault of [{ loaded: false }, { pending: true }, { failed: true }]) {
    assert.equal(reviewUpload(before, [...media.slice(0, 3), { ...media[3], ...fault }], files).verified, false);
  }
  assert.equal(reviewUpload(before, media, files).verified, true);
});
