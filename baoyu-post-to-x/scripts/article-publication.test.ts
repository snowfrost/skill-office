import test from "node:test";
import assert from "node:assert/strict";
import { publishAfterPreview } from "./article-publication.ts";

test("publication requires permission, verified content and preview, one click and fresh receipt", async () => {
  let clicks = 0;
  const review = { titleMatches: true, body: "Text", coverReady: true, actualImages: 2, expectedImages: 2 };
  const browser = {
    inPreview: async () => true,
    clickPublish: async () => { clicks++; return true; },
    receipt: async () => "Article published!",
    pause: async () => {},
  };
  await publishAfterPreview(false, review, browser);
  for (const bad of [{ body: "" }, { titleMatches: false }, { actualImages: 1 }, { body: "XIMGPH_1" }, { coverReady: false }]) {
    await assert.rejects(publishAfterPreview(true, { ...review, ...bad }, browser));
  }
  await assert.rejects(publishAfterPreview(true, review, { ...browser, inPreview: async () => false }), /Preview/);
  await assert.rejects(publishAfterPreview(true, review, { ...browser, clickPublish: async () => false }), /button/);
  assert.equal(clicks, 0);
  await assert.rejects(publishAfterPreview(true, review, browser), /unconfirmed/);
  assert.equal(clicks, 1);
  await publishAfterPreview(true, review, { ...browser, receipt: async () => clicks === 2 ? "文章已发布" : "" });
  assert.equal(clicks, 2);
});
