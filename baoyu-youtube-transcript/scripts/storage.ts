import { existsSync, mkdirSync, readFileSync, writeFileSync } from "fs";
import { dirname, join, resolve, relative, isAbsolute } from "path";

import type { Sentence, Snippet, VideoMeta, Options } from "./types.ts";

export function ensureDir(path: string) {
  const dir = dirname(path);
  if (!existsSync(dir)) mkdirSync(dir, { recursive: true });
}

export function resolveBaseDir(outputDir: string): string {
  return resolve(outputDir || "youtube-transcript");
}

function loadIndex(baseDir: string): Record<string, string> {
  try {
    return JSON.parse(readFileSync(join(baseDir, ".index.json"), "utf-8"));
  } catch {
    return {};
  }
}

function saveIndex(baseDir: string, index: Record<string, string>) {
  const path = join(baseDir, ".index.json");
  ensureDir(path);
  writeFileSync(path, JSON.stringify(index, null, 2));
}

export function lookupVideoDir(videoId: string, baseDir: string): string | null {
  const rel = loadIndex(baseDir)[videoId];
  if (typeof rel === "string" && rel) {
    const dir = resolve(baseDir, rel);
    const local = relative(baseDir, dir);
    if (local && !local.startsWith("..") && !isAbsolute(local) && existsSync(dir)) return dir;
  }
  return null;
}

export function registerVideoDir(videoId: string, channelSlug: string, titleSlug: string, baseDir: string): string {
  if (!/^[a-zA-Z0-9_-]{11}$/.test(videoId)) throw new Error("Invalid video ID");
  // Keep IDs distinct even on case-insensitive filesystems.
  const caseTag = [...videoId].reduce((mask, c) => mask * 2 + Number(/[A-Z]/.test(c)), 0);
  const rel = join(channelSlug, titleSlug + "-" + videoId + "-" + caseTag.toString(16));
  const index = loadIndex(baseDir);
  index[videoId] = rel;
  saveIndex(baseDir, index);
  return resolve(baseDir, rel);
}

export function hasCachedData(videoDir: string): boolean {
  return existsSync(join(videoDir, "meta.json")) && existsSync(join(videoDir, "transcript-raw.json"));
}

export function loadMeta(videoDir: string): VideoMeta {
  return JSON.parse(readFileSync(join(videoDir, "meta.json"), "utf-8"));
}

export function loadSnippets(videoDir: string): Snippet[] {
  return JSON.parse(readFileSync(join(videoDir, "transcript-raw.json"), "utf-8"));
}

export function loadSentences(videoDir: string): Sentence[] {
  return JSON.parse(readFileSync(join(videoDir, "transcript-sentences.json"), "utf-8"));
}

export function matchesCaption(meta: VideoMeta, id: string, opts: Pick<Options, "languages" | "translate" | "excludeGenerated" | "excludeManual">): boolean {
  if (meta?.videoId !== id || typeof meta.language?.isGenerated !== "boolean") return false;
  if (meta.language.isGenerated ? opts.excludeGenerated : opts.excludeManual) return false;
  if ((meta.translatedTo ?? "") !== opts.translate) return false;
  return opts.translate ? meta.language.code === opts.translate : opts.languages.includes(meta.language.code);
}
