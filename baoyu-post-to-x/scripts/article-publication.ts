export interface ArticleReview {
  titleMatches: boolean;
  body: string;
  coverReady: boolean;
  actualImages: number;
  expectedImages: number;
}

export function checkArticle(review: ArticleReview): void {
  if (!review.titleMatches || !review.body.trim()) throw new Error("Article title or body verification failed");
  if (!review.coverReady) throw new Error("Cover image was not applied");
  if (review.actualImages !== review.expectedImages || /XIMGPH_\d+/.test(review.body)) {
    throw new Error("Image count or placeholder verification failed");
  }
}

export async function publishAfterPreview(
  authorized: boolean,
  review: ArticleReview,
  browser: {
    inPreview(): Promise<boolean>;
    clickPublish(): Promise<boolean>;
    receipt(): Promise<string>;
    pause(): Promise<void>;
  },
): Promise<void> {
  if (!authorized) return;
  checkArticle(review);
  if (!await browser.inPreview()) throw new Error("Preview not verified. No publication attempted.");
  const before = await browser.receipt();
  if (!await browser.clickPublish()) throw new Error("Publish button unavailable. No publication attempted.");
  for (let i = 0; i < 20; i++) {
    await browser.pause();
    const after = await browser.receipt();
    if (after !== before && /^(?:your )?article (?:has been |was )?published(?: successfully)?[.!]?$|^文章(?:已发布|发布成功)[！。!]?$/i.test(after.trim())) return;
  }
  throw new Error("Publication unconfirmed. Check X manually before retrying.");
}
