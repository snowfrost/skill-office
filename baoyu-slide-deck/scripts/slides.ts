import { existsSync, readdirSync, readFileSync } from "fs";
import { join } from "path";

export interface SlideInfo {
  filename: string;
  path: string;
  index: number;
  promptPath?: string;
}

export function findSlideImages(dir: string): SlideInfo[] {
  const pattern = /^(\d+)-slide-[^/\\]+\.(png|jpe?g)$/i;
  const backup = /-backup-\d{8}-\d{6}(?:-\d+)?\./i;
  const files = new Set(readdirSync(dir, { withFileTypes: true }).filter(e => e.isFile()).map(e => e.name));
  // The approved outline.md is authoritative. Only legacy folders without it use discovery.
  const names = files.has("outline.md")
    ? readFileSync(join(dir, "outline.md"), "utf8").split(/\r?\n/)
        .map(line => line.trim().match(/^(?:\*\*)?(?:Filename|文件名)(?:\*\*)?[:：](?:\*\*)?\s*(.*)$/i))
        .filter((m): m is RegExpMatchArray => !!m)
        .map(m => m[1].replace(/^`|`$/g, ""))
    : [...files].filter(file => pattern.test(file) && !backup.test(file))
        .sort((a, b) => parseInt(a, 10) - parseInt(b, 10));
  if (!names.length) throw new Error("No active images found. Check outline.md and its Filename entries.");
  let expected = 1;
  return names.map(filename => {
    const match = filename.match(pattern);
    if (!match || backup.test(filename) || !files.has(filename)) {
      throw new Error("Missing or invalid outline.md image: " + filename);
    }
    const index = Number(match[1]);
    if (index !== expected++) {
      throw new Error("Missing, duplicate or out-of-order image: " + filename);
    }
    const prompt = join(dir, "prompts", filename.replace(/\.[^.]+$/, ".md"));
    return { filename, path: join(dir, filename), index, promptPath: existsSync(prompt) ? prompt : undefined };
  });
}
